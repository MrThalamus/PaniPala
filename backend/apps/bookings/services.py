"""Booking write services: run the state machine, then notify (MASTER_PROMPT 3.2, 6.4, 6.7)."""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.core import timeutil
from apps.core.audit import audit
from apps.notifications.services import notify

from .models import Booking
from .state import transition

PRIORITY_WINDOW = timedelta(days=7)
CONFIRM_SMS_IF_AWAY = timedelta(hours=24)


def booking_params(b: Booking) -> dict:
    """JSON-safe params for notifications (frontend renders `notif.<kind>`)."""
    return {
        "booking_id": b.pk,
        "booking_code": b.code,
        "pump": b.pump.name,
        "farmer": b.farmer.name,
        "date": b.date.isoformat(),
        "slot": b.slot_no,
        "start": timezone.localtime(b.slot_start).strftime("%H:%M"),
        "end": timezone.localtime(b.slot_end).strftime("%H:%M"),
    }


def _apply_priority(b: Booking, now) -> None:
    """6.4: after an auto-stop (R5), the farmer's next request at that pump within 7 days is priority."""
    source = (Booking.objects.select_for_update()
              .filter(pump_id=b.pump_id, farmer_id=b.farmer_id, auto_stopped=True, priority_used_by__isnull=True,
                      ended_at__gte=now - PRIORITY_WINDOW)
              .exclude(pk=b.pk).order_by("ended_at").first())
    if source is None:
        return
    b.is_priority = True
    b.save(update_fields=["is_priority", "updated_at"])
    source.priority_used_by = b
    source.save(update_fields=["priority_used_by", "updated_at"])
    audit(None, "booking.priority", b, {}, {"is_priority": True, "from_booking": source.pk}, source="system")


def create_booking(farmer, pump, plot, date, slot_no, source: str = "app") -> Booking:
    with transaction.atomic():
        b = transition(None, "create", farmer, source=source, pump=pump, plot=plot, date=date, slot_no=slot_no)
        _apply_priority(b, timeutil.now())
    notify(pump.owner, "booking_requested", {**booking_params(b), "is_priority": b.is_priority}, sms=False)
    return b


def _farmer_away(farmer, now) -> bool:
    return farmer.last_seen_at is None or now - farmer.last_seen_at > CONFIRM_SMS_IF_AWAY


def confirm_booking(b: Booking, owner, source: str = "app") -> Booking:
    b = transition(b, "confirm", owner, source=source)
    notify(b.farmer, "booking_confirmed", {**booking_params(b), "rate": b.locked_rate},
           sms=_farmer_away(b.farmer, timeutil.now()))
    return b


def remove_booking(b: Booking, owner, reason: str, source: str = "app") -> Booking:
    b = transition(b, "remove", owner, source=source, reason=reason)
    notify(b.farmer, "booking_removed", {**booking_params(b), "reason": b.removal_reason}, sms=True)
    return b


def cancel_booking(b: Booking, farmer, source: str = "app") -> Booking:
    b = transition(b, "cancel", farmer, source=source)
    notify(b.pump.owner, "booking_cancelled", booking_params(b), sms=False)
    return b
