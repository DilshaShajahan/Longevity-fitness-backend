import django_filters

from .models import Assessment


class AssessmentFilter(django_filters.FilterSet):
    assessed_from = django_filters.IsoDateTimeFilter(field_name="assessed_at", lookup_expr="gte")
    assessed_to = django_filters.IsoDateTimeFilter(field_name="assessed_at", lookup_expr="lte")

    class Meta:
        model = Assessment
        fields = ["client", "trainer", "session"]
