"""Booking state machine (MASTER_PROMPT section 5).

`transition()` is the only code that changes `Booking.status`.
"""

from datetime import timedelta

from django.db import IntegrityError, transaction

from apps.billing import season
from apps.billing.engine import Ev, compute_bill
from apps.billing.services import create_bill_for
from apps.core import timeutil
from apps.core.audit import audit
from apps.core.codes import unique_code
from apps.core.exceptions import DomainError, validation_error
from apps.subscriptions.models import owner_plan_active

from .models import Booking, TurnEvent

S = Booking.Status

BOOKING_WINDOW_DAYS = 14
CANCEL_BEFORE = timedelta(hours=2)
NO_SHOW_AFTER = timedelta(minutes=15)
START_EARLY = timedelta(minutes=30)
DEVICE_CLOCK_CLAMP = timedelta(minutes=2)
CLOCK_FLAG_AFTER = timedelta(hours=12)

# action -> (allowed from-statuses, to-status)
TABLE: dict[str, tuple[tuple[str, ...], str]] = {
    "confirm": ((S.REQUESTED,), S.CONFIRMED),
    "remove": ((S.REQUESTED, S.CONFIRMED), S.REMOVED),
    "cancel": ((S.REQUESTED, S.CONFIRMED), S.CANCELLED),
    "no_show": ((S.CONFIRMED,), S.NO_SHOW),
    "start": ((S.CONFIRMED,), S.RUNNING),
    "pause": ((S.RUNNING,), S.PAUSED),
    "resume": ((S.PAUSED,), S.RUNNING),
    "stop": ((S.RUNNING, S.PAUSED), S.COMPLETED),
}
ACTIONS = ("create", *TABLE)
EVENT_ACTIONS = ("start", "pause", "resume", "stop")
OWNER_ACTIONS = ("confirm", "remove", "no_show", "start", "pause", "resume", "stop")


def on_transition(booking: Booking, action: str) -> None:
    """Notification hook. Wired to notifications in Phase 5/6; does nothing yet."""
    return None


def _err(code: str, message: str, status: int = 409) -> DomainError:
    return DomainError(code, message, status=status)


def _invalid(booking: Booking, action: str) -> DomainError:
    return _err("invalid_transition", f"Cannot {action} a booking that is {booking.status}.")


def _forbidden() -> DomainError:
    return _err("forbidden", "You cannot do this for this booking.", 403)


def _plan_inactive() -> DomainError:
    return _err("plan_inactive", "The pump owner's plan is not active.", 403)


def _snapshot(b: Booking) -> dict:
    return {
        "status": b.status, "locked_rate": b.locked_rate, "removal_reason": b.removal_reason,
        "started_at": b.started_at, "ended_at": b.ended_at,
    }


def _audit_source(source: str) -> str:
    return source if source in ("app", "sms", "offline_sync", "system") else "app"


# --- create ----------------------------------------------------------------------

def _create(actor, now, source, data) -> Booking:
    if actor is None or actor.role != "farmer":
        raise _forbidden()
    pump, plot, date = data["pump"], data["plot"], data["date"]
    slot_no = int(data["slot_no"])

    if not pump.is_active:
        raise _err("invalid_transition", "This pump is not taking bookings.")
    if not owner_plan_active(pump.owner):
        raise _plan_inactive()

    errors: dict[str, list[str]] = {}
    if plot.farmer_id != actor.pk:
        errors["plot"] = ["not_yours"]
    today = timeutil.localdate(now)
    if not today <= date <= today + timedelta(days=BOOKING_WINDOW_DAYS):
        errors["date"] = ["out_of_window"]
    elif not pump.in_season(date):
        errors["date"] = ["out_of_season"]
    if not 1 <= slot_no <= pump.slot_count:
        errors["slot_no"] = ["invalid"]
    if errors:
        raise validation_error(errors)

    start_t, end_t = pump.slot_times(slot_no)
    slot_start, slot_end = timeutil.local_dt(date, start_t), timeutil.local_dt(date, end_t)
    if slot_start <= now:
        raise validation_error({"slot_no": ["past"]})

    taken = Booking.objects.filter(pump=pump, date=date, slot_no=slot_no, status__in=Booking.ACTIVE_STATUSES)
    if taken.exists():
        raise _err("slot_taken", "This slot is already taken.")
    try:
        with transaction.atomic():
            return Booking.objects.create(
                code=unique_code(Booking), pump=pump, farmer=actor, plot=plot, date=date, slot_no=slot_no,
                slot_start=slot_start, slot_end=slot_end, status=S.REQUESTED,
                source="sms" if source == "sms" else "app",
            )
    except IntegrityError:  # lost a race for the slot (uniq_active_slot)
        raise _err("slot_taken", "This slot is already taken.") from None


# --- turn events (MASTER_PROMPT 6.3) ---------------------------------------------

def _add_event(booking: Booking, type_: str, actor, now, source: str, data: dict, reason: str = "") -> TurnEvent:
    device_time = data.get("device_time")
    if device_time is None or device_time > now + DEVICE_CLOCK_CLAMP:
        effective = now
    else:
        effective = device_time
    last = booking.events.order_by("-effective_time", "-id").first()
    if last is not None and effective < last.effective_time:
        raise _err("out_of_order", "This event is older than the previous event of this turn.")
    return TurnEvent.objects.create(
        booking=booking, type=type_, reason=reason, note=(data.get("note") or "")[:200],
        device_time=device_time, effective_time=effective, actor=actor,
        source="system" if actor is None else source,
        client_uuid=data.get("client_uuid"),
        clock_flag=device_time is not None and abs(device_time - now) > CLOCK_FLAG_AFTER,
    )


# --- per-action rules ---------------------------------------------------------------

def _check_actor(b: Booking, action: str, actor) -> None:
    if action == "stop" and actor is None:
        return  # system stop (R5)
    if actor is None:
        raise _forbidden()
    if action in OWNER_ACTIONS and actor.pk != b.pump.owner_id:
        raise _forbidden()
    if action == "cancel" and actor.pk != b.farmer_id:
        raise _forbidden()


def _apply(b: Booking, action: str, actor, now, source: str, data: dict) -> None:
    if action == "confirm":
        if not owner_plan_active(b.pump.owner):
            raise _plan_inactive()
        b.billing_mode = b.pump.billing_mode  # R13: mode lock at confirmation
        if b.billing_mode == season.PER_BIGHA:
            # R14: link to (or create) the plot's season agreement; installment 1 is issued with it.
            b.agreement, b._new_season_bill = season.attach_agreement(b, actor, _audit_source(source), now)
        else:
            b.locked_rate = b.pump.hourly_rate  # R3: price lock at confirmation

    elif action == "remove":
        reason = (data.get("reason") or "").strip()
        if not reason:
            raise validation_error({"reason": ["required"]})
        b.removal_reason = reason[:200]

    elif action == "cancel":
        if now > b.slot_start - CANCEL_BEFORE:
            raise _err("too_late_to_cancel", "Bookings can be cancelled until 2 hours before the slot.")

    elif action == "no_show":
        if now < b.slot_start + NO_SHOW_AFTER:
            raise _err("too_early_for_no_show", "No-show can be marked 15 minutes after the slot starts.")

    elif action == "start":
        today = timeutil.localdate(now)
        if b.date < today:
            raise _invalid(b, action)
        if b.date > today or now < b.slot_start - START_EARLY:
            raise _err("too_early_to_start", "A turn can start at most 30 minutes before its slot.")
        if not owner_plan_active(b.pump.owner):
            raise _plan_inactive()
        busy = Booking.objects.filter(pump_id=b.pump_id, status__in=(S.RUNNING, S.PAUSED)).exclude(pk=b.pk)
        if busy.exists():
            raise _err("pump_busy", "Another turn is running on this pump.")
        ev = _add_event(b, "start", actor, now, source, data)
        b.started_at = ev.effective_time

    elif action == "pause":
        reason = data.get("reason") or ""
        if reason not in TurnEvent.PAUSE_REASONS:
            raise validation_error({"reason": ["required" if not reason else "invalid"]})
        _add_event(b, "pause", actor, now, source, data, reason=reason)

    elif action == "resume":
        _add_event(b, "resume", actor, now, source, data)

    elif action == "stop":
        if actor is None:
            b.auto_stopped = True
            ev = _add_event(b, "stop", None, now, "system", data, reason=TurnEvent.Reason.AUTO_PAUSE_LIMIT)
        else:
            ev = _add_event(b, "stop", actor, now, source, data)
        b.ended_at = ev.effective_time
        # Run record (both modes): the billing engine's run/paused time, rate ignored.
        events = b.events.order_by("effective_time", "id")
        calc = compute_bill([Ev(e.type, e.effective_time, e.reason) for e in events], 0)
        b.run_seconds, b.paused_seconds = calc.run_seconds, calc.paused_seconds


# --- entry point ----------------------------------------------------------------------

def transition(booking: Booking | None, action: str, actor, *, source: str = "app", ip: str | None = None,
               **data) -> Booking:
    """Validate and apply `action`. Returns the updated booking.

    - `create`: pass booking=None and data pump=, plot=, date=, slot_no=.
    - `remove`: reason=.  `pause`: reason= (power_cut|pump_fault|farmer_request|other).
    - turn events accept device_time=, client_uuid=, note=.
    - `stop` with actor=None is a system stop (R5 auto_pause_limit).
    Notifications are sent by the caller (hook: on_transition).
    """
    if action not in ACTIONS:
        raise ValueError(f"unknown action {action!r}")
    now = timeutil.now()
    if actor is None:
        source = "system"

    with transaction.atomic():
        if action == "create":
            result = _create(actor, now, source, data)
            before: dict = {}
        else:
            if booking is None:
                raise ValueError("booking is required")
            result = Booking.objects.select_for_update().select_related("pump").get(pk=booking.pk)
            _check_actor(result, action, actor)
            allowed_from, to_status = TABLE[action]
            if result.status not in allowed_from:
                raise _invalid(result, action)
            before = _snapshot(result)
            _apply(result, action, actor, now, source, data)
            result.status = to_status
            result.save()
            if action == "stop" and result.billing_mode == season.HOURLY:
                create_bill_for(result, actor=actor, source=_audit_source(source), now=now)
        audit(actor, f"booking.{action}", result, before, _snapshot(result), source=_audit_source(source), ip=ip)

    if booking is not None and booking is not result:
        booking.refresh_from_db()
        if hasattr(result, "_new_season_bill"):
            booking._new_season_bill = result._new_season_bill
    on_transition(result, action)
    return result
