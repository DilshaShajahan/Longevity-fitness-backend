from django.contrib import admin

from .models import Trainer, TrainerAvailability


class AvailabilityInline(admin.TabularInline):
    model = TrainerAvailability
    extra = 0


@admin.register(Trainer)
class TrainerAdmin(admin.ModelAdmin):
    list_display = ("full_name", "email", "specialization", "is_active")
    search_fields = ("first_name", "last_name", "email")
    inlines = [AvailabilityInline]
