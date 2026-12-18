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
    new_bill = getattr(b, "_new_season_bill", None)
    away = _farmer_away(b.farmer, timeutil.now())
    if b.billing_mode == "per_bigha":
        from apps.billing.season import agreement_params, season_bill_params

        # The season variant states the season charge, so it is always sent by SMS when it starts an agreement.
        notify(b.farmer, "booking_confirmed", {**booking_params(b), **agreement_params(b.agreement)},
               sms=away or new_bill is not None)
        if new_bill is not None:
            notify(b.farmer, "bill_issued", season_bill_params(new_bill), sms=True)
    else:
        notify(b.farmer, "booking_confirmed", {**booking_params(b), "rate": b.locked_rate}, sms=away)
    return b


def remove_booking(b: Booking, owner, reason: str, source: str = "app") -> Booking:
    b = transition(b, "remove", owner, source=source, reason=reason)
    notify(b.farmer, "booking_removed", {**booking_params(b), "reason": b.removal_reason}, sms=True)
    return b


def cancel_booking(b: Booking, farmer, source: str = "app") -> Booking:
    b = transition(b, "cancel", farmer, source=source)
    notify(b.pump.owner, "booking_cancelled", booking_params(b), sms=False)
    return b


# --- turns (MASTER_PROMPT 6.3, R4-R6, R9) -------------------------------------------------------

EVENT_TYPES = ("start", "pause", "resume", "stop")
SHIFT_NOTIFY_AFTER = timedelta(minutes=5)


def _hhmm(dt) -> str:
    return timezone.localtime(dt).strftime("%H:%M")


def next_confirmed(b: Booking) -> Booking | None:
    """The next confirmed turn of the same pump on the same day."""
    return (Booking.objects.select_related("farmer", "pump")
            .filter(pump_id=b.pump_id, date=b.date, status="confirmed", slot_start__gt=b.slot_start)
            .order_by("slot_start").first())


def send_turn_next(nxt: Booking, now, start=None) -> None:
    """turn_next SMS once per booking (next_alert_sent_at guards it)."""
    nxt.next_alert_sent_at = now
    nxt.save(update_fields=["next_alert_sent_at", "updated_at"])
    start = start or nxt.shift_alert_start or nxt.slot_start
    notify(nxt.farmer, "turn_next", {**booking_params(nxt), "start": _hhmm(start)}, sms=True)


def _notify_shift(b: Booking, action: str, now) -> None:
    """If this turn moves the next farmer's estimated start by >= 5 min, tell them (turn_shifted)."""
    from .live import expected_end

    nxt = next_confirmed(b)
    if nxt is None:
        return
    end = now if action == "stop" else expected_end(b, now)
    estimate = max(nxt.slot_start, end)
    baseline = nxt.shift_alert_start or nxt.slot_start
    if abs(estimate - baseline) >= SHIFT_NOTIFY_AFTER:
        nxt.shift_alert_start = estimate
        nxt.save(update_fields=["shift_alert_start", "updated_at"])
        notify(nxt.farmer, "turn_shifted", {**booking_params(nxt), "start": _hhmm(estimate)}, sms=True)


def _after_event(b: Booking, action: str, now) -> None:
    if action == "stop":
        from apps.billing.services import bill_params

        if b.billing_mode == "per_bigha":
            notify(b.farmer, "turn_recorded", {**booking_params(b), "minutes": (b.run_seconds or 0) // 60,
                                               "paused": (b.paused_seconds or 0) // 60}, sms=True)
        else:
            notify(b.farmer, "bill_issued", bill_params(b.bill), sms=True)
        nxt = next_confirmed(b)
        if nxt is not None and nxt.next_alert_sent_at is None:
            send_turn_next(nxt, now, start=max(nxt.slot_start, now))
    if action in ("pause", "resume", "stop"):
        _notify_shift(b, action, now)


def turn_event(b: Booking, owner, type_: str, *, reason: str = "", note: str = "", device_time=None,
               client_uuid=None, source: str = "app") -> tuple[Booking, bool]:
    """Start/pause/resume/stop. Returns (booking, duplicate). A repeated client_uuid changes nothing."""
    from django.db import IntegrityError

    from apps.core.exceptions import validation_error

    from .models import TurnEvent

    if type_ not in EVENT_TYPES:
        raise validation_error({"type": ["invalid_choice"]})
    if client_uuid and TurnEvent.objects.filter(client_uuid=client_uuid).exists():
        b.refresh_from_db()
        return b, True
    try:
        b = transition(b, type_, owner, source=source, reason=reason, note=note, device_time=device_time,
                       client_uuid=client_uuid)
    except IntegrityError:
        if client_uuid and TurnEvent.objects.filter(client_uuid=client_uuid).exists():  # concurrent duplicate
            b.refresh_from_db()
            return b, True
        raise
    _after_event(b, type_, timeutil.now())
    return b, False


def auto_stop(b: Booking) -> Booking:
    """R5: system stop after one continuous pause > 60 min (jobs runner)."""
    b = transition(b, "stop", None)
    _after_event(b, "stop", timeutil.now())
    return b


def no_show(b: Booking, owner, source: str = "app") -> Booking:
    b = transition(b, "no_show", owner, source=source)
    notify(b.farmer, "turn_no_show", booking_params(b), sms=True)
    return b
