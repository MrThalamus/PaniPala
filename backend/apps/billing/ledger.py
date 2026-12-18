"""Ledger (MASTER_PROMPT 6.5): never stored, always computed from bills and payments.

agreed   = accepted + auto_accepted + adjusted bills
pending  = pending bills
disputed = disputed + kept bills
paid     = confirmed payments; claimed = farmer_claimed payments
balance  = agreed - paid (negative = advance)
is_paid  = confirmed payments allocated FIFO over agreed bills by issued_at
"""

from collections import defaultdict

from django.db.models import Q
from django.utils import timezone

from .models import Bill, Payment


def _empty_row(pump, farmer) -> dict:
    return {
        "pump": {"id": pump.pk, "name": pump.name},
        "farmer": {"id": farmer.pk, "name": farmer.name, "phone": farmer.phone},
        "agreed_taka": 0, "pending_taka": 0, "disputed_taka": 0, "paid_taka": 0, "claimed_taka": 0,
        "balance_taka": 0, "oldest_unpaid_date": None,
    }


def _allocate(bills: list[Bill], paid: int) -> tuple[set[int], Bill | None]:
    """FIFO: returns (ids of fully paid agreed bills, oldest agreed bill not fully paid)."""
    remaining = paid
    paid_ids: set[int] = set()
    for bill in sorted((b for b in bills if b.status in Bill.AGREED_STATUSES), key=lambda b: (b.issued_at, b.pk)):
        if remaining >= bill.amount_taka:
            remaining -= bill.amount_taka
            paid_ids.add(bill.pk)
        else:
            return paid_ids, bill
    return paid_ids, None


def _pairs(bill_filter: Q, payment_filter: Q):
    """Group bills and payments by (pump_id, farmer_id)."""
    bills = defaultdict(list)
    payments = defaultdict(list)
    meta = {}
    for b in Bill.objects.filter(bill_filter).select_related("pump", "farmer", "booking"):
        bills[(b.pump_id, b.farmer_id)].append(b)
        meta[(b.pump_id, b.farmer_id)] = (b.pump, b.farmer)
    for p in Payment.objects.filter(payment_filter).select_related("pump", "farmer", "recorded_by"):
        payments[(p.pump_id, p.farmer_id)].append(p)
        meta.setdefault((p.pump_id, p.farmer_id), (p.pump, p.farmer))
    return bills, payments, meta


def _row(pump, farmer, bills: list[Bill], payments: list[Payment]) -> tuple[dict, set[int]]:
    row = _empty_row(pump, farmer)
    for b in bills:
        if b.status in Bill.AGREED_STATUSES:
            row["agreed_taka"] += b.amount_taka
        elif b.status in Bill.PENDING_STATUSES:
            row["pending_taka"] += b.amount_taka
        elif b.status in Bill.IN_DISPUTE_STATUSES:
            row["disputed_taka"] += b.amount_taka
    for p in payments:
        if p.status == Payment.Status.CONFIRMED:
            row["paid_taka"] += p.amount_taka
        elif p.status == Payment.Status.FARMER_CLAIMED:
            row["claimed_taka"] += p.amount_taka
    row["balance_taka"] = row["agreed_taka"] - row["paid_taka"]
    paid_ids, oldest = _allocate(bills, row["paid_taka"])
    row["oldest_unpaid_date"] = timezone.localtime(oldest.issued_at).date().isoformat() if oldest else None
    return row, paid_ids


def compute(bill_filter: Q, payment_filter: Q) -> tuple[list[dict], set[int], dict, dict]:
    """Rows for every (pump, farmer) pair matching the filters, plus paid bill ids and raw groups."""
    bills, payments, meta = _pairs(bill_filter, payment_filter)
    rows, paid = [], set()
    for key, (pump, farmer) in meta.items():
        row, ids = _row(pump, farmer, bills.get(key, []), payments.get(key, []))
        rows.append(row)
        paid |= ids
    rows.sort(key=lambda r: (r["pump"]["name"], r["farmer"]["name"]))
    return rows, paid, bills, payments


def pair_row(pump, farmer) -> dict:
    rows, _, _, _ = compute(Q(pump=pump, farmer=farmer), Q(pump=pump, farmer=farmer))
    return rows[0] if rows else _empty_row(pump, farmer)


def paid_bill_ids(bills) -> set[int]:
    """Fully paid bill ids for the (pump, farmer) pairs of `bills`."""
    pairs = {(b.pump_id, b.farmer_id) for b in bills}
    if not pairs:
        return set()
    q_b = Q()
    q_p = Q()
    for pump_id, farmer_id in pairs:
        q_b |= Q(pump_id=pump_id, farmer_id=farmer_id)
        q_p |= Q(pump_id=pump_id, farmer_id=farmer_id)
    return compute(q_b, q_p)[1]


def entries(bills_by_pair: dict, payments_by_pair: dict, paid_ids: set[int]) -> list[dict]:
    """Bills and payments merged, newest first."""
    out = []
    for group in bills_by_pair.values():
        for b in group:
            out.append({
                "type": "bill", "id": b.pk, "code": b.code, "date": timezone.localtime(b.issued_at).isoformat(),
                "pump": {"id": b.pump_id, "name": b.pump.name}, "amount_taka": b.amount_taka, "status": b.status,
                "is_paid": b.pk in paid_ids, "billed_minutes": b.billed_minutes,
                "kind": b.kind, "installment_no": b.installment_no, "installment_count": b.installment_count,
            })
    for group in payments_by_pair.values():
        for p in group:
            out.append({
                "type": "payment", "id": p.pk, "date": timezone.localtime(p.created_at).isoformat(),
                "pump": {"id": p.pump_id, "name": p.pump.name}, "amount_taka": p.amount_taka, "status": p.status,
                "method": p.method,
            })
    out.sort(key=lambda e: e["date"], reverse=True)
    return out


def dues_rows(owner, pump_id=None) -> list[dict]:
    """Owner dues board: farmers with balance > 0 or pending/disputed > 0, oldest unpaid first."""
    q_b = Q(pump__owner=owner)
    q_p = Q(pump__owner=owner)
    if pump_id:
        q_b &= Q(pump_id=pump_id)
        q_p &= Q(pump_id=pump_id)
    rows, _, _, _ = compute(q_b, q_p)
    rows = [r for r in rows if r["balance_taka"] > 0 or r["pending_taka"] > 0 or r["disputed_taka"] > 0]
    rows.sort(key=lambda r: (r["oldest_unpaid_date"] is None, r["oldest_unpaid_date"] or "", r["farmer"]["name"]))
    return rows
