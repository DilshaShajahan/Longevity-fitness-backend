from datetime import timedelta
from decimal import Decimal
from typing import Optional

from django.urls import reverse
from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from . import limits
from .models import Assessment, AssessmentReport


def _range_validator(name, label, unit, lo, hi):
    def validate(self, value):
        if not Decimal(lo) <= value <= Decimal(hi):
            raise serializers.ValidationError(f"{label} must be between {lo} and {hi} {unit}.".replace("  ", " "))
        return value

    validate.__name__ = f"validate_{name}"
    return validate


class AssessmentSerializer(serializers.ModelSerializer):
    bmi = serializers.DecimalField(max_digits=5, decimal_places=1, read_only=True)
    bmi_category = serializers.CharField(read_only=True)
    report_status = serializers.SerializerMethodField()

    class Meta:
        model = Assessment
        fields = [
            "id", "client", "trainer", "session", "weight_kg", "height_cm", "bmi", "bmi_category",
            "body_fat_percentage", "muscle_mass_kg", "assessed_at", "notes", "report_status",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    validate_weight_kg = _range_validator("weight_kg", "Weight", "kg", *limits.WEIGHT_KG)
    validate_height_cm = _range_validator("height_cm", "Height", "cm", *limits.HEIGHT_CM)
    validate_body_fat_percentage = _range_validator("body_fat_percentage", "Body fat", "%", *limits.BODY_FAT_PERCENT)

    def validate_muscle_mass_kg(self, value):
        if value <= 0:
            raise serializers.ValidationError("Muscle mass must be greater than 0 kg.")
        return value

    def validate_assessed_at(self, value):
        if value > timezone.now() + timedelta(minutes=5):
            raise serializers.ValidationError("assessed_at cannot be in the future.")
        return value

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_report_status(self, obj) -> Optional[str]:
        report = getattr(obj, "report", None)
        return report.status if report else None

    def validate(self, attrs):
        current = self.instance
        get = lambda name: attrs.get(name, getattr(current, name, None) if current else None)  # noqa: E731

        weight, muscle = get("weight_kg"), get("muscle_mass_kg")
        if weight is not None and muscle is not None and muscle > weight:
            raise serializers.ValidationError({"muscle_mass_kg": "Muscle mass cannot exceed total body weight."})

        client, session = get("client"), get("session")
        if current is None and client is not None and not client.is_active:
            raise serializers.ValidationError({"client": "This client is inactive."})
        if session is not None and client is not None and session.client_id != client.pk:
            raise serializers.ValidationError({"session": "The session belongs to a different client."})
        trainer = get("trainer")
        if session is not None and trainer is not None and session.trainer_id != trainer.pk:
            raise serializers.ValidationError({"trainer": "The session was conducted by a different trainer."})
        return attrs


class ReportSerializer(serializers.ModelSerializer):
    requested_at = serializers.DateTimeField(source="created_at", read_only=True)
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = AssessmentReport
        fields = [
            "id", "assessment", "status", "summary", "error_message", "attempts",
            "requested_at", "started_at", "completed_at", "download_url",
        ]
        read_only_fields = fields

    @extend_schema_field(serializers.URLField(allow_null=True))
    def get_download_url(self, obj) -> Optional[str]:
        if obj.status != AssessmentReport.Status.COMPLETED:
            return None
        path = reverse("assessment-report-download", kwargs={"pk": obj.assessment_id})
        request = self.context.get("request")
        return request.build_absolute_uri(path) if request else path
