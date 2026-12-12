"""Billing write services. All writes run inside transaction.atomic() and write AuditLog."""

from datetime import timedelta

from django.db import transaction

from apps.core import timeutil
from apps.core.audit import audit
from apps.core.codes import unique_code

from .engine import Ev, compute_bill
from .models import Bill

AUTO_ACCEPT_AFTER = timedelta(hours=72)  # R7
REMINDER_AFTER = timedelta(hours=24)  # R7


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


def bill_params(bill: Bill) -> dict:
    """JSON-safe notification params for a bill."""
    b = bill.booking
    return {
        "bill_id": bill.pk,
        "code": bill.code,
        "booking_id": b.pk,
        "booking_code": b.code,
        "pump": bill.pump.name,
        "farmer": bill.farmer.name,
        "date": b.date.isoformat(),
        "minutes": bill.billed_minutes,
        "rate": bill.rate,
        "amount": bill.amount_taka,
        "paused": bill.paused_seconds // 60,
    }


def auto_accept_bill(bill: Bill, now=None) -> Bill:
    """R7: a pending bill becomes auto_accepted after 72 h (system actor)."""
    from apps.notifications.services import notify

    now = now or timeutil.now()
    with transaction.atomic():
        bill = Bill.objects.select_for_update().get(pk=bill.pk)
        if bill.status != Bill.Status.PENDING:
            return bill
        bill.status = Bill.Status.AUTO_ACCEPTED
        bill.responded_at = now
        bill.save(update_fields=["status", "responded_at"])
        audit(None, "bill.auto_accept", bill, {"status": "pending"}, {"status": bill.status}, source="system")
    params = bill_params(bill)
    notify(bill.farmer, "bill_auto_accepted", params, sms=False)
    notify(bill.pump.owner, "bill_auto_accepted", params, sms=False)
    return bill


def send_bill_reminder(bill: Bill, now=None) -> None:
    from apps.notifications.services import notify

    bill.reminder_sent_at = now or timeutil.now()
    bill.save(update_fields=["reminder_sent_at"])
    notify(bill.farmer, "bill_reminder", bill_params(bill), sms=True)
