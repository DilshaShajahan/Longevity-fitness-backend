from django.contrib import admin

from .models import DeviceReading


@admin.register(DeviceReading)
class DeviceReadingAdmin(admin.ModelAdmin):
    list_display = ("id", "device_id", "session", "intensity", "duration_seconds", "temperature_celsius", "recorded_at")
    list_filter = ("device_id",)
