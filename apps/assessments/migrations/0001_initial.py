import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("clients", "0001_initial"),
        ("trainers", "0001_initial"),
        ("scheduling", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Assessment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("weight_kg", models.DecimalField(decimal_places=2, max_digits=5)),
                ("height_cm", models.DecimalField(decimal_places=2, max_digits=5)),
                ("bmi", models.DecimalField(decimal_places=1, editable=False, max_digits=5)),
                ("body_fat_percentage", models.DecimalField(decimal_places=2, max_digits=4)),
                ("muscle_mass_kg", models.DecimalField(decimal_places=2, max_digits=5)),
                ("assessed_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("notes", models.TextField(blank=True)),
                (
                    "client",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT, related_name="assessments", to="clients.client"
                    ),
                ),
                (
                    "session",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="assessments",
                        to="scheduling.session",
                    ),
                ),
                (
                    "trainer",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="assessments",
                        to="trainers.trainer",
                    ),
                ),
            ],
            options={"ordering": ["-assessed_at", "-id"]},
        ),
        migrations.CreateModel(
            name="AssessmentReport",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("pending", "Pending"),
                            ("processing", "Processing"),
                            ("completed", "Completed"),
                            ("failed", "Failed"),
                        ],
                        default="pending",
                        max_length=20,
                    ),
                ),
                ("summary", models.TextField(blank=True)),
                ("file", models.FileField(blank=True, max_length=255, upload_to="reports/%Y/%m/")),
                ("error_message", models.TextField(blank=True)),
                ("attempts", models.PositiveSmallIntegerField(default=0)),
                ("started_at", models.DateTimeField(blank=True, null=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                (
                    "assessment",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE, related_name="report", to="assessments.assessment"
                    ),
                ),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddIndex(
            model_name="assessment",
            index=models.Index(fields=["client", "-assessed_at"], name="assessment_client_date_idx"),
        ),
        migrations.AddIndex(
            model_name="assessmentreport",
            index=models.Index(fields=["status"], name="report_status_idx"),
        ),
        migrations.AddConstraint(
            model_name="assessment",
            constraint=models.CheckConstraint(
                condition=models.Q(weight_kg__gte=20, weight_kg__lte=500), name="assessment_weight_range"
            ),
        ),
        migrations.AddConstraint(
            model_name="assessment",
            constraint=models.CheckConstraint(
                condition=models.Q(height_cm__gte=50, height_cm__lte=260), name="assessment_height_range"
            ),
        ),
        migrations.AddConstraint(
            model_name="assessment",
            constraint=models.CheckConstraint(
                condition=models.Q(body_fat_percentage__gte=2, body_fat_percentage__lte=70),
                name="assessment_body_fat_range",
            ),
        ),
        migrations.AddConstraint(
            model_name="assessment",
            constraint=models.CheckConstraint(
                condition=models.Q(muscle_mass_kg__gt=0, muscle_mass_kg__lte=models.F("weight_kg")),
                name="assessment_muscle_mass_valid",
            ),
        ),
    ]
