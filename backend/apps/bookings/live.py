"""Live turn state for polling clients (MASTER_PROMPT 7.1 `Live`)."""

from django.utils import timezone

from apps.billing.engine import Ev, amount_for, live_state
from apps.core import timeutil

from .models import Booking
from .serializers import TurnEventSerializer

QUEUE_STATUSES = ("confirmed", "running", "paused")


def engine_events(b: Booking, events=None) -> list[Ev]:
    events = events if events is not None else b.events.order_by("effective_time", "id")
    return [Ev(e.type, e.effective_time, e.reason) for e in events]


def queue_position(b: Booking) -> int:
    """Bookings of the same pump and day with a smaller slot that are still ahead (0 = your turn / running)."""
    if b.status in ("running", "paused"):
        return 0
    return Booking.objects.filter(pump_id=b.pump_id, date=b.date, slot_no__lt=b.slot_no,
                                  status__in=QUEUE_STATUSES).count()


def live_for(b: Booking, now=None) -> dict:
    now = now or timeutil.now()
    events = list(b.events.select_related("actor").order_by("effective_time", "id"))
    st = live_state(engine_events(b, events), now, b.slot_start, b.slot_end)
    rate = b.locked_rate or 0
    return {
        "booking_id": b.pk,
        "status": st["status"],
        "server_time": timezone.localtime(now).isoformat(),
        "run_seconds": st["run_seconds"],
        "paused_seconds": st["paused_seconds"],
        "current_pause_seconds": st["current_pause_seconds"],
        "makeup_seconds": st["makeup_seconds"],
        "expected_end": timezone.localtime(st["expected_end"]).isoformat(),
        "overrun_seconds": st["overrun_seconds"],
        "queue_position": queue_position(b),
        "events": TurnEventSerializer(events, many=True).data,
        "locked_rate": b.locked_rate,
        # per_bigha turns have no per-turn bill, so no estimate (BIGHA_MODE 5).
        "estimated_amount_taka": None if b.billing_mode == "per_bigha" else amount_for(st["run_seconds"] // 60, rate),
        "billing_mode": b.billing_mode,
    }


def expected_end(b: Booking, now):
    return live_state(engine_events(b), now, b.slot_start, b.slot_end)["expected_end"]
