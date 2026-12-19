from django.contrib import admin

from .models import Session


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ("id", "client", "trainer", "start_time", "end_time", "status")
    list_filter = ("status",)
