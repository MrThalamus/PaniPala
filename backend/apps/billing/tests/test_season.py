"""Per-bigha season mode, services/API/SMS/jobs (docs/BIGHA_MODE.md section 7, tests 3-13).
Clock fixture starts 2027-02-05 10:00 Dhaka; the pump's season is 2026-12-01..2027-05-31 (182 days), so with
2 installments the second one is due 2027-03-02."""

import math
from datetime import date
from unittest import mock

import pytest
from django.db import IntegrityError
from rest_framework.test import APIClient

from apps.applink.models import SmsMessage
from apps.billing import season
from apps.billing.models import Bill, Payment, SeasonAgreement
from apps.bookings.models import Booking
from apps.bookings.state import transition
from apps.core.jobs import run_all
from apps.core.models import AuditLog
from apps.notifications.models import Notification
from apps.notifications.templates import SMS_REPLIES, SMS_TEMPLATES, render
from apps.smsbot.handlers import handle_inbound
from conftest import dhaka

pytestmark = pytest.mark.django_db

D = date(2027, 2, 6)
D2 = date(2027, 2, 7)


def as_user(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture(autouse=True)
def mock_sms(settings):
    settings.APPLINK_MODE = "mock"
    settings.SMS_ENABLED = True
    settings.SMS_FORCE_ENGLISH = True
    settings.SUBSCRIPTION_REQUIRED = True


@pytest.fixture
def bigha_pump(pump):
    pump.billing_mode, pump.bigha_rate, pump.installments = "per_bigha", 1500, 2
    pump.save()
    return pump


@pytest.fixture
def field(make_plot, farmer, bigha_pump):
    return make_plot(farmer, bigha_pump, name="Big field", area_decimal=99)


def book_confirm(owner, farmer, pump, plot, d=D, slot_no=1):
    from apps.bookings.services import confirm_booking

    b = transition(None, "create", farmer, pump=pump, plot=plot, date=d, slot_no=slot_no)
    return confirm_booking(b, owner)


def run_turn(clock, owner, b, pause=True):
    """06:02 start, 06:47-07:22 power cut, 08:07 stop: 90 min run, 35 min paused (Karim's turn)."""
    from apps.bookings.services import turn_event

    clock.move_to(dhaka(b.date.year, b.date.month, b.date.day, 6, 2))
    turn_event(b, owner, "start")
    if pause:
        clock.move_to(dhaka(b.date.year, b.date.month, b.date.day, 6, 47))
        turn_event(b, owner, "pause", reason="power_cut")
        clock.move_to(dhaka(b.date.year, b.date.month, b.date.day, 7, 22))
        turn_event(b, owner, "resume")
    clock.move_to(dhaka(b.date.year, b.date.month, b.date.day, 8, 7))
    b, _ = turn_event(b, owner, "stop")
    return b


def season_bills(agreement):
    return list(agreement.bills.filter(kind="season").order_by("installment_no"))


# --- 3. confirm creates one agreement and installment 1 ----------------------------------------------

def test_confirm_creates_agreement_and_first_installment(clock, owner, farmer, bigha_pump, field):
    b = book_confirm(owner, farmer, bigha_pump, field)
    assert (b.billing_mode, b.locked_rate) == ("per_bigha", None)
    a = SeasonAgreement.objects.get()
    assert b.agreement_id == a.pk and a.created_by_booking_id == b.pk
    assert (a.area_decimal, a.original_area_decimal, a.bigha_rate, a.installments) == (99, 99, 1500, 2)
    assert (a.total_taka, a.original_total_taka, a.status) == (4500, 4500, "active")
    assert (a.season_start, a.season_end) == (date(2026, 12, 1), date(2027, 5, 31))
    [bill] = season_bills(a)
    assert (bill.kind, bill.booking_id, bill.installment_no, bill.installment_count) == ("season", None, 1, 2)
    assert (bill.amount_taka, bill.area_decimal, bill.rate, bill.status) == (2250, 99, 1500, "pending")
    assert bill.due_date == date(2026, 12, 1) and bill.billed_minutes == 0
    actions = set(AuditLog.objects.values_list("action", flat=True))
    assert {"agreement.create", "bill.issue", "booking.confirm"} <= actions
    # the farmer hears the season charge by SMS even when active in the app, plus the bill
    kinds = list(Notification.objects.filter(user=farmer).order_by("id").values_list("kind", flat=True))
    assert kinds == ["booking_confirmed", "bill_issued"]
    sms = [m.body for m in SmsMessage.objects.filter(phone=farmer.phone).order_by("id")]
    assert sms[0] == ("PaniPala: 6 Feb 06:00-08:00 turn confirmed. Season plan 99 dec x Tk1500/bigha = Tk4500. "
                      f"Booking {b.code}")
    assert sms[1] == (f"PaniPala bill {bill.code}: 99 dec x Tk1500/bigha = Tk4500, part 1/2: Tk2250. "
                      f"Reply PANI OK {bill.code} or PANI NO {bill.code} <decimals>")


def test_second_booking_same_plot_links_and_charges_nothing(clock, owner, farmer, bigha_pump, field):
    first = book_confirm(owner, farmer, bigha_pump, field)
    second = book_confirm(owner, farmer, bigha_pump, field, slot_no=2)
    assert SeasonAgreement.objects.count() == 1 and Bill.objects.count() == 1
    assert second.agreement_id == first.agreement_id
    assert Notification.objects.filter(user=farmer, kind="bill_issued").count() == 1


def test_lost_race_reuses_the_other_agreement(clock, owner, farmer, bigha_pump, field):
    first = book_confirm(owner, farmer, bigha_pump, field)
    b = transition(None, "create", farmer, pump=bigha_pump, plot=field, date=D, slot_no=2)
    empty = mock.Mock()
    empty.first.return_value = None  # the other confirm's agreement is not visible yet
    real_filter = SeasonAgreement.objects.filter
    with mock.patch.object(SeasonAgreement.objects, "filter",
                           side_effect=lambda *a, **kw: empty if "season_start" in kw else real_filter(*a, **kw)):
        b = transition(b, "confirm", owner)
    assert SeasonAgreement.objects.count() == 1 and b.agreement_id == first.agreement_id
    assert Bill.objects.count() == 1


def test_plot_without_area_is_refused(clock, owner, farmer, bigha_pump, make_plot):
    plot = make_plot(farmer, bigha_pump, area_decimal=0)
    b = transition(None, "create", farmer, pump=bigha_pump, plot=plot, date=D, slot_no=1)
    res = as_user(owner).post(f"/api/bookings/{b.id}/confirm/")
    assert res.status_code == 409 and res.json()["error"]["code"] == "plot_area_missing"
    assert Booking.objects.get(pk=b.pk).status == "requested" and not SeasonAgreement.objects.exists()


# --- 4. locked area and rate -----------------------------------------------------------------------------

def test_later_plot_and_rate_edits_do_not_change_the_agreement(clock, owner, farmer, bigha_pump, field):
    book_confirm(owner, farmer, bigha_pump, field)
    assert as_user(farmer).patch(f"/api/plots/{field.id}/", {"area_decimal": 120}, format="json").status_code == 200
    assert as_user(owner).patch(f"/api/pumps/{bigha_pump.id}/", {"bigha_rate": 2000, "installments": 3},
                                format="json").status_code == 200
    a = SeasonAgreement.objects.get()
    assert (a.area_decimal, a.bigha_rate, a.installments, a.total_taka) == (99, 1500, 2, 4500)


# --- 5. stop: run record, no bill in per_bigha mode -------------------------------------------------------

def test_stop_in_per_bigha_mode_records_run_and_issues_no_bill(clock, owner, farmer, bigha_pump, field):
    b = run_turn(clock, owner, book_confirm(owner, farmer, bigha_pump, field))
    b.refresh_from_db()
    assert (b.status, b.run_seconds, b.paused_seconds) == ("completed", 5400, 2100)
    assert not Bill.objects.filter(booking=b).exists() and Bill.objects.count() == 1  # only installment 1
    note = Notification.objects.filter(user=farmer, kind="turn_recorded").get()
    assert (note.params["minutes"], note.params["paused"]) == (90, 35)
    assert SmsMessage.objects.filter(phone=farmer.phone, kind="turn_recorded").get().body == (
        f"PaniPala: turn {b.code} done. Water ran 90 min, paused 35 min. Season plan, no separate bill.")
    live = as_user(farmer).get(f"/api/bookings/{b.id}/live/").json()
    assert live["billing_mode"] == "per_bigha" and live["estimated_amount_taka"] is None


def test_stop_in_hourly_mode_is_unchanged_and_keeps_a_run_record(clock, owner, farmer, pump, plot):
    b = run_turn(clock, owner, book_confirm(owner, farmer, pump, plot))
    b.refresh_from_db()
    bill = b.bill
    assert (bill.kind, bill.billed_minutes, bill.amount_taka) == ("turn", 90, 150)
    assert (b.billing_mode, b.run_seconds, b.paused_seconds) == ("hourly", 5400, 2100)
    assert not Notification.objects.filter(kind="turn_recorded").exists()


def test_live_view_shows_no_estimate_while_running(clock, owner, farmer, bigha_pump, field):
    from apps.bookings.services import turn_event

    b = book_confirm(owner, farmer, bigha_pump, field)
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    turn_event(b, owner, "start")
    clock.move_to(dhaka(2027, 2, 6, 6, 30))
    live = as_user(owner).get(f"/api/bookings/{b.id}/live/").json()
    assert (live["status"], live["run_seconds"], live["estimated_amount_taka"]) == ("running", 1800, None)


# --- 6. auto-stop after a 60 min pause --------------------------------------------------------------------

def test_auto_stop_in_per_bigha_mode_gives_priority_and_no_bill(clock, owner, farmer, bigha_pump, field):
    from apps.bookings.services import create_booking, turn_event

    b = book_confirm(owner, farmer, bigha_pump, field)
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    turn_event(b, owner, "start")
    clock.move_to(dhaka(2027, 2, 6, 6, 30))
    turn_event(b, owner, "pause", reason="power_cut")
    clock.move_to(dhaka(2027, 2, 6, 7, 31))
    assert run_all()["enforce_pause_limit"] == 1
    b.refresh_from_db()
    assert (b.status, b.auto_stopped, b.run_seconds) == ("completed", True, 1800)
    assert Bill.objects.count() == 1  # installment 1 only
    nxt = create_booking(farmer, bigha_pump, field, D2, 2)
    assert nxt.is_priority is True


# --- 7. installment job ----------------------------------------------------------------------------------

def test_second_installment_is_issued_on_its_due_date_once(clock, owner, farmer, bigha_pump, field):
    a = book_confirm(owner, farmer, bigha_pump, field).agreement
    assert run_all()["issue_season_installments"] == 0
    clock.move_to(dhaka(2027, 3, 1, 23, 59))
    assert run_all()["issue_season_installments"] == 0
    clock.move_to(dhaka(2027, 3, 2, 0, 5))
    assert run_all()["issue_season_installments"] == 1
    assert run_all()["issue_season_installments"] == 0  # idempotent
    first, second = season_bills(a)
    assert (second.installment_no, second.amount_taka, second.due_date) == (2, 2250, date(2027, 3, 2))
    assert first.amount_taka + second.amount_taka == 4500
    assert Notification.objects.filter(user=farmer, kind="bill_issued").count() == 2


def test_no_installment_before_an_agreement_exists(clock, owner, farmer, bigha_pump, field):
    clock.move_to(dhaka(2027, 3, 5, 9, 0))
    assert run_all()["issue_season_installments"] == 0 and not Bill.objects.exists()


def test_agreements_close_the_day_after_the_season(clock, owner, farmer, bigha_pump, field):
    a = book_confirm(owner, farmer, bigha_pump, field).agreement
    clock.move_to(dhaka(2027, 5, 31, 23, 0))
    assert run_all()["close_finished_agreements"] == 0
    clock.move_to(dhaka(2027, 6, 1, 0, 30))
    assert run_all()["close_finished_agreements"] == 1
    a.refresh_from_db()
    assert a.status == "closed" and run_all()["close_finished_agreements"] == 0
    assert Bill.objects.filter(agreement=a, status="auto_accepted").exists()  # open bills kept their flow


# --- 8. reminders and auto-accept reuse the existing jobs ----------------------------------------------

def test_season_bill_reminder_and_auto_accept(clock, owner, farmer, bigha_pump, field):
    bill = season_bills(book_confirm(owner, farmer, bigha_pump, field).agreement)[0]
    clock.move_to(dhaka(2027, 2, 6, 10, 1))
    assert run_all()["bill_reminders"] == 1
    assert SmsMessage.objects.filter(kind="bill_reminder").get().body == (
        f"PaniPala: Bill {bill.code} (Tk2250) is not answered yet. It will be auto-accepted after 72 hours.")
    clock.move_to(dhaka(2027, 2, 8, 10, 1))
    assert run_all()["auto_accept_bills"] == 1
    bill.refresh_from_db()
    assert bill.status == "auto_accepted"


# --- 9. area disputes (R17) -----------------------------------------------------------------------------

def dispute(farmer, bill, area, reason="My field is 90 decimal"):
    return as_user(farmer).post(f"/api/bills/{bill.id}/dispute/",
                                {"claimed_area_decimal": area, "reason": reason}, format="json")


def resolve(owner, bill, action, note=""):
    return as_user(owner).post(f"/api/bills/{bill.id}/resolve/", {"action": action, "note": note}, format="json")


@pytest.mark.parametrize("area", [0, 99, 150])
def test_invalid_area_claims_are_rejected(clock, owner, farmer, bigha_pump, field, area):
    bill = season_bills(book_confirm(owner, farmer, bigha_pump, field).agreement)[0]
    res = dispute(farmer, bill, area)
    assert res.status_code == 400 and res.json()["error"]["code"] == "invalid_claim"
    bill.refresh_from_db()
    assert bill.status == "pending"


def test_adjust_first_installment(clock, owner, farmer, bigha_pump, field):
    a = book_confirm(owner, farmer, bigha_pump, field).agreement
    bill = season_bills(a)[0]
    res = dispute(farmer, bill, 90)
    assert res.status_code == 200 and res.json()["claimed_area_decimal"] == 90
    assert SmsMessage.objects.filter(phone=owner.phone, kind="bill_disputed").get().body == (
        f"PaniPala: Karim disputed bill {bill.code}: claims 90 dec of land. Please check the app.")
    res = resolve(owner, bill, "adjust")
    assert res.status_code == 200, res.json()
    body = res.json()
    assert (body["status"], body["area_decimal"], body["amount_taka"], body["season_total_taka"]) == (
        "adjusted", 90, 2045, 4091)
    a.refresh_from_db()
    assert (a.area_decimal, a.original_area_decimal, a.total_taka, a.original_total_taka) == (90, 99, 4091, 4500)
    assert SmsMessage.objects.filter(phone=farmer.phone, kind="bill_resolved").get().body == (
        f"PaniPala: bill {bill.code} is now 90 dec = Tk2045 (adjusted).")
    clock.move_to(dhaka(2027, 3, 2, 9, 0))
    run_all()
    assert [b.amount_taka for b in season_bills(a)] == [2045, 2046]  # sums to the new total


def test_adjust_last_installment(clock, owner, farmer, bigha_pump, field):
    a = book_confirm(owner, farmer, bigha_pump, field).agreement
    first = season_bills(a)[0]
    assert as_user(farmer).post(f"/api/bills/{first.id}/accept/").status_code == 200
    clock.move_to(dhaka(2027, 3, 2, 9, 0))
    run_all()
    second = season_bills(a)[1]
    assert dispute(farmer, second, 90).status_code == 200
    assert resolve(owner, second, "adjust").json()["amount_taka"] == 1841
    first.refresh_from_db()
    assert first.amount_taka == 2250 and first.status == "accepted"  # agreed installments never change


def test_adjust_recomputes_a_later_pending_installment(clock, owner, farmer, bigha_pump, field):
    a = book_confirm(owner, farmer, bigha_pump, field).agreement
    season.issue_installment(a, 2)  # e.g. issued while installment 1 is still unanswered
    first, second = season_bills(a)
    assert dispute(farmer, first, 90).status_code == 200
    assert resolve(owner, first, "adjust").status_code == 200
    second.refresh_from_db()
    assert (second.area_decimal, second.amount_taka, second.status) == (90, 2046, "pending")


def test_keep_needs_a_note_and_farmer_can_accept_a_kept_bill(clock, owner, farmer, bigha_pump, field):
    bill = season_bills(book_confirm(owner, farmer, bigha_pump, field).agreement)[0]
    dispute(farmer, bill, 90)
    res = resolve(owner, bill, "keep")
    assert res.status_code == 400 and "note" in res.json()["error"]["fields"]
    res = resolve(owner, bill, "keep", "Measured with the union office: 99 decimal")
    assert res.json()["status"] == "kept" and res.json()["amount_taka"] == 2250
    assert as_user(farmer).post(f"/api/bills/{bill.id}/accept/").json()["status"] == "accepted"
    assert SeasonAgreement.objects.get().area_decimal == 99


def test_offline_sync_dispute_of_a_season_bill(clock, owner, farmer, bigha_pump, field):
    import uuid

    bill = season_bills(book_confirm(owner, farmer, bigha_pump, field).agreement)[0]
    action = {"kind": "bill_dispute", "client_uuid": str(uuid.uuid4()),
              "payload": {"bill_id": bill.id, "claimed_area_decimal": 90, "reason": "smaller"}}
    for _ in range(2):  # a repeat is a no-op
        res = as_user(farmer).post("/api/sync/", {"actions": [action]}, format="json").json()["results"][0]
        assert res["ok"] is True and res["data"]["claimed_area_decimal"] == 90
    assert AuditLog.objects.filter(action="bill.dispute").count() == 1


# --- 10. ledger and dues --------------------------------------------------------------------------------

def test_ledger_and_dues_mix_turn_and_season_bills_fifo(clock, owner, farmer, pump, plot):
    hourly = run_turn(clock, owner, book_confirm(owner, farmer, pump, plot))
    turn_bill = hourly.bill
    as_user(farmer).post(f"/api/bills/{turn_bill.id}/accept/")
    assert as_user(owner).patch(f"/api/pumps/{pump.id}/", {"billing_mode": "per_bigha", "bigha_rate": 1500,
                                                             "installments": 2}, format="json").status_code == 200
    season_bill = season_bills(book_confirm(owner, farmer, pump, plot, d=D2).agreement)[0]  # plot is 66 dec
    assert season_bill.amount_taka == 1500  # 66 dec = 2 bigha x 1500 = 3000, part 1/2
    as_user(farmer).post(f"/api/bills/{season_bill.id}/accept/")
    Payment.objects.create(pump=pump, farmer=farmer, amount_taka=150, method="cash", status="confirmed",
                           recorded_by=owner)
    body = as_user(owner).get(f"/api/ledger/?pump={pump.id}&farmer={farmer.id}").json()
    assert (body["rows"][0]["agreed_taka"], body["rows"][0]["paid_taka"], body["rows"][0]["balance_taka"]) == (
        1650, 150, 1500)
    by_id = {e["id"]: e for e in body["entries"] if e["type"] == "bill"}
    assert by_id[turn_bill.id]["is_paid"] is True and by_id[turn_bill.id]["kind"] == "turn"
    assert by_id[season_bill.id]["is_paid"] is False
    assert (by_id[season_bill.id]["kind"], by_id[season_bill.id]["installment_no"],
            by_id[season_bill.id]["installment_count"]) == ("season", 1, 2)
    dues = as_user(owner).get("/api/dues/").json()["results"]
    assert dues[0]["balance_taka"] == 1500
    assert as_user(farmer).get("/api/agreements/").json()["results"][0]["paid_taka"] == 0
    Payment.objects.create(pump=pump, farmer=farmer, amount_taka=1500, method="bkash", status="confirmed",
                           recorded_by=owner)
    assert as_user(farmer).get("/api/agreements/").json()["results"][0]["paid_taka"] == 1500
    assert as_user(farmer).get(f"/api/bills/{season_bill.id}/").json()["is_paid"] is True


# --- 11. mode switch lock (R13) ---------------------------------------------------------------------------

def switch(owner, pump, mode="per_bigha", **extra):
    return as_user(owner).patch(f"/api/pumps/{pump.id}/", {"billing_mode": mode, "bigha_rate": 1500, **extra},
                                format="json")


def test_mode_switch_blocked_by_a_confirmed_booking(clock, owner, farmer, pump, plot):
    b = book_confirm(owner, farmer, pump, plot)
    res = switch(owner, pump)
    assert res.status_code == 409 and res.json()["error"]["code"] == "billing_mode_locked"
    assert as_user(owner).get(f"/api/pumps/{pump.id}/").json()["billing_mode_locked"] is True
    run_turn(clock, owner, b)
    assert switch(owner, pump).status_code == 200  # completed turns do not lock


def test_mode_switch_blocked_by_an_active_agreement(clock, owner, farmer, bigha_pump, field):
    b = run_turn(clock, owner, book_confirm(owner, farmer, bigha_pump, field))
    assert b.status == "completed"
    res = switch(owner, bigha_pump, "hourly")
    assert res.status_code == 409 and res.json()["error"]["code"] == "billing_mode_locked"
    # rate and installments may still change (they affect only new agreements)
    assert as_user(owner).patch(f"/api/pumps/{bigha_pump.id}/", {"bigha_rate": 1800}, format="json").status_code == 200


def test_fresh_pump_switches_and_per_bigha_needs_a_rate(clock, owner, pump):
    res = as_user(owner).patch(f"/api/pumps/{pump.id}/", {"billing_mode": "per_bigha"}, format="json")
    assert res.status_code == 400 and res.json()["error"]["fields"]["bigha_rate"] == ["required"]
    res = switch(owner, pump, installments=4)
    assert res.status_code == 400 and "installments" in res.json()["error"]["fields"]
    body = switch(owner, pump, installments=3).json()
    assert (body["billing_mode"], body["bigha_rate"], body["installments"], body["billing_mode_locked"]) == (
        "per_bigha", 1500, 3, False)
    assert switch(owner, pump, "hourly").status_code == 200
    assert AuditLog.objects.filter(action="pump.update").count() == 2


# --- 12. SMS ------------------------------------------------------------------------------------------------

def test_sms_area_dispute_on_a_season_bill(clock, owner, farmer, bigha_pump, field):
    bill = season_bills(book_confirm(owner, farmer, bigha_pump, field).agreement)[0]
    assert handle_inbound(farmer.phone, f"PANI NO {bill.code} 120") == (
        "PaniPala: The plot size must be from 1 to less than the agreed 99 dec.")
    assert handle_inbound(farmer.phone, f"PANI NO {bill.code} 90") == (
        f"PaniPala: Your dispute on bill {bill.code} (90 dec) was sent to the owner.")
    bill.refresh_from_db()
    assert (bill.status, bill.claimed_area_decimal, bill.claimed_minutes) == ("disputed", 90, None)


def test_sms_stop_in_per_bigha_mode(clock, owner, farmer, bigha_pump, field):
    from apps.bookings.services import turn_event

    b = book_confirm(owner, farmer, bigha_pump, field)
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    turn_event(b, owner, "start")
    clock.move_to(dhaka(2027, 2, 6, 7, 45))
    assert handle_inbound(owner.phone, "PANI STOP") == "PaniPala: Stopped. Ran 105 min. Season plan, no bill."


def test_sms_help_mentions_decimals():
    assert "decimals" in SMS_REPLIES["help_farmer"]["en"] and "শতাংশ" in SMS_REPLIES["help_farmer"]["bn"]


def _segments(text: str) -> int:
    if all(ord(ch) < 128 for ch in text):
        return 1 if len(text) <= 160 else math.ceil(len(text) / 153)
    return 1 if len(text) <= 70 else math.ceil(len(text) / 67)


LONG = {"mode": "season", "code": "WXYZ", "booking_code": "K4P2", "date": "2027-12-28", "start": "16:30",
        "end": "18:00", "area": 9999, "rate": 20000, "total": 6060000, "k": 3, "n": 3, "amount": 2020000,
        "result": "adjusted", "farmer": "Mosammat Shahida Khatun", "claimed": 9998, "minutes": 180, "paused": 60}


@pytest.mark.parametrize("kind", ["booking_confirmed", "bill_issued", "bill_disputed", "bill_resolved",
                                  "turn_recorded"])
@pytest.mark.parametrize("lang", ["bn", "en"])
def test_new_sms_templates_fit_two_segments(kind, lang):
    text = render(kind, lang, LONG)
    assert text and _segments(text) <= 2, (len(text), text)
    assert kind == "turn_recorded" or f"{kind}_season" in SMS_TEMPLATES


@pytest.mark.parametrize("key", ["stopped_season", "bill_disputed_season", "err_bad_area", "help_farmer"])
@pytest.mark.parametrize("lang", ["bn", "en"])
def test_new_sms_replies_fit_two_segments(key, lang):
    text = SMS_REPLIES[key][lang].format(code="WXYZ", minutes=180, area=9999)
    assert _segments(text) <= 2, (len(text), text)


# --- 13. scoping and API shapes ---------------------------------------------------------------------------

def test_agreement_scoping(clock, owner, farmer, bigha_pump, field, make_farmer, make_owner):
    a = book_confirm(owner, farmer, bigha_pump, field).agreement
    other_farmer, other_owner = make_farmer("01412000009", "Other"), make_owner("01912000008", "Other owner")
    assert as_user(other_farmer).get(f"/api/agreements/{a.id}/").status_code == 404
    assert as_user(other_owner).get(f"/api/agreements/{a.id}/").status_code == 404
    assert as_user(other_farmer).get("/api/agreements/").json()["results"] == []
    assert as_user(other_owner).get("/api/agreements/").json()["results"] == []
    assert len(as_user(owner).get(f"/api/agreements/?pump={bigha_pump.id}&status=active").json()["results"]) == 1
    assert as_user(owner).get("/api/agreements/?status=closed").json()["results"] == []


def test_agreement_detail_has_bills_turns_and_hours_per_bigha(clock, owner, farmer, bigha_pump, field):
    b = run_turn(clock, owner, book_confirm(owner, farmer, bigha_pump, field))
    body = as_user(farmer).get(f"/api/agreements/{b.agreement_id}/").json()
    assert set(body) >= {"id", "pump", "farmer", "plot", "season_start", "season_end", "area_decimal",
                         "original_area_decimal", "bigha_rate", "installments", "total_taka", "original_total_taka",
                         "billed_taka", "status", "created_at", "turns_count", "run_seconds_total",
                         "hours_per_bigha", "bills", "turns"}
    assert (body["billed_taka"], body["turns_count"], body["run_seconds_total"]) == (2250, 1, 5400)
    assert body["hours_per_bigha"] == 0.5  # 1.5 h over 3 bigha
    assert [x["installment_no"] for x in body["bills"]] == [1]
    assert body["turns"] == [{"booking_id": b.id, "code": b.code, "date": "2027-02-06", "slot_no": 1,
                              "run_seconds": 5400, "paused_seconds": 2100}]


def test_bill_and_booking_api_shapes(clock, owner, farmer, bigha_pump, field):
    b = transition(None, "create", farmer, pump=bigha_pump, plot=field, date=D, slot_no=1)
    preview = as_user(farmer).get(f"/api/bookings/{b.id}/").json()["season_preview"]
    assert preview == {"area_decimal": 99, "bigha_rate": 1500, "total_taka": 4500, "installments": 2,
                       "has_agreement": False}
    as_user(owner).post(f"/api/bookings/{b.id}/confirm/")
    body = as_user(farmer).get(f"/api/bookings/{b.id}/").json()
    assert body["season_preview"]["has_agreement"] is True and body["billing_mode"] == "per_bigha"
    bill = as_user(farmer).get("/api/bills/").json()["results"][0]
    assert (bill["kind"], bill["booking_id"], bill["booking_code"], bill["slot_no"], bill["events"]) == (
        "season", None, None, None, [])
    assert (bill["date"], bill["due_date"], bill["season_total_taka"], bill["area_decimal"]) == (
        "2027-02-05", "2026-12-01", 4500, 99)
    home = as_user(farmer).get("/api/dashboard/farmer/").json()
    assert [x["kind"] for x in home["bills_to_answer"]] == ["season"]


def test_hourly_booking_has_no_season_preview(clock, owner, farmer, pump, plot):
    b = transition(None, "create", farmer, pump=pump, plot=plot, date=D, slot_no=1)
    assert as_user(farmer).get(f"/api/bookings/{b.id}/").json()["season_preview"] is None


def test_unique_installment_constraint(clock, owner, farmer, bigha_pump, field):
    a = book_confirm(owner, farmer, bigha_pump, field).agreement
    assert season.issue_installment(a, 1)[1] is False
    with pytest.raises(IntegrityError):
        Bill.objects.create(code="QQQQ", kind="season", agreement=a, installment_no=1, installment_count=2,
                            pump=bigha_pump, farmer=farmer, run_seconds=0, paused_seconds=0, billed_minutes=0,
                            original_minutes=0, rate=1500, amount_taka=1, original_amount_taka=1,
                            issued_at=a.created_at)
