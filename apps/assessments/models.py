from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.core.models import TimeStampedModel

from . import limits
from .calculations import bmi_category, calculate_bmi


class Assessment(TimeStampedModel):
    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="assessments")
    trainer = models.ForeignKey(
        "trainers.Trainer", on_delete=models.PROTECT, related_name="assessments", null=True, blank=True
    )
    session = models.ForeignKey(
        "scheduling.Session", on_delete=models.SET_NULL, related_name="assessments", null=True, blank=True
    )
    weight_kg = models.DecimalField(max_digits=5, decimal_places=2)
    height_cm = models.DecimalField(max_digits=5, decimal_places=2)
    # Derived from weight/height in save(); never accepted from API clients.
    bmi = models.DecimalField(max_digits=5, decimal_places=1, editable=False)
    body_fat_percentage = models.DecimalField(max_digits=4, decimal_places=2)
    muscle_mass_kg = models.DecimalField(max_digits=5, decimal_places=2)
    assessed_at = models.DateTimeField(default=timezone.now)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-assessed_at", "-id"]
        indexes = [models.Index(fields=["client", "-assessed_at"], name="assessment_client_date_idx")]
        constraints = [
            models.CheckConstraint(
                condition=Q(weight_kg__gte=limits.WEIGHT_KG[0], weight_kg__lte=limits.WEIGHT_KG[1]),
                name="assessment_weight_range",
            ),
            models.CheckConstraint(
                condition=Q(height_cm__gte=limits.HEIGHT_CM[0], height_cm__lte=limits.HEIGHT_CM[1]),
                name="assessment_height_range",
            ),
            models.CheckConstraint(
                condition=Q(
                    body_fat_percentage__gte=limits.BODY_FAT_PERCENT[0],
                    body_fat_percentage__lte=limits.BODY_FAT_PERCENT[1],
                ),
                name="assessment_body_fat_range",
            ),
            models.CheckConstraint(
                condition=Q(muscle_mass_kg__gt=0, muscle_mass_kg__lte=F("weight_kg")),
                name="assessment_muscle_mass_valid",
            ),
        ]

    def save(self, *args, **kwargs):
        self.bmi = calculate_bmi(self.weight_kg, self.height_cm)
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "bmi" not in update_fields:
            kwargs["update_fields"] = [*update_fields, "bmi"]
        super().save(*args, **kwargs)

    @property
    def bmi_category(self) -> str:
        return bmi_category(self.bmi)

    def __str__(self):
        return f"Assessment #{self.pk} for {self.client}"


class AssessmentReport(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    assessment = models.OneToOneField(Assessment, on_delete=models.CASCADE, related_name="report")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    summary = models.TextField(blank=True)
    file = models.FileField(upload_to="reports/%Y/%m/", max_length=255, blank=True)
    error_message = models.TextField(blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status"], name="report_status_idx")]

    def __str__(self):
        return f"Report for assessment #{self.assessment_id} [{self.status}]"
