"""Accept/dispute/resolve, payments, ledger and dues (Phase 7)."""

import uuid
from datetime import date, timedelta

import pytest
import time_machine
from rest_framework.test import APIClient

from apps.applink.models import SmsMessage
from apps.billing.models import Bill, Payment
from apps.bookings.state import transition
from apps.core.models import AuditLog
from apps.notifications.models import Notification
from conftest import dhaka

pytestmark = pytest.mark.django_db


def as_user(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture(autouse=True)
def mock_sms(settings):
    settings.APPLINK_MODE = "mock"
    settings.SMS_ENABLED = True
    settings.SMS_FORCE_ENGLISH = False
    settings.SUBSCRIPTION_REQUIRED = True


def run_turn(owner, farmer, pump, plot, day, slot, minutes, pause_minutes=0):
    """Create, confirm and run a turn; returns the Bill. Uses its own frozen clock."""
    start_h = 6 + (slot - 1) * 2
    with time_machine.travel(dhaka(day.year, day.month, day.day, 5, 0) - timedelta(days=1), tick=False) as t:
        b = transition(None, "create", farmer, pump=pump, plot=plot, date=day, slot_no=slot)
        b = transition(b, "confirm", owner)
        t.move_to(dhaka(day.year, day.month, day.day, start_h, 0))
        b = transition(b, "start", owner)
        if pause_minutes:
            t.shift(timedelta(minutes=minutes // 2))
            b = transition(b, "pause", owner, reason="power_cut")
            t.shift(timedelta(minutes=pause_minutes))
            b = transition(b, "resume", owner)
            t.shift(timedelta(minutes=minutes - minutes // 2))
        else:
            t.shift(timedelta(minutes=minutes))
        b = transition(b, "stop", owner)
    return Bill.objects.get(booking=b)


@pytest.fixture
def karim_bill(owner, farmer, pump, plot):
    return run_turn(owner, farmer, pump, plot, date(2027, 2, 6), 1, 90, pause_minutes=35)


# --- accept / dispute / resolve ---------------------------------------------------------------------

def test_karim_accepts_owner_records_bkash_balance_zero(owner, farmer, pump, karim_bill):
    assert karim_bill.amount_taka == 150
    res = as_user(farmer).post(f"/api/bills/{karim_bill.id}/accept/")
    assert res.status_code == 200 and res.json()["status"] == "accepted" and res.json()["is_paid"] is False
    res = as_user(owner).post("/api/payments/", {"pump_id": pump.id, "farmer_id": farmer.id, "amount_taka": 150,
                                                 "method": "bkash", "bkash_trx_id": "9XK2L1"}, format="json")
    assert res.status_code == 201, res.json()
    pay = res.json()
    assert pay["status"] == "confirmed" and pay["recorded_by_name"] == "Rahim Mia" and pay["confirmed_at"]
    assert set(pay) == {"id", "pump", "farmer", "amount_taka", "method", "bkash_trx_id", "status", "note",
                        "recorded_by_name", "created_at", "confirmed_at"}
    for user in (farmer, owner):
        ledger = as_user(user).get("/api/ledger/").json()
        row = ledger["rows"][0]
        assert (row["agreed_taka"], row["paid_taka"], row["balance_taka"]) == (150, 150, 0)
        assert row["oldest_unpaid_date"] is None
    assert as_user(farmer).get(f"/api/bills/{karim_bill.id}/").json()["is_paid"] is True
    sms = SmsMessage.objects.get(kind="payment_recorded")
    assert sms.body == "PaniPala: 150৳ (bKash) জমা হয়েছে। বাকি 0৳।"


def test_dispute_then_adjust(owner, farmer, karim_bill):
    res = as_user(farmer).post(f"/api/bills/{karim_bill.id}/dispute/", {"claimed_minutes": 80, "reason": "pump was weak"},
                               format="json")
    assert res.status_code == 200
    assert (res.json()["status"], res.json()["claimed_minutes"]) == ("disputed", 80)
    assert SmsMessage.objects.get(kind="bill_disputed").phone == owner.phone
    res = as_user(owner).post(f"/api/bills/{karim_bill.id}/resolve/", {"action": "adjust", "note": ""}, format="json")
    body = res.json()
    assert (body["status"], body["billed_minutes"], body["amount_taka"]) == ("adjusted", 80, 133)
    assert (body["original_minutes"], body["original_amount_taka"]) == (90, 150)
    sms = SmsMessage.objects.get(kind="bill_resolved")
    assert sms.phone == farmer.phone and sms.body == f"PaniPala: বিল {karim_bill.code} এখন 80 মিনিট = 133৳ (সংশোধিত)।"
    row = as_user(farmer).get("/api/ledger/").json()["rows"][0]
    assert row["agreed_taka"] == 133 and row["disputed_taka"] == 0


def test_adjust_uses_locked_rate(owner, farmer, pump, karim_bill):
    pump.hourly_rate = 300
    pump.save()
    as_user(farmer).post(f"/api/bills/{karim_bill.id}/dispute/", {"claimed_minutes": 60, "reason": "x"}, format="json")
    body = as_user(owner).post(f"/api/bills/{karim_bill.id}/resolve/", {"action": "adjust"}, format="json").json()
    assert body["amount_taka"] == 100 and body["rate"] == 100


def test_keep_requires_note_then_farmer_accepts(owner, farmer, karim_bill):
    as_user(farmer).post(f"/api/bills/{karim_bill.id}/dispute/", {"claimed_minutes": 60, "reason": "x"}, format="json")
    res = as_user(owner).post(f"/api/bills/{karim_bill.id}/resolve/", {"action": "keep", "note": " "}, format="json")
    assert res.status_code == 400 and res.json()["error"]["fields"] == {"note": ["required"]}
    res = as_user(owner).post(f"/api/bills/{karim_bill.id}/resolve/", {"action": "keep", "note": "meter shows 90"},
                              format="json")
    assert res.json()["status"] == "kept" and res.json()["owner_note"] == "meter shows 90"
    row = as_user(farmer).get("/api/ledger/").json()["rows"][0]
    assert row["disputed_taka"] == 150 and row["agreed_taka"] == 0  # kept bills are excluded from agreed dues
    res = as_user(farmer).post(f"/api/bills/{karim_bill.id}/accept/")
    assert res.json()["status"] == "accepted"


@pytest.mark.parametrize("claimed,code", [(90, "must_be_less"), (120, "must_be_less"), (-1, "min_value")])
def test_dispute_validation(farmer, karim_bill, claimed, code):
    res = as_user(farmer).post(f"/api/bills/{karim_bill.id}/dispute/", {"claimed_minutes": claimed, "reason": "x"},
                               format="json")
    assert res.status_code == 400 and res.json()["error"]["fields"]["claimed_minutes"] == [code]


def test_dispute_requires_reason(farmer, karim_bill):
    res = as_user(farmer).post(f"/api/bills/{karim_bill.id}/dispute/", {"claimed_minutes": 10, "reason": ""}, format="json")
    assert res.json()["error"]["fields"] == {"reason": ["required"]}


def test_accept_only_from_pending_or_kept(owner, farmer, karim_bill):
    as_user(farmer).post(f"/api/bills/{karim_bill.id}/accept/")
    res = as_user(farmer).post(f"/api/bills/{karim_bill.id}/accept/")
    assert res.status_code == 409 and res.json()["error"]["code"] == "invalid_transition"
    res = as_user(farmer).post(f"/api/bills/{karim_bill.id}/dispute/", {"claimed_minutes": 10, "reason": "x"}, format="json")
    assert res.status_code == 409


def test_resolve_only_disputed(owner, karim_bill):
    res = as_user(owner).post(f"/api/bills/{karim_bill.id}/resolve/", {"action": "adjust"}, format="json")
    assert res.status_code == 409


def test_bill_action_scoping_and_roles(owner, farmer, karim_bill, make_farmer, make_owner):
    other_f = make_farmer("01412000003", "Salma")
    assert as_user(other_f).post(f"/api/bills/{karim_bill.id}/accept/").status_code == 404
    assert as_user(owner).post(f"/api/bills/{karim_bill.id}/accept/").status_code == 403
    assert as_user(farmer).post(f"/api/bills/{karim_bill.id}/resolve/", {"action": "keep"}, format="json").status_code == 403
    other_o = make_owner("01912000009", "Other")
    assert as_user(other_o).post(f"/api/bills/{karim_bill.id}/resolve/", {"action": "adjust"},
                                 format="json").status_code == 404


def test_audit_written(owner, farmer, karim_bill):
    as_user(farmer).post(f"/api/bills/{karim_bill.id}/dispute/", {"claimed_minutes": 10, "reason": "x"}, format="json")
    as_user(owner).post(f"/api/bills/{karim_bill.id}/resolve/", {"action": "adjust"}, format="json")
    actions = set(AuditLog.objects.values_list("action", flat=True))
    assert {"bill.dispute", "bill.adjust"} <= actions


# --- ledger math -------------------------------------------------------------------------------------------

def test_fifo_is_paid_and_partial(owner, farmer, pump, plot):
    b1 = run_turn(owner, farmer, pump, plot, date(2027, 2, 6), 1, 60)  # 100
    b2 = run_turn(owner, farmer, pump, plot, date(2027, 2, 7), 1, 120)  # 200
    b3 = run_turn(owner, farmer, pump, plot, date(2027, 2, 8), 1, 30)  # 50 (left pending)
    for b in (b1, b2):
        as_user(farmer).post(f"/api/bills/{b.id}/accept/")
    as_user(owner).post("/api/payments/", {"pump_id": pump.id, "farmer_id": farmer.id, "amount_taka": 150,
                                           "method": "cash"}, format="json")
    bills = {b["id"]: b for b in as_user(farmer).get("/api/bills/").json()["results"]}
    assert bills[b1.id]["is_paid"] is True and bills[b2.id]["is_paid"] is False and bills[b3.id]["is_paid"] is False
    row = as_user(owner).get("/api/ledger/", {"pump": pump.id, "farmer": farmer.id}).json()
    r = row["rows"][0]
    assert (r["agreed_taka"], r["pending_taka"], r["paid_taka"], r["balance_taka"]) == (300, 50, 150, 150)
    assert r["oldest_unpaid_date"] == "2027-02-07"
    types = [e["type"] for e in row["entries"]]
    assert types.count("bill") == 3 and types.count("payment") == 1
    dates = [e["date"] for e in row["entries"]]
    assert dates == sorted(dates, reverse=True)


def test_negative_balance_is_advance(owner, farmer, pump, karim_bill):
    as_user(farmer).post(f"/api/bills/{karim_bill.id}/accept/")
    as_user(owner).post("/api/payments/", {"pump_id": pump.id, "farmer_id": farmer.id, "amount_taka": 200,
                                           "method": "cash"}, format="json")
    row = as_user(farmer).get("/api/ledger/").json()["rows"][0]
    assert row["balance_taka"] == -50


def test_auto_accepted_counts_as_agreed(owner, farmer, karim_bill):
    from apps.billing.services import auto_accept_bill

    auto_accept_bill(karim_bill)
    assert as_user(farmer).get("/api/ledger/").json()["rows"][0]["agreed_taka"] == 150


def test_claims_not_counted_until_confirmed(owner, farmer, pump, karim_bill):
    as_user(farmer).post(f"/api/bills/{karim_bill.id}/accept/")
    res = as_user(farmer).post("/api/payments/", {"pump_id": pump.id, "amount_taka": 150, "method": "cash",
                                                  "note": "paid at the field"}, format="json")
    assert res.status_code == 201 and res.json()["status"] == "farmer_claimed"
    assert Notification.objects.filter(user=owner, kind="payment_claimed").exists()
    row = as_user(farmer).get("/api/ledger/").json()["rows"][0]
    assert (row["paid_taka"], row["claimed_taka"], row["balance_taka"]) == (0, 150, 150)
    res = as_user(owner).post(f"/api/payments/{res.json()['id']}/confirm/")
    assert res.json()["status"] == "confirmed"
    row = as_user(farmer).get("/api/ledger/").json()["rows"][0]
    assert (row["paid_taka"], row["claimed_taka"], row["balance_taka"]) == (150, 0, 0)


def test_reject_claim(owner, farmer, pump, karim_bill):
    pid = as_user(farmer).post("/api/payments/", {"pump_id": pump.id, "amount_taka": 50, "method": "bkash"},
                               format="json").json()["id"]
    assert as_user(owner).post(f"/api/payments/{pid}/reject/").json()["status"] == "rejected"
    assert as_user(owner).post(f"/api/payments/{pid}/confirm/").status_code == 409
    row = as_user(farmer).get("/api/ledger/").json()["rows"][0]
    assert row["claimed_taka"] == 0 and row["paid_taka"] == 0


def test_payment_validation(owner, farmer, pump, karim_bill, make_farmer):
    c = as_user(owner)
    stranger = make_farmer("01412000003", "Salma")  # never booked this pump
    res = c.post("/api/payments/", {"pump_id": pump.id, "farmer_id": stranger.id, "amount_taka": 10, "method": "cash"},
                 format="json")
    assert res.json()["error"]["fields"] == {"farmer_id": ["does_not_exist"]}
    res = c.post("/api/payments/", {"pump_id": pump.id, "amount_taka": 10, "method": "cash"}, format="json")
    assert res.json()["error"]["fields"] == {"farmer_id": ["required"]}
    res = c.post("/api/payments/", {"pump_id": pump.id, "farmer_id": farmer.id, "amount_taka": 0, "method": "nagad"},
                 format="json")
    assert res.json()["error"]["fields"] == {"amount_taka": ["min_value"], "method": ["invalid_choice"]}
    res = as_user(stranger).post("/api/payments/", {"pump_id": pump.id, "amount_taka": 10, "method": "cash"},
                                 format="json")
    assert res.json()["error"]["fields"] == {"pump_id": ["does_not_exist"]}


def test_payment_client_uuid_idempotent(owner, farmer, pump, karim_bill):
    u = str(uuid.uuid4())
    body = {"pump_id": pump.id, "farmer_id": farmer.id, "amount_taka": 50, "method": "cash", "client_uuid": u}
    assert as_user(owner).post("/api/payments/", body, format="json").status_code == 201
    again = as_user(owner).post("/api/payments/", body, format="json")
    assert again.status_code == 200 and Payment.objects.count() == 1


def test_payment_scoping(owner, farmer, pump, karim_bill, make_owner, make_farmer):
    as_user(owner).post("/api/payments/", {"pump_id": pump.id, "farmer_id": farmer.id, "amount_taka": 50,
                                           "method": "cash"}, format="json")
    assert as_user(make_owner("01912000009", "Other")).get("/api/payments/").json()["results"] == []
    assert as_user(make_farmer("01412000003", "Salma")).get("/api/payments/").json()["results"] == []
    assert len(as_user(farmer).get("/api/payments/").json()["results"]) == 1
    pid = Payment.objects.get().id
    assert as_user(make_owner("01912000008", "O3")).post(f"/api/payments/{pid}/confirm/").status_code == 404


def test_pump_farmers(owner, farmer, pump, karim_bill, make_owner):
    res = as_user(owner).get(f"/api/pumps/{pump.id}/farmers/").json()["results"]
    assert res == [{"id": farmer.id, "name": "Karim", "phone": farmer.phone}]
    assert as_user(make_owner("01912000009", "Other")).get(f"/api/pumps/{pump.id}/farmers/").status_code == 404
    assert as_user(farmer).get(f"/api/pumps/{pump.id}/farmers/").status_code == 403


# --- dues ---------------------------------------------------------------------------------------------------

def test_dues_board_sorted_and_remind_once_per_24h(owner, farmer, pump, plot, make_farmer, make_plot):
    salma = make_farmer("01412000003", "Salma")
    s_plot = make_plot(salma, pump)
    k_old = run_turn(owner, farmer, pump, plot, date(2027, 2, 6), 1, 60)
    s_new = run_turn(owner, salma, pump, s_plot, date(2027, 2, 7), 2, 60)
    as_user(farmer).post(f"/api/bills/{k_old.id}/accept/")
    as_user(salma).post(f"/api/bills/{s_new.id}/accept/")
    rows = as_user(owner).get("/api/dues/").json()["results"]
    assert [r["farmer"]["name"] for r in rows] == ["Karim", "Salma"]  # oldest unpaid first
    assert rows[0]["oldest_unpaid_date"] == "2027-02-06"

    with time_machine.travel(dhaka(2027, 2, 10, 9, 0), tick=False) as t:
        res = as_user(owner).post("/api/dues/remind/", {"pump_id": pump.id, "farmer_id": salma.id}, format="json")
        assert res.json() == {"ok": True}
        assert SmsMessage.objects.get(kind="dues_reminder").body == f"PaniPala: {pump.name} পাম্পে আপনার বাকি 100৳। দয়া করে পরিশোধ করুন।"
        t.shift(timedelta(hours=23))
        again = as_user(owner).post("/api/dues/remind/", {"pump_id": pump.id, "farmer_id": salma.id}, format="json")
        assert again.status_code == 429 and again.json()["error"]["fields"]["retry_after"] == 3601
        t.shift(timedelta(hours=1, seconds=1))
        assert as_user(owner).post("/api/dues/remind/", {"pump_id": pump.id, "farmer_id": salma.id},
                                   format="json").status_code == 200


def test_dues_excludes_settled_and_remind_nothing_due(owner, farmer, pump, karim_bill):
    as_user(farmer).post(f"/api/bills/{karim_bill.id}/accept/")
    as_user(owner).post("/api/payments/", {"pump_id": pump.id, "farmer_id": farmer.id, "amount_taka": 150,
                                           "method": "cash"}, format="json")
    assert as_user(owner).get("/api/dues/").json()["results"] == []
    res = as_user(owner).post("/api/dues/remind/", {"pump_id": pump.id, "farmer_id": farmer.id}, format="json")
    assert res.status_code == 400 and res.json()["error"]["code"] == "nothing_due"


def test_dues_shows_pending_and_disputed(owner, farmer, karim_bill):
    rows = as_user(owner).get("/api/dues/").json()["results"]
    assert rows[0]["pending_taka"] == 150 and rows[0]["balance_taka"] == 0


def test_dues_owner_only(farmer):
    assert as_user(farmer).get("/api/dues/").status_code == 403
