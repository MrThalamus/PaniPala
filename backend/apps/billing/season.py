"""Per-bigha season billing (docs/BIGHA_MODE.md R13-R17). Writes run inside transaction.atomic() and write
AuditLog. Notifications are sent by the callers after the transaction, as elsewhere."""

from __future__ import annotations

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core import timeutil
from apps.core.audit import audit
from apps.core.codes import unique_code
from apps.core.exceptions import DomainError

from .engine import installment_amount, installment_due_dates, season_total
from .models import Bill, SeasonAgreement

PER_BIGHA = "per_bigha"
HOURLY = "hourly"


def _snap_agreement(a: SeasonAgreement) -> dict:
    return {"area_decimal": a.area_decimal, "bigha_rate": a.bigha_rate, "installments": a.installments,
            "total_taka": a.total_taka, "status": a.status}


def _snap_bill(bill: Bill) -> dict:
    return {"status": bill.status, "kind": bill.kind, "installment_no": bill.installment_no,
            "area_decimal": bill.area_decimal, "amount_taka": bill.amount_taka,
            "claimed_area_decimal": bill.claimed_area_decimal}


# --- confirm: agreement + installment 1 (R14, R16) -------------------------------------------------

def attach_agreement(booking, actor, source: str, now) -> tuple[SeasonAgreement, Bill | None]:
    """Called by bookings.state on confirm at a per_bigha pump, inside its transaction.

    Links the booking to the plot's agreement for the pump's current season, creating it (with locked area
    and rate) and issuing installment 1 if this is the first confirmed booking. Returns (agreement, new bill
    or None)."""
    from apps.pumps.models import Pump

    pump = Pump.objects.select_for_update().get(pk=booking.pump_id)  # serialise confirms per pump
    if not pump.bigha_rate:
        raise DomainError("bigha_rate_missing", "Set a rate per bigha for this pump first.", status=409)
    plot = booking.plot
    if not plot.area_decimal or plot.area_decimal < 1:
        raise DomainError("plot_area_missing", "This plot has no area. Add the plot size first.", status=409)

    existing = SeasonAgreement.objects.filter(pump=pump, plot_id=plot.pk, season_start=pump.season_start).first()
    if existing is not None:
        return existing, None

    total = season_total(plot.area_decimal, pump.bigha_rate)
    try:
        with transaction.atomic():  # savepoint: a lost race hits uniq_agreement_per_plot_season
            agreement = SeasonAgreement.objects.create(
                pump=pump, farmer_id=booking.farmer_id, plot_id=plot.pk,
                season_start=pump.season_start, season_end=pump.season_end,
                area_decimal=plot.area_decimal, original_area_decimal=plot.area_decimal,
                bigha_rate=pump.bigha_rate, installments=pump.installments,
                total_taka=total, original_total_taka=total, created_by_booking=booking,
            )
    except IntegrityError:
        return SeasonAgreement.objects.get(pump=pump, plot_id=plot.pk, season_start=pump.season_start), None
    audit(actor, "agreement.create", agreement, {}, _snap_agreement(agreement), source=source)
    bill, _ = issue_installment(agreement, 1, actor=actor, source=source, now=now)
    return agreement, bill


# --- installments (R16, R17) -----------------------------------------------------------------------

def _earlier_amounts(agreement: SeasonAgreement, k: int) -> list[int]:
    return list(agreement.bills.filter(kind=Bill.Kind.SEASON, installment_no__lt=k)
                .order_by("installment_no").values_list("amount_taka", flat=True))


def due_dates(agreement: SeasonAgreement):
    return installment_due_dates(agreement.season_start, agreement.season_end, agreement.installments)


def issue_installment(agreement: SeasonAgreement, k: int, actor=None, source: str = "system",
                      now=None) -> tuple[Bill, bool]:
    """Issue installment k of the agreement. Idempotent: returns (bill, created)."""
    now = now or timeutil.now()
    with transaction.atomic():
        existing = agreement.bills.filter(kind=Bill.Kind.SEASON, installment_no=k).first()
        if existing is not None:
            return existing, False
        amount = installment_amount(agreement.total_taka, agreement.installments, k,
                                    _earlier_amounts(agreement, k))
        try:
            with transaction.atomic():
                bill = Bill.objects.create(
                    code=unique_code(Bill), kind=Bill.Kind.SEASON, booking=None, agreement=agreement,
                    installment_no=k, installment_count=agreement.installments,
                    area_decimal=agreement.area_decimal, due_date=due_dates(agreement)[k - 1],
                    pump_id=agreement.pump_id, farmer_id=agreement.farmer_id,
                    run_seconds=0, paused_seconds=0, billed_minutes=0, original_minutes=0,
                    rate=agreement.bigha_rate, amount_taka=amount, original_amount_taka=amount,
                    status=Bill.Status.PENDING, issued_at=now,
                )
        except IntegrityError:  # issued concurrently (uniq_season_installment)
            return agreement.bills.get(kind=Bill.Kind.SEASON, installment_no=k), False
        audit(actor, "bill.issue", bill, {}, _snap_bill(bill), source=source)
    return bill, True


def next_installment_no(agreement: SeasonAgreement) -> int | None:
    issued = set(agreement.bills.filter(kind=Bill.Kind.SEASON).values_list("installment_no", flat=True))
    for k in range(1, agreement.installments + 1):
        if k not in issued:
            return k
    return None


# --- dispute / resolve (R17) ----------------------------------------------------------------------------

def check_area_claim(bill: Bill, claimed) -> int:
    """1 <= claimed < agreement.area_decimal, else 400 invalid_claim."""
    try:
        claimed = int(claimed)
    except (TypeError, ValueError):
        claimed = None
    if claimed is None or not 1 <= claimed < bill.agreement.area_decimal:
        raise DomainError("invalid_claim", "The plot size you claim must be at least 1 decimal and less than "
                                           "the area in the agreement.", status=400,
                          fields={"claimed_area_decimal": ["invalid"]})
    return claimed


def adjust_season_bill(bill: Bill, owner, source: str) -> list[Bill]:
    """Owner accepts the farmer's area claim on `bill` (locked, status disputed). Updates the agreement
    (area, total), recomputes this bill and any later installments that are still pending, so the season adds
    up to the new total. Agreed installments never change. Returns the other bills that changed."""
    agreement = SeasonAgreement.objects.select_for_update().get(pk=bill.agreement_id)
    before = _snap_agreement(agreement)
    agreement.area_decimal = bill.claimed_area_decimal
    agreement.total_taka = season_total(agreement.area_decimal, agreement.bigha_rate)
    agreement.save(update_fields=["area_decimal", "total_taka"])
    audit(owner, "agreement.adjust", agreement, before, _snap_agreement(agreement), source=source)

    bill.agreement = agreement  # keep notification params in step with the new total
    bill.area_decimal = agreement.area_decimal
    bill.amount_taka = installment_amount(agreement.total_taka, agreement.installments, bill.installment_no,
                                          _earlier_amounts(agreement, bill.installment_no))
    changed = []
    later = (Bill.objects.select_for_update().filter(agreement=agreement, kind=Bill.Kind.SEASON,
                                                       installment_no__gt=bill.installment_no,
                                                       status=Bill.Status.PENDING).order_by("installment_no"))
    for other in later:
        earlier = [bill.amount_taka if b.pk == bill.pk else b.amount_taka
                   for b in agreement.bills.filter(kind=Bill.Kind.SEASON, installment_no__lt=other.installment_no)
                   .order_by("installment_no")]
        o_before = _snap_bill(other)
        other.area_decimal = agreement.area_decimal
        other.amount_taka = installment_amount(agreement.total_taka, agreement.installments, other.installment_no,
                                               earlier)
        other.save(update_fields=["area_decimal", "amount_taka"])
        audit(owner, "bill.recompute", other, o_before, _snap_bill(other), source=source)
        changed.append(other)
    return changed


# --- params for notifications ---------------------------------------------------------------------------

def season_bill_params(bill: Bill) -> dict:
    a = bill.agreement
    return {
        "mode": "season",
        "bill_id": bill.pk,
        "code": bill.code,
        "agreement_id": a.pk,
        "pump": bill.pump.name,
        "farmer": bill.farmer.name,
        "date": timezone.localtime(bill.issued_at).date().isoformat(),
        "due_date": bill.due_date.isoformat() if bill.due_date else None,
        "area": bill.area_decimal,
        "rate": a.bigha_rate,
        "total": a.total_taka,
        "k": bill.installment_no,
        "n": bill.installment_count,
        "amount": bill.amount_taka,
    }


def agreement_params(agreement: SeasonAgreement) -> dict:
    return {"mode": "season", "agreement_id": agreement.pk, "area": agreement.area_decimal,
            "rate": agreement.bigha_rate, "total": agreement.total_taka, "n": agreement.installments}


# --- mode switch (R13) -----------------------------------------------------------------------------------

def billing_mode_locked(pump) -> bool:
    """A pump may switch mode only with no active agreement for its current season and no
    confirmed/running/paused booking."""
    if SeasonAgreement.objects.filter(pump=pump, season_start=pump.season_start, status="active").exists():
        return True
    return pump.bookings.filter(status__in=("confirmed", "running", "paused")).exists()


# --- jobs ---------------------------------------------------------------------------------------------------

def issue_due_installments(today=None) -> list[Bill]:
    """Installment k >= 2 of each active agreement once its due date has come. Idempotent."""
    today = today or timeutil.today()
    issued = []
    for agreement in SeasonAgreement.objects.filter(status="active", installments__gt=1).select_related("pump"):
        k = next_installment_no(agreement)
        while k is not None and due_dates(agreement)[k - 1] <= today:
            bill, created = issue_installment(agreement, k)
            if not created:
                break
            issued.append(bill)
            k = next_installment_no(agreement)
    return issued


def close_finished(today=None) -> int:
    """Label agreements `closed` the day after season_end. Open bills stay open."""
    today = today or timeutil.today()
    count = 0
    for agreement in SeasonAgreement.objects.filter(status="active", season_end__lt=today):
        with transaction.atomic():
            before = _snap_agreement(agreement)
            agreement.status = SeasonAgreement.Status.CLOSED
            agreement.save(update_fields=["status"])
            audit(None, "agreement.close", agreement, before, _snap_agreement(agreement), source="system")
        count += 1
    return count
