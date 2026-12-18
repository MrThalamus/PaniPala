"""Billing write services. All writes run inside transaction.atomic() and write AuditLog."""

from datetime import timedelta

from django.db import transaction

from apps.core import timeutil
from apps.core.audit import audit
from apps.core.codes import unique_code
from apps.core.exceptions import DomainError, validation_error

from .engine import Ev, amount_for, compute_bill
from .models import Bill, Payment

AUTO_ACCEPT_AFTER = timedelta(hours=72)  # R7
REMINDER_AFTER = timedelta(hours=24)  # R7
DUES_REMINDER_EVERY = timedelta(hours=24)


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
    """JSON-safe notification params for a bill (season bills carry mode="season")."""
    if bill.kind == Bill.Kind.SEASON:
        from .season import season_bill_params

        return season_bill_params(bill)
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


def _locked_bill(bill: Bill) -> Bill:
    return (Bill.objects.select_for_update().select_related("booking", "agreement", "pump__owner", "farmer")
            .get(pk=bill.pk))


def _wrong_state(bill: Bill, action: str) -> DomainError:
    return DomainError("invalid_transition", f"Cannot {action} a bill that is {bill.status}.", status=409)


def _snap(bill: Bill) -> dict:
    if bill.kind == Bill.Kind.SEASON:
        return {"status": bill.status, "area_decimal": bill.area_decimal, "amount_taka": bill.amount_taka,
                "claimed_area_decimal": bill.claimed_area_decimal}
    return {"status": bill.status, "billed_minutes": bill.billed_minutes, "amount_taka": bill.amount_taka,
            "claimed_minutes": bill.claimed_minutes}


def accept_bill(bill: Bill, farmer, source: str = "app") -> Bill:
    """Farmer accepts a pending bill, or a bill the owner kept after a dispute (R7, R8)."""
    with transaction.atomic():
        bill = _locked_bill(bill)
        if bill.status not in (Bill.Status.PENDING, Bill.Status.KEPT):
            raise _wrong_state(bill, "accept")
        before = _snap(bill)
        bill.status = Bill.Status.ACCEPTED
        bill.responded_at = timeutil.now()
        bill.save(update_fields=["status", "responded_at"])
        audit(farmer, "bill.accept", bill, before, _snap(bill), source=source)
    return bill


def dispute_bill(bill: Bill, farmer, claimed_minutes, reason: str, source: str = "app",
                 claimed_area_decimal=None) -> Bill:
    """R8: farmer claims fewer minutes (0 <= claimed < billed) with a reason. Pending bills only.
    Season bills (R17) take `claimed_area_decimal` instead (1 <= claimed < agreement area)."""
    from apps.notifications.services import notify

    if bill.kind == Bill.Kind.SEASON:
        return _dispute_season(bill, farmer, claimed_area_decimal, reason, source)
    errors = {}
    try:
        claimed = int(claimed_minutes)
    except (TypeError, ValueError):
        claimed = None
        errors["claimed_minutes"] = ["invalid"]
    reason = str(reason or "").strip()
    if not reason:
        errors["reason"] = ["required"]
    with transaction.atomic():
        bill = _locked_bill(bill)
        if bill.status != Bill.Status.PENDING:
            raise _wrong_state(bill, "dispute")
        if claimed is not None and not 0 <= claimed < bill.billed_minutes:
            errors["claimed_minutes"] = ["must_be_less" if claimed >= 0 else "min_value"]
        if errors:
            raise validation_error(errors)
        before = _snap(bill)
        bill.status = Bill.Status.DISPUTED
        bill.claimed_minutes = claimed
        bill.dispute_reason = reason[:200]
        bill.responded_at = timeutil.now()
        bill.save(update_fields=["status", "claimed_minutes", "dispute_reason", "responded_at"])
        audit(farmer, "bill.dispute", bill, before, _snap(bill), source=source)
    notify(bill.pump.owner, "bill_disputed", {**bill_params(bill), "claimed": claimed, "reason": bill.dispute_reason},
           sms=True)
    return bill


def _dispute_season(bill: Bill, farmer, claimed_area_decimal, reason: str, source: str) -> Bill:
    from apps.notifications.services import notify

    from .season import check_area_claim

    reason = str(reason or "").strip()
    if not reason:
        raise validation_error({"reason": ["required"]})
    with transaction.atomic():
        bill = _locked_bill(bill)
        if bill.status != Bill.Status.PENDING:
            raise _wrong_state(bill, "dispute")
        claimed = check_area_claim(bill, claimed_area_decimal)
        before = _snap(bill)
        bill.status = Bill.Status.DISPUTED
        bill.claimed_area_decimal = claimed
        bill.dispute_reason = reason[:200]
        bill.responded_at = timeutil.now()
        bill.save(update_fields=["status", "claimed_area_decimal", "dispute_reason", "responded_at"])
        audit(farmer, "bill.dispute", bill, before, _snap(bill), source=source)
    notify(bill.pump.owner, "bill_disputed", {**bill_params(bill), "claimed": claimed, "reason": bill.dispute_reason},
           sms=True)
    return bill


def resolve_bill(bill: Bill, owner, action: str, note: str, source: str = "app") -> Bill:
    """R8: owner adjusts (bill re-computed with the claimed minutes at the locked rate) or keeps (note required)."""
    from apps.notifications.services import notify

    note = str(note or "").strip()
    if action not in ("adjust", "keep"):
        raise validation_error({"action": ["invalid_choice"]})
    if action == "keep" and not note:
        raise validation_error({"note": ["required"]})
    with transaction.atomic():
        bill = _locked_bill(bill)
        if bill.status != Bill.Status.DISPUTED:
            raise _wrong_state(bill, "resolve")
        before = _snap(bill)
        if action == "adjust" and bill.kind == Bill.Kind.SEASON:
            from .season import adjust_season_bill

            adjust_season_bill(bill, owner, source)  # R17: agreement area/total, this bill, later pending bills
            bill.status = Bill.Status.ADJUSTED
        elif action == "adjust":
            bill.billed_minutes = bill.claimed_minutes
            bill.amount_taka = amount_for(bill.claimed_minutes, bill.rate)
            bill.status = Bill.Status.ADJUSTED
        else:
            bill.status = Bill.Status.KEPT
        bill.owner_note = note[:200]
        bill.save(update_fields=["billed_minutes", "amount_taka", "area_decimal", "status", "owner_note"])
        audit(owner, f"bill.{action}", bill, before, _snap(bill), source=source)
    notify(bill.farmer, "bill_resolved", {**bill_params(bill), "result": bill.status, "note": bill.owner_note},
           sms=True)
    return bill


# --- payments (R11) -------------------------------------------------------------------------------

def _payment_params(p: Payment) -> dict:
    from .ledger import pair_row

    return {"payment_id": p.pk, "pump": p.pump.name, "pump_id": p.pump_id, "farmer": p.farmer.name,
            "amount": p.amount_taka, "method": p.method, "balance": pair_row(p.pump, p.farmer)["balance_taka"]}


def _snap_payment(p: Payment) -> dict:
    return {"status": p.status, "amount_taka": p.amount_taka, "method": p.method}


def record_payment(owner, pump, farmer, amount_taka: int, method: str, bkash_trx_id: str = "", note: str = "",
                   client_uuid=None, source: str = "app") -> tuple[Payment, bool]:
    """Owner-recorded payment, confirmed at once. Idempotent by client_uuid. Returns (payment, duplicate)."""
    from apps.notifications.services import notify

    if client_uuid:
        existing = Payment.objects.filter(client_uuid=client_uuid).first()
        if existing:
            return existing, True
    now = timeutil.now()
    with transaction.atomic():
        p = Payment.objects.create(pump=pump, farmer=farmer, amount_taka=amount_taka, method=method,
                                   bkash_trx_id=(bkash_trx_id or "")[:30], status=Payment.Status.CONFIRMED,
                                   recorded_by=owner, note=(note or "")[:200], confirmed_at=now,
                                   client_uuid=client_uuid)
        audit(owner, "payment.record", p, {}, _snap_payment(p), source=source)
    notify(farmer, "payment_recorded", _payment_params(p), sms=True)
    return p, False


def claim_payment(farmer, pump, amount_taka: int, method: str, bkash_trx_id: str = "", note: str = "",
                  source: str = "app") -> Payment:
    """Farmer's "I paid" note: farmer_claimed until the owner confirms or rejects it."""
    from apps.notifications.services import notify

    with transaction.atomic():
        p = Payment.objects.create(pump=pump, farmer=farmer, amount_taka=amount_taka, method=method,
                                   bkash_trx_id=(bkash_trx_id or "")[:30], status=Payment.Status.FARMER_CLAIMED,
                                   recorded_by=farmer, note=(note or "")[:200])
        audit(farmer, "payment.claim", p, {}, _snap_payment(p), source=source)
    notify(pump.owner, "payment_claimed", _payment_params(p), sms=False)
    return p


def decide_claim(p: Payment, owner, confirm: bool, source: str = "app") -> Payment:
    from apps.notifications.services import notify

    with transaction.atomic():
        p = Payment.objects.select_for_update().select_related("pump", "farmer").get(pk=p.pk)
        if p.status != Payment.Status.FARMER_CLAIMED:
            raise DomainError("invalid_transition", f"Cannot change a payment that is {p.status}.", status=409)
        before = _snap_payment(p)
        if confirm:
            p.status, p.confirmed_at = Payment.Status.CONFIRMED, timeutil.now()
        else:
            p.status = Payment.Status.REJECTED
        p.save(update_fields=["status", "confirmed_at"])
        audit(owner, "payment.confirm" if confirm else "payment.reject", p, before, _snap_payment(p), source=source)
    if confirm:
        notify(p.farmer, "payment_recorded", _payment_params(p), sms=True)
    return p


def remind_dues(owner, pump, farmer) -> None:
    """Dues reminder SMS, at most once per 24 h per farmer and pump."""
    from apps.notifications.models import Notification
    from apps.notifications.services import notify

    from .ledger import pair_row

    now = timeutil.now()
    last = (Notification.objects.filter(user=farmer, kind="dues_reminder", params__pump_id=pump.pk,
                                        created_at__gt=now - DUES_REMINDER_EVERY)
            .order_by("-created_at").first())
    if last is not None:
        retry = int((last.created_at + DUES_REMINDER_EVERY - now).total_seconds()) + 1
        raise DomainError("rate_limited", "A reminder was sent in the last 24 hours.", status=429,
                          fields={"retry_after": retry})
    row = pair_row(pump, farmer)
    if row["balance_taka"] <= 0:
        raise DomainError("nothing_due", "This farmer owes nothing.", status=400)
    notify(farmer, "dues_reminder", {"pump": pump.name, "pump_id": pump.pk, "balance": row["balance_taka"]}, sms=True)
    audit(owner, "dues.remind", farmer, {}, {"pump_id": pump.pk, "balance": row["balance_taka"]})


def send_bill_reminder(bill: Bill, now=None) -> None:
    from apps.notifications.services import notify

    bill.reminder_sent_at = now or timeutil.now()
    bill.save(update_fields=["reminder_sent_at"])
    notify(bill.farmer, "bill_reminder", bill_params(bill), sms=True)
