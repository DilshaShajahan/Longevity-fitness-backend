from datetime import timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from apps.scheduling.models import Session

from . import limits
from .models import DeviceReading


class DeviceReadingSerializer(serializers.ModelSerializer):
    device_id = serializers.RegexField(r"^[A-Za-z0-9._:-]{1,64}$", max_length=64)
    intensity = serializers.IntegerField(min_value=limits.INTENSITY[0], max_value=limits.INTENSITY[1])
    duration_seconds = serializers.IntegerField(min_value=limits.DURATION_SECONDS[0], max_value=limits.DURATION_SECONDS[1])
    temperature_celsius = serializers.DecimalField(
        max_digits=5, decimal_places=2,
        min_value=Decimal(limits.TEMPERATURE_C[0]), max_value=Decimal(limits.TEMPERATURE_C[1]),
    )

    class Meta:
        model = DeviceReading
        fields = [
            "id", "device_id", "session", "intensity", "duration_seconds",
            "temperature_celsius", "recorded_at", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate_session(self, session):
        if session.status == Session.Status.CANCELLED:
            raise serializers.ValidationError("Cannot record readings for a cancelled session.")
        return session

    def validate_recorded_at(self, value):
        if value > timezone.now() + timedelta(minutes=5):
            raise serializers.ValidationError("recorded_at cannot be in the future.")
        return value
