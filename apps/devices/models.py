from django.db import models
from django.db.models import Q
from django.utils import timezone

from . import limits


class DeviceReading(models.Model):
    """One telemetry sample pushed by a training device during a session."""

    device_id = models.CharField(max_length=64)
    session = models.ForeignKey("scheduling.Session", on_delete=models.PROTECT, related_name="device_readings")
    intensity = models.PositiveSmallIntegerField()  # 0-100 (% of device maximum)
    duration_seconds = models.PositiveIntegerField()
    temperature_celsius = models.DecimalField(max_digits=5, decimal_places=2)
    recorded_at = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-recorded_at", "-id"]
        indexes = [
            models.Index(fields=["session", "recorded_at"], name="reading_session_time_idx"),
            models.Index(fields=["device_id", "recorded_at"], name="reading_device_time_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(intensity__gte=limits.INTENSITY[0], intensity__lte=limits.INTENSITY[1]),
                name="reading_intensity_range",
            ),
            models.CheckConstraint(
                condition=Q(duration_seconds__gte=limits.DURATION_SECONDS[0], duration_seconds__lte=limits.DURATION_SECONDS[1]),
                name="reading_duration_range",
            ),
            models.CheckConstraint(
                condition=Q(temperature_celsius__gte=limits.TEMPERATURE_C[0], temperature_celsius__lte=limits.TEMPERATURE_C[1]),
                name="reading_temperature_range",
            ),
        ]

    def __str__(self):
        return f"{self.device_id} @ session {self.session_id}"
