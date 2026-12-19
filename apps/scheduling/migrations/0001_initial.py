import django.contrib.postgres.constraints
import django.contrib.postgres.fields.ranges
import django.db.models.deletion
from django.contrib.postgres.operations import BtreeGistExtension
from django.db import migrations, models

import apps.scheduling.db_functions


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("clients", "0001_initial"),
        ("trainers", "0001_initial"),
    ]

    operations = [
        # Needed so GiST exclusion constraints can compare plain bigint columns (trainer_id/client_id).
        BtreeGistExtension(),
        migrations.CreateModel(
            name="Session",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("start_time", models.DateTimeField()),
                ("end_time", models.DateTimeField()),
                (
                    "status",
                    models.CharField(
                        choices=[("scheduled", "Scheduled"), ("completed", "Completed"), ("cancelled", "Cancelled")],
                        default="scheduled",
                        max_length=20,
                    ),
                ),
                ("notes", models.TextField(blank=True)),
                ("cancelled_at", models.DateTimeField(blank=True, null=True)),
                ("cancellation_reason", models.CharField(blank=True, max_length=255)),
                (
                    "client",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT, related_name="sessions", to="clients.client"
                    ),
                ),
                (
                    "trainer",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT, related_name="sessions", to="trainers.trainer"
                    ),
                ),
            ],
            options={"ordering": ["start_time", "id"]},
        ),
        migrations.AddIndex(
            model_name="session",
            index=models.Index(fields=["trainer", "start_time"], name="session_trainer_start_idx"),
        ),
        migrations.AddIndex(
            model_name="session",
            index=models.Index(fields=["client", "start_time"], name="session_client_start_idx"),
        ),
        migrations.AddIndex(
            model_name="session",
            index=models.Index(fields=["status"], name="session_status_idx"),
        ),
        migrations.AddConstraint(
            model_name="session",
            constraint=models.CheckConstraint(
                condition=models.Q(end_time__gt=models.F("start_time")), name="session_end_after_start"
            ),
        ),
        migrations.AddConstraint(
            model_name="session",
            constraint=django.contrib.postgres.constraints.ExclusionConstraint(
                condition=models.Q(status__in=["scheduled", "completed"]),
                expressions=[
                    (
                        apps.scheduling.db_functions.TsTzRange(
                            "start_time", "end_time", django.contrib.postgres.fields.ranges.RangeBoundary()
                        ),
                        "&&",
                    ),
                    ("trainer", "="),
                ],
                name="session_no_trainer_overlap",
            ),
        ),
        migrations.AddConstraint(
            model_name="session",
            constraint=django.contrib.postgres.constraints.ExclusionConstraint(
                condition=models.Q(status__in=["scheduled", "completed"]),
                expressions=[
                    (
                        apps.scheduling.db_functions.TsTzRange(
                            "start_time", "end_time", django.contrib.postgres.fields.ranges.RangeBoundary()
                        ),
                        "&&",
                    ),
                    ("client", "="),
                ],
                name="session_no_client_overlap",
            ),
        ),
    ]
