import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("scheduling", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="DeviceReading",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("device_id", models.CharField(max_length=64)),
                ("intensity", models.PositiveSmallIntegerField()),
                ("duration_seconds", models.PositiveIntegerField()),
                ("temperature_celsius", models.DecimalField(decimal_places=2, max_digits=5)),
                ("recorded_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "session",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="device_readings",
                        to="scheduling.session",
                    ),
                ),
            ],
            options={"ordering": ["-recorded_at", "-id"]},
        ),
        migrations.AddIndex(
            model_name="devicereading",
            index=models.Index(fields=["session", "recorded_at"], name="reading_session_time_idx"),
        ),
        migrations.AddIndex(
            model_name="devicereading",
            index=models.Index(fields=["device_id", "recorded_at"], name="reading_device_time_idx"),
        ),
        migrations.AddConstraint(
            model_name="devicereading",
            constraint=models.CheckConstraint(
                condition=models.Q(intensity__gte=0, intensity__lte=100), name="reading_intensity_range"
            ),
        ),
        migrations.AddConstraint(
            model_name="devicereading",
            constraint=models.CheckConstraint(
                condition=models.Q(duration_seconds__gte=1, duration_seconds__lte=86400),
                name="reading_duration_range",
            ),
        ),
        migrations.AddConstraint(
            model_name="devicereading",
            constraint=models.CheckConstraint(
                condition=models.Q(temperature_celsius__gte=-50, temperature_celsius__lte=150),
                name="reading_temperature_range",
            ),
        ),
    ]
