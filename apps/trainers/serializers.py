from django.core.validators import RegexValidator
from rest_framework import serializers

from .models import Trainer, TrainerAvailability

PHONE_VALIDATOR = RegexValidator(r"^\+?[0-9][0-9\- ]{6,18}$", "Enter a valid phone number (7-20 digits, optional +).")


class TrainerSerializer(serializers.ModelSerializer):
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, validators=[PHONE_VALIDATOR])

    class Meta:
        model = Trainer
        fields = [
            "id", "first_name", "last_name", "email", "phone", "specialization",
            "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_email(self, value):
        value = value.strip().lower()
        qs = Trainer.objects.filter(email__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A trainer with this email already exists.")
        return value


class TrainerAvailabilitySerializer(serializers.ModelSerializer):
    weekday_display = serializers.CharField(source="get_weekday_display", read_only=True)

    class Meta:
        model = TrainerAvailability
        fields = ["id", "trainer", "weekday", "weekday_display", "start_time", "end_time", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]
        # Replaced by the explicit, friendlier checks in validate().
        validators: list = []

    def validate(self, attrs):
        current = self.instance
        trainer = attrs.get("trainer", current.trainer if current else None)
        weekday = attrs.get("weekday", current.weekday if current else None)
        start = attrs.get("start_time", current.start_time if current else None)
        end = attrs.get("end_time", current.end_time if current else None)

        if end <= start:
            raise serializers.ValidationError({"end_time": "end_time must be later than start_time."})

        overlapping = TrainerAvailability.objects.filter(
            trainer=trainer, weekday=weekday, start_time__lt=end, end_time__gt=start
        )
        if current:
            overlapping = overlapping.exclude(pk=current.pk)
        if overlapping.exists():
            raise serializers.ValidationError("This window overlaps an existing availability window for the trainer.")
        return attrs
