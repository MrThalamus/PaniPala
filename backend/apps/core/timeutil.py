"""Time helpers. All datetimes are aware; local time is Asia/Dhaka (settings.TIME_ZONE)."""

from datetime import date, datetime, time

from django.utils import timezone


def now() -> datetime:
    return timezone.now()


def today() -> date:
    return timezone.localdate()


def localdate(dt: datetime) -> date:
    """Local (Asia/Dhaka) calendar date of an aware datetime."""
    return timezone.localdate(dt)


def local_dt(d: date, t: time) -> datetime:
    """Aware datetime for a local (Asia/Dhaka) date and time of day."""
    return timezone.make_aware(datetime.combine(d, t), timezone.get_default_timezone())
