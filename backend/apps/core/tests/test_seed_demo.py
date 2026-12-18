from io import StringIO

import pytest
import time_machine
from django.core.management import CommandError, call_command
from django.test.utils import override_settings

from conftest import dhaka


def seed(*args):
    out = StringIO()
    call_command("seed_demo", *args, stdout=out)
    return out.getvalue()


def check_ledger_consistent():
    """Every dues row equals agreed bills minus confirmed payments, recomputed straight from the tables."""
    from apps.accounts.models import User
    from apps.billing.ledger import dues_rows
    from apps.billing.models import Bill, Payment

    owner = User.objects.get(phone="8801912000001")
    rows = dues_rows(owner)
    assert rows
    for row in rows:
        bills = Bill.objects.filter(pump_id=row["pump"]["id"], farmer_id=row["farmer"]["id"])
        payments = Payment.objects.filter(pump_id=row["pump"]["id"], farmer_id=row["farmer"]["id"])
        agreed = sum(b.amount_taka for b in bills if b.status in Bill.AGREED_STATUSES)
        paid = sum(p.amount_taka for p in payments if p.status == "confirmed")
        assert row["agreed_taka"] == agreed
        assert row["paid_taka"] == paid
        assert row["balance_taka"] == agreed - paid
        assert row["pending_taka"] == sum(b.amount_taka for b in bills if b.status == "pending")


@pytest.mark.django_db
def test_seed_twice_with_reset_and_ledger_consistent():
    from apps.accounts.models import User
    from apps.applink.models import SmsMessage
    from apps.billing.models import Bill, Payment
    from apps.bookings.models import Booking

    with time_machine.travel(dhaka(2026, 12, 12, 11, 0), tick=False):
        seed()
        check_ledger_consistent()
        first = Bill.objects.filter(kind="turn").count()
        seed("--reset")
        check_ledger_consistent()
        seed("--reset")
        check_ledger_consistent()

    assert User.objects.filter(phone__startswith="88019120000").count() == 3
    assert User.objects.filter(role="farmer").count() == 5
    hourly = Bill.objects.filter(kind="turn")  # the hourly demo; the per-bigha block is checked below
    assert hourly.count() == first == 13  # 12 past + Karim today (+ none extra after resets)

    # bills in every status
    statuses = set(Bill.objects.values_list("status", flat=True))
    assert statuses == {"pending", "accepted", "auto_accepted", "disputed", "adjusted", "kept"}
    assert Booking.objects.filter(status="no_show").count() == 1
    assert Booking.objects.filter(status="removed").count() == 1
    assert Booking.objects.filter(status="completed", billing_mode="hourly").count() == 13
    assert set(Payment.objects.values_list("method", flat=True)) == {"cash", "bkash"}
    assert Payment.objects.filter(status="farmer_claimed").count() == 1

    # today: Karim's power-cut turn (90 min, ৳150 pending), his confirmed slot 3, Salma's request at slot 4
    karim_bill = Bill.objects.get(booking__date="2026-12-12", booking__slot_no=1)
    assert (karim_bill.billed_minutes, karim_bill.paused_seconds, karim_bill.amount_taka, karim_bill.status) == (
        90, 2100, 150, "pending")
    upcoming = Booking.objects.get(date="2026-12-12", status="confirmed")
    assert (upcoming.farmer.name, upcoming.slot_no, upcoming.plot.name, upcoming.locked_rate) == (
        "Karim", 3, "দক্ষিণ জমি", 100)
    request = Booking.objects.get(status="requested")
    assert (str(request.date), request.slot_no, request.farmer.name) == ("2026-12-12", 4, "Salma Begum")

    # matching SMS history, only through the mock adapter
    out = SmsMessage.objects.filter(direction="out")
    assert out.filter(kind="bill_issued").exclude(body__contains="বিঘা").exclude(body__contains="bigha").count() == 13
    assert SmsMessage.objects.filter(direction="in", body__startswith="PANI OK").count() == 2
    assert not SmsMessage.objects.exclude(mode="mock").exists()

    # per-bigha block (docs/BIGHA_MODE.md Step 5): Rahim's second pump, Salma's 2-bigha season plan
    from apps.billing.models import SeasonAgreement

    a = SeasonAgreement.objects.select_related("pump", "farmer", "plot").get()
    assert (a.pump.billing_mode, a.farmer.name, a.area_decimal, a.bigha_rate, a.installments, a.total_taka) == (
        "per_bigha", "Salma Begum", 66, 1500, 2, 3000)
    [installment] = Bill.objects.filter(kind="season")
    assert (installment.installment_no, installment.amount_taka, installment.status) == (1, 1500, "accepted")
    turns = list(Booking.objects.filter(agreement=a, status="completed").order_by("date"))
    assert [(t.run_seconds // 60, t.paused_seconds // 60) for t in turns] == [(91, 25), (105, 20)]
    assert not Bill.objects.filter(booking__in=turns).exists()
    assert Payment.objects.get(pump=a.pump).amount_taka == 1000
    assert out.filter(kind="turn_recorded", phone="8801412000003").count() == 2


def login(client, phone):
    from rest_framework.test import APIClient

    client = APIClient()
    req = client.post("/api/auth/otp/request/", {"phone": phone}, format="json")
    assert req.status_code == 200, req.content
    res = client.post("/api/auth/otp/verify/", {"request_id": req.json()["request_id"], "code": "123456"},
                      format="json")
    assert res.status_code == 200 and res.json()["is_new"] is False, res.content
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.json()['access']}")
    return client


@pytest.mark.django_db
def test_demo_script_runs_end_to_end(settings):
    """docs/demo-script.md, scene by scene, on freshly seeded data and without editing it."""
    from datetime import timedelta

    from apps.applink.models import SmsMessage
    from apps.billing.models import Bill
    from apps.bookings.models import Booking

    settings.DEV_TOOLS_ENABLED = True
    with time_machine.travel(dhaka(2026, 12, 12, 9, 30), tick=False) as clock:
        seed()
        owner = login(None, "01912000001")
        karim = login(None, "01912000002")  # scene 1: OTP login with 123456

        # scene 2: Karim accepts today's power-cut bill (90 min = ৳150)
        bill = Bill.objects.get(booking__date="2026-12-12", booking__slot_no=1)
        res = karim.post(f"/api/bills/{bill.pk}/accept/")
        assert res.status_code == 200 and res.json()["status"] == "accepted", res.content

        # scene 3: Rahim confirms Salma's request
        request = Booking.objects.get(status="requested")
        assert owner.post(f"/api/bookings/{request.pk}/confirm/").status_code == 200
        assert SmsMessage.objects.filter(phone="8801412000003", kind="booking_confirmed").exists()

        # scene 4: the live turn - start, power cut, resume, stop
        turn = Booking.objects.get(status="confirmed", farmer__phone="8801912000002")
        for step, body in [("start", {}), ("pause", {"reason": "power_cut"}), ("resume", {}), ("stop", {})]:
            res = owner.post(f"/api/bookings/{turn.pk}/events/", {"type": step, **body}, format="json")
            assert res.status_code == 200, (step, res.content)
            clock.shift(timedelta(seconds=150))
        live_bill = Bill.objects.get(booking=turn)
        assert (live_bill.billed_minutes, live_bill.amount_taka) == (5, 8)  # 2 x 150 s running, 150 s paused
        assert SmsMessage.objects.filter(phone="8801912000002", kind="bill_issued", body__contains=live_bill.code)

        # scene 5: SMS - PANI OK <code>, PANI DUE
        res = owner.post("/api/dev/sms/inbound/", {"phone": "01912000002", "message": f"PANI OK {live_bill.code}"},
                         format="json")
        assert res.status_code == 200, res.content
        live_bill.refresh_from_db()
        assert live_bill.status == "accepted"
        assert owner.post("/api/dev/sms/inbound/", {"phone": "01912000002", "message": "PANI DUE"},
                          format="json").status_code == 200

        # scene 6: the dues board total, paid by bKash -> Karim's ledger is ৳0
        row = next(r for r in owner.get("/api/dues/").json()["results"] if r["farmer"]["name"] == "Karim")
        assert row["balance_taka"] == 167 + 150 + 8
        res = owner.post("/api/payments/", {"pump_id": row["pump"]["id"], "farmer_id": row["farmer"]["id"],
                                            "amount_taka": row["balance_taka"], "method": "bkash",
                                            "bkash_trx_id": "DEMO1234"}, format="json")
        assert res.status_code == 201, res.content
        rows = karim.get("/api/ledger/").json()["rows"]
        assert [r["balance_taka"] for r in rows] == [0]
        check_ledger_consistent()


@pytest.mark.django_db
def test_admin_can_log_in(api_client, settings):
    settings.DEMO_ADMIN_PASSWORD = "demo-pass-123"
    with time_machine.travel(dhaka(2026, 12, 12, 11, 0), tick=False):
        seed()
    res = api_client.post("/api/auth/admin-login/", {"phone": "01900000000", "password": "demo-pass-123"},
                          format="json")
    assert res.status_code == 200, res.content


@pytest.mark.django_db
def test_early_morning_puts_power_cut_turn_on_yesterday():
    from apps.billing.models import Bill
    from apps.bookings.models import Booking

    with time_machine.travel(dhaka(2026, 12, 12, 7, 0), tick=False):
        text = seed()
        check_ledger_consistent()
    assert "before 08:12" in text
    bill = Bill.objects.get(booking__date="2026-12-11", booking__slot_no=1)
    assert (bill.amount_taka, bill.status) == (150, "pending")
    assert Booking.objects.get(status="confirmed", date="2026-12-12").slot_no == 2


@pytest.mark.django_db
def test_evening_moves_upcoming_turn_to_tomorrow():
    from apps.bookings.models import Booking

    with time_machine.travel(dhaka(2026, 12, 12, 17, 45), tick=False):
        text = seed()
        check_ledger_consistent()
    assert "tomorrow" in text
    assert str(Booking.objects.get(status="confirmed").date) == "2026-12-13"
    assert str(Booking.objects.get(status="requested").date) == "2026-12-13"


@pytest.mark.django_db
def test_existing_demo_needs_reset():
    with time_machine.travel(dhaka(2026, 12, 12, 11, 0), tick=False):
        seed()
        with pytest.raises(CommandError, match="--reset"):
            seed()


@pytest.mark.django_db
def test_refuses_live_production_without_force():
    with override_settings(DEBUG=False, APPLINK_MODE="live"), pytest.raises(CommandError, match="--force"):
        seed()


@pytest.mark.django_db
def test_reset_keeps_other_users():
    from apps.accounts.models import User

    User.objects.create_superuser("01896229708", password="x-pass-123")
    with time_machine.travel(dhaka(2026, 12, 12, 11, 0), tick=False):
        seed()
        seed("--reset")
    assert User.objects.filter(phone="8801896229708").exists()
