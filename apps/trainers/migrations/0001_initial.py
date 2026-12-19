import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Trainer",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("first_name", models.CharField(max_length=100)),
                ("last_name", models.CharField(max_length=100)),
                ("email", models.EmailField(max_length=254, unique=True)),
                ("phone", models.CharField(blank=True, max_length=20)),
                ("specialization", models.CharField(blank=True, max_length=150)),
                ("is_active", models.BooleanField(default=True)),
            ],
            options={"ordering": ["last_name", "first_name", "id"]},
        ),
        migrations.CreateModel(
            name="TrainerAvailability",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "weekday",
                    models.PositiveSmallIntegerField(
                        choices=[
                            (0, "Monday"),
                            (1, "Tuesday"),
                            (2, "Wednesday"),
                            (3, "Thursday"),
                            (4, "Friday"),
                            (5, "Saturday"),
                            (6, "Sunday"),
                        ]
                    ),
                ),
                ("start_time", models.TimeField()),
                ("end_time", models.TimeField()),
                (
                    "trainer",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="availabilities",
                        to="trainers.trainer",
                    ),
                ),
            ],
            options={"ordering": ["trainer_id", "weekday", "start_time"]},
        ),
        migrations.AddConstraint(
            model_name="traineravailability",
            constraint=models.CheckConstraint(
                condition=models.Q(end_time__gt=models.F("start_time")), name="trainer_avail_end_after_start"
            ),
        ),
        migrations.AddConstraint(
            model_name="traineravailability",
            constraint=models.CheckConstraint(
                condition=models.Q(weekday__gte=0, weekday__lte=6), name="trainer_avail_weekday_range"
            ),
        ),
        migrations.AddConstraint(
            model_name="traineravailability",
            constraint=models.UniqueConstraint(
                fields=("trainer", "weekday", "start_time"), name="trainer_avail_unique_window"
            ),
        ),
    ]
