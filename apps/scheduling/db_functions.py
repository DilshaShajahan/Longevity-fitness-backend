from django.contrib.postgres.fields import DateTimeRangeField
from django.db.models import Func


class TsTzRange(Func):
    """SQL ``TSTZRANGE(start, end, bounds)`` - used by the overlap exclusion constraints."""

    function = "TSTZRANGE"
    output_field = DateTimeRangeField()
