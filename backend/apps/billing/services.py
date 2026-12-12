"""Billing write services. All writes run inside transaction.atomic() and write AuditLog."""

from django.db import transaction

from apps.core import timeutil
from apps.core.audit import audit
from apps.core.codes import unique_code

from .engine import Ev, compute_bill
from .models import Bill


def create_bill_for(booking, actor=None, source: str = "system", now=None) -> Bill:
    """Create the pending Bill for a just-stopped booking (called by bookings.state on stop)."""
    now = now or timeutil.now()
    with transaction.atomic():
        events = list(booking.events.order_by("effective_time", "id"))
        calc = compute_bill([Ev(e.type, e.effective_time, e.reason) for e in events], booking.locked_rate)
        bill = Bill.objects.create(
            code=unique_code(Bill),
            booking=booking,
            pump_id=booking.pump_id,
            farmer_id=booking.farmer_id,
            run_seconds=calc.run_seconds,
            paused_seconds=calc.paused_seconds,
            billed_minutes=calc.billed_minutes,
            original_minutes=calc.billed_minutes,
            rate=booking.locked_rate,
            amount_taka=calc.amount_taka,
            original_amount_taka=calc.amount_taka,
            status=Bill.Status.PENDING,
            issued_at=now,
            clock_flag=any(e.clock_flag for e in events),
        )
        audit(actor, "bill.issue", bill, {}, {
            "status": bill.status, "billed_minutes": bill.billed_minutes,
            "rate": bill.rate, "amount_taka": bill.amount_taka,
        }, source=source)
    return bill
