import django_filters

from .models import DeviceReading


class DeviceReadingFilter(django_filters.FilterSet):
    recorded_from = django_filters.IsoDateTimeFilter(field_name="recorded_at", lookup_expr="gte")
    recorded_to = django_filters.IsoDateTimeFilter(field_name="recorded_at", lookup_expr="lte")

    class Meta:
        model = DeviceReading
        fields = ["session", "device_id"]
