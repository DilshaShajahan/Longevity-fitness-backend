from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import RangeBoundary, RangeOperators
from django.db import models
from django.db.models import F, Q

from apps.core.models import TimeStampedModel

from .db_functions import TsTzRange


class Session(TimeStampedModel):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    # Statuses that occupy the trainer's and client's calendar.
    ACTIVE_STATUSES = (Status.SCHEDULED, Status.COMPLETED)

    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="sessions")
    trainer = models.ForeignKey("trainers.Trainer", on_delete=models.PROTECT, related_name="sessions")
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SCHEDULED)
    notes = models.TextField(blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["start_time", "id"]
        indexes = [
            models.Index(fields=["trainer", "start_time"], name="session_trainer_start_idx"),
            models.Index(fields=["client", "start_time"], name="session_client_start_idx"),
            models.Index(fields=["status"], name="session_status_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(end_time__gt=F("start_time")), name="session_end_after_start"),
            # Database-level guarantee against double booking, even under concurrent requests.
            # Ranges are half-open [start, end) so back-to-back sessions are allowed.
            ExclusionConstraint(
                name="session_no_trainer_overlap",
                expressions=[
                    (TsTzRange("start_time", "end_time", RangeBoundary()), RangeOperators.OVERLAPS),
                    ("trainer", RangeOperators.EQUAL),
                ],
                condition=Q(status__in=["scheduled", "completed"]),
            ),
            ExclusionConstraint(
                name="session_no_client_overlap",
                expressions=[
                    (TsTzRange("start_time", "end_time", RangeBoundary()), RangeOperators.OVERLAPS),
                    ("client", RangeOperators.EQUAL),
                ],
                condition=Q(status__in=["scheduled", "completed"]),
            ),
        ]

    def __str__(self):
        return f"Session #{self.pk} {self.client} with {self.trainer} at {self.start_time:%Y-%m-%d %H:%M}"
