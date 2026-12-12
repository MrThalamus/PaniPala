"""SMS templates (MASTER_PROMPT 6.7). Bangla + English, short (<= 2 Unicode segments).

Use ASCII digits and codes so people can reply. Dates as "12 Dec" (English month even in Bangla), times HH:MM.
Templates for later kinds are added in the phase that introduces them.
"""

from datetime import date, datetime

from django.utils import timezone

SMS_TEMPLATES: dict[str, dict[str, str]] = {
    "booking_confirmed": {
        "bn": "PaniPala: {date} {start}-{end} পালা নিশ্চিত। দর {rate}৳/ঘণ্টা। বুকিং {booking_code}",
        "en": "PaniPala: {date} {start}-{end} turn confirmed. Rate Tk{rate}/h. Booking {booking_code}",
    },
    "booking_removed": {
        "bn": "PaniPala: {date} স্লট {slot} বাতিল করেছেন মালিক। কারণ: {reason}",
        "en": "PaniPala: The owner cancelled your {date} slot {slot}. Reason: {reason}",
    },
}

REASON_MAX = 60  # keep removal SMS within 2 segments


def sms_date(d) -> str:
    """date/datetime/ISO string -> '12 Dec'."""
    if isinstance(d, str):
        d = date.fromisoformat(d[:10])
    if isinstance(d, datetime):
        d = timezone.localtime(d).date()
    return f"{d.day} {d.strftime('%b')}"


def render(kind: str, lang: str, params: dict) -> str | None:
    """SMS text for `kind` in `lang` ('bn'/'en'), or None if the kind has no SMS template."""
    templates = SMS_TEMPLATES.get(kind)
    if not templates:
        return None
    values = dict(params)
    if "date" in values:
        values["date"] = sms_date(values["date"])
    if "reason" in values:
        values["reason"] = str(values["reason"])[:REASON_MAX]
    return templates.get(lang, templates["en"]).format(**values)
