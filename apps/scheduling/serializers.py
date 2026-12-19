from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from apps.core.exceptions import ConflictError

from . import services
from .models import Session


class SessionSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="client.full_name", read_only=True)
    trainer_name = serializers.CharField(source="trainer.full_name", read_only=True)

    class Meta:
        model = Session
        fields = [
            "id", "client", "client_name", "trainer", "trainer_name", "start_time", "end_time",
            "status", "notes", "cancelled_at", "cancellation_reason", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "status", "cancelled_at", "cancellation_reason", "created_at", "updated_at"]

    def validate(self, attrs):
        instance = self.instance
        if instance is not None and instance.status != Session.Status.SCHEDULED:
            raise ConflictError(f"Only scheduled sessions can be modified (this one is {instance.status}).")

        start = attrs.get("start_time", instance.start_time if instance else None)
        end = attrs.get("end_time", instance.end_time if instance else None)

        if end <= start:
            raise serializers.ValidationError({"end_time": "end_time must be later than start_time."})

        minutes = (end - start).total_seconds() / 60
        lo, hi = settings.BOOKING_MIN_DURATION_MINUTES, settings.BOOKING_MAX_DURATION_MINUTES
        if not lo <= minutes <= hi:
            raise serializers.ValidationError(f"Session duration must be between {lo} and {hi} minutes.")

        start_changed = instance is None or ("start_time" in attrs and attrs["start_time"] != instance.start_time)
        if start_changed and start <= timezone.now():
            raise serializers.ValidationError({"start_time": "start_time must be in the future."})

        for field, label in (("client", "client"), ("trainer", "trainer")):
            new = attrs.get(field)
            if new is not None and not new.is_active and (instance is None or new.pk != getattr(instance, f"{field}_id")):
                raise serializers.ValidationError({field: f"This {label} is inactive and cannot be booked."})
        return attrs

    def create(self, validated_data):
        return services.create_session(**validated_data)

    def update(self, instance, validated_data):
        return services.update_session(instance, validated_data)


class CancelSessionSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
