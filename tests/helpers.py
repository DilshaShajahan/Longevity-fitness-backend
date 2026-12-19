import datetime as dt

from django.utils import timezone


def slot(days=3, hour=10, minute=0, length=60):
    """A timezone-aware (start, end) pair `days` ahead, in the project's local timezone."""
    base = timezone.localtime(timezone.now()) + dt.timedelta(days=days)
    start = base.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return start, start + dt.timedelta(minutes=length)


def session_payload(client, trainer, start, end, **extra):
    return {
        "client": client.pk,
        "trainer": trainer.pk,
        "start_time": start.isoformat(),
        "end_time": end.isoformat(),
        **extra,
    }
