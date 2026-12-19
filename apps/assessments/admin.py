from django.contrib import admin

from .models import Assessment, AssessmentReport


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ("id", "client", "weight_kg", "height_cm", "bmi", "assessed_at")
    readonly_fields = ("bmi",)


@admin.register(AssessmentReport)
class AssessmentReportAdmin(admin.ModelAdmin):
    list_display = ("id", "assessment", "status", "attempts", "completed_at")
    list_filter = ("status",)
