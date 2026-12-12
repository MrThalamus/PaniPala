"""Slot computation (MASTER_PROMPT 6.2). Slots are computed from the pump, never stored."""

from datetime import date

from apps.bookings.models import Booking
from apps.core import timeutil


def slots_for(pump, d: date, viewer, now=None) -> list[dict]:
    """[{slot_no, start "HH:MM", end "HH:MM", state}] with state free|taken|mine|past|closed.

    Farmers never see who holds a taken slot.
    """
    now = now or timeutil.now()
    in_season = pump.in_season(d)
    held = {}
    if in_season:
        held = {b.slot_no: b for b in Booking.objects.filter(pump=pump, date=d, status__in=Booking.ACTIVE_STATUSES)}
    is_farmer = getattr(viewer, "role", None) == "farmer"

    out = []
    for n in range(1, pump.slot_count + 1):
        start, end = pump.slot_times(n)
        booking = held.get(n)
        if not in_season:
            state = "closed"
        elif booking is not None and is_farmer and booking.farmer_id == viewer.pk:
            state = "mine"
        elif timeutil.local_dt(d, start) <= now:
            state = "past"
        elif booking is not None:
            state = "taken"
        else:
            state = "free"
        out.append({"slot_no": n, "start": start.strftime("%H:%M"), "end": end.strftime("%H:%M"), "state": state})
    return out
