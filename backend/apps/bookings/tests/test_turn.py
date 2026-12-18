"""Turn control, live view, bills and jobs (Phase 6). Clock fixture starts 2027-02-05 10:00 Dhaka."""

import uuid
from datetime import date

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.applink.models import SmsMessage
from apps.billing.models import Bill
from apps.bookings.models import TurnEvent
from apps.bookings.state import transition
from apps.core.jobs import run_all
from apps.notifications.models import Notification
from conftest import dhaka

pytestmark = pytest.mark.django_db

D = date(2027, 2, 6)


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


@pytest.fixture
def confirmed(clock, owner, farmer, pump, plot):
    b = transition(None, "create", farmer, pump=pump, plot=plot, date=D, slot_no=1)
    return transition(b, "confirm", owner)


def ev(owner, b, type_, **body):
    return as_user(owner).post(f"/api/bookings/{b.id}/events/", {"type": type_, **body}, format="json")


@pytest.fixture
def second(clock, owner, make_farmer, make_plot, pump):
    salma = make_farmer("01412000003", "Salma Begum")
    b = transition(None, "create", salma, pump=pump, plot=make_plot(salma, pump), date=D, slot_no=2)
    return transition(b, "confirm", owner)


# --- Karim scenario end-to-end ------------------------------------------------------------------

def test_karim_scenario(clock, owner, farmer, confirmed):
    clock.move_to(dhaka(2027, 2, 6, 6, 2))
    res = ev(owner, confirmed, "start")
    assert res.status_code == 200, res.json()
    live = res.json()
    assert live["status"] == "running" and live["duplicate"] is False
    assert set(live) == {"booking_id", "status", "server_time", "run_seconds", "paused_seconds",
                         "current_pause_seconds", "makeup_seconds", "expected_end", "overrun_seconds",
                         "queue_position", "events", "locked_rate", "estimated_amount_taka", "duplicate",
                         "billing_mode"}  # + BIGHA_MODE 5

    clock.move_to(dhaka(2027, 2, 6, 6, 47))
    assert ev(owner, confirmed, "pause", reason="power_cut").json()["status"] == "paused"

    clock.move_to(dhaka(2027, 2, 6, 7, 0))
    farmer_live = as_user(farmer).get(f"/api/bookings/{confirmed.id}/live/").json()
    assert farmer_live["status"] == "paused"
    assert farmer_live["run_seconds"] == 45 * 60 and farmer_live["current_pause_seconds"] == 13 * 60
    assert farmer_live["expected_end"] == "2027-02-06T08:13:00+06:00"  # make-up time
    assert farmer_live["estimated_amount_taka"] == 75
    assert farmer_live["events"][1]["reason"] == "power_cut"

    clock.move_to(dhaka(2027, 2, 6, 7, 22))
    ev(owner, confirmed, "resume")
    clock.move_to(dhaka(2027, 2, 6, 8, 7))
    stop = ev(owner, confirmed, "stop").json()
    assert stop["status"] == "stopped" and stop["run_seconds"] == 5400 and stop["estimated_amount_taka"] == 150

    bill = Bill.objects.get(booking=confirmed)
    assert (bill.billed_minutes, bill.amount_taka, bill.paused_seconds) == (90, 150, 2100)
    body = as_user(farmer).get(f"/api/bills/{bill.id}/").json()
    assert body["billed_minutes"] == 90 and body["amount_taka"] == 150 and body["status"] == "pending"
    assert body["auto_accept_at"] == "2027-02-09T08:07:00+06:00" and body["is_paid"] is False
    assert [e["type"] for e in body["events"]] == ["start", "pause", "resume", "stop"]
    assert body["booking_code"] == confirmed.code and body["date"] == "2027-02-06" and body["slot_no"] == 1

    sms = SmsMessage.objects.get(kind="bill_issued")
    assert sms.phone == farmer.phone
    assert sms.body.startswith(f"PaniPala বিল {bill.code}: 90 মিনিট x 100৳/ঘণ্টা = 150৳ (বিরতি 35 মি. বাদ)")
    assert f"PANI OK {bill.code}" in sms.body


def test_bill_shape_and_scoping(clock, owner, farmer, confirmed, make_owner, make_farmer):
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    ev(owner, confirmed, "start")
    clock.move_to(dhaka(2027, 2, 6, 7, 0))
    ev(owner, confirmed, "stop")
    rows = as_user(owner).get("/api/bills/").json()["results"]
    assert len(rows) == 1
    assert set(rows[0]) == {"id", "code", "booking_id", "booking_code", "pump", "farmer", "date", "slot_no",
                            "run_seconds", "paused_seconds", "billed_minutes", "original_minutes", "rate",
                            "amount_taka", "original_amount_taka", "status", "claimed_minutes", "dispute_reason",
                            "owner_note", "issued_at", "responded_at", "clock_flag", "is_paid", "auto_accept_at",
                            "events",
                            # + BIGHA_MODE 5
                            "kind", "agreement_id", "installment_no", "installment_count", "area_decimal",
                            "claimed_area_decimal", "due_date", "season_total_taka"}
    assert as_user(farmer).get("/api/bills/", {"status": "pending"}).json()["results"][0]["id"] == rows[0]["id"]
    assert as_user(farmer).get("/api/bills/", {"status": "accepted"}).json()["results"] == []
    assert as_user(make_owner("01912000009", "Other")).get(f"/api/bills/{rows[0]['id']}/").status_code == 404
    assert as_user(make_farmer("01412000003", "Salma")).get("/api/bills/").json()["results"] == []


# --- 6.3 event rules via API -----------------------------------------------------------------------

def test_duplicate_client_uuid(clock, owner, confirmed):
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    u = str(uuid.uuid4())
    first = ev(owner, confirmed, "start", client_uuid=u)
    again = ev(owner, confirmed, "start", client_uuid=u)
    assert first.json()["duplicate"] is False
    assert again.status_code == 200 and again.json()["duplicate"] is True and again.json()["status"] == "running"
    assert TurnEvent.objects.filter(booking=confirmed).count() == 1


def test_out_of_order_409(clock, owner, confirmed):
    clock.move_to(dhaka(2027, 2, 6, 6, 30))
    ev(owner, confirmed, "start")
    res = ev(owner, confirmed, "pause", reason="power_cut", device_time="2027-02-06T06:10:00+06:00")
    assert res.status_code == 409 and res.json()["error"]["code"] == "out_of_order"


def test_future_device_time_clamped(clock, owner, confirmed):
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    ev(owner, confirmed, "start", device_time="2027-02-06T06:30:00+06:00")
    assert TurnEvent.objects.get(booking=confirmed).effective_time == dhaka(2027, 2, 6, 6, 0)


def test_clock_flag_over_12h(clock, owner, confirmed):
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    ev(owner, confirmed, "start", device_time="2027-02-05T17:00:00+06:00")
    clock.move_to(dhaka(2027, 2, 6, 7, 0))
    ev(owner, confirmed, "stop")
    assert TurnEvent.objects.filter(booking=confirmed, clock_flag=True).count() == 1
    assert Bill.objects.get(booking=confirmed).clock_flag is True


def test_start_blocked_when_another_turn_running(clock, owner, confirmed, second):
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    ev(owner, confirmed, "start")
    clock.move_to(dhaka(2027, 2, 6, 7, 45))
    res = ev(owner, second, "start")
    assert res.status_code == 409 and res.json()["error"]["code"] == "pump_busy"


def test_event_validation_and_roles(clock, owner, farmer, confirmed):
    assert ev(owner, confirmed, "jump").json()["error"]["fields"] == {"type": ["invalid_choice"]}
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    ev(owner, confirmed, "start")
    res = ev(owner, confirmed, "pause")
    assert res.status_code == 400 and res.json()["error"]["fields"] == {"reason": ["required"]}
    assert ev(farmer, confirmed, "stop").status_code == 403


# --- notifications on turns ------------------------------------------------------------------------

def test_stop_alerts_next_farmer_once(clock, owner, confirmed, second):
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    ev(owner, confirmed, "start")
    clock.move_to(dhaka(2027, 2, 6, 7, 50))
    ev(owner, confirmed, "stop")
    second.refresh_from_db()
    assert second.next_alert_sent_at == dhaka(2027, 2, 6, 7, 50)
    sms = SmsMessage.objects.get(kind="turn_next")
    assert sms.phone == second.farmer.phone and "08:00" in sms.body
    assert run_all()["send_next_turn_alerts"] == 0  # already sent


def test_turn_shifted_on_resume(clock, owner, confirmed, second):
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    ev(owner, confirmed, "start")
    clock.move_to(dhaka(2027, 2, 6, 6, 30))
    ev(owner, confirmed, "pause", reason="power_cut")
    assert not SmsMessage.objects.filter(kind="turn_shifted").exists()  # pause just started: no shift yet
    clock.move_to(dhaka(2027, 2, 6, 6, 50))
    ev(owner, confirmed, "resume")  # 20 min pause -> expected end 08:20
    second.refresh_from_db()
    assert second.shift_alert_start == dhaka(2027, 2, 6, 8, 20)
    sms = SmsMessage.objects.get(kind="turn_shifted")
    assert "08:20" in sms.body and sms.phone == second.farmer.phone


def test_small_shift_not_notified(clock, owner, confirmed, second):
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    ev(owner, confirmed, "start")
    clock.move_to(dhaka(2027, 2, 6, 6, 30))
    ev(owner, confirmed, "pause", reason="other")
    clock.move_to(dhaka(2027, 2, 6, 6, 34))
    ev(owner, confirmed, "resume")  # 4 min
    assert not SmsMessage.objects.filter(kind="turn_shifted").exists()


def test_queue_position(clock, owner, farmer, confirmed, second):
    live = as_user(second.farmer).get(f"/api/bookings/{second.id}/live/").json()
    assert live["queue_position"] == 1 and live["status"] == "not_started"
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    ev(owner, confirmed, "start")
    clock.move_to(dhaka(2027, 2, 6, 7, 58))
    ev(owner, confirmed, "stop")
    assert as_user(second.farmer).get(f"/api/bookings/{second.id}/live/").json()["queue_position"] == 0


# --- no-show -----------------------------------------------------------------------------------------

def test_no_show_timing(clock, owner, farmer, confirmed):
    clock.move_to(dhaka(2027, 2, 6, 6, 10))
    res = as_user(owner).post(f"/api/bookings/{confirmed.id}/no-show/")
    assert res.status_code == 409 and res.json()["error"]["code"] == "too_early_for_no_show"
    clock.move_to(dhaka(2027, 2, 6, 6, 15))
    res = as_user(owner).post(f"/api/bookings/{confirmed.id}/no-show/")
    assert res.status_code == 200 and res.json()["status"] == "no_show"
    assert not Bill.objects.exists()
    assert SmsMessage.objects.filter(kind="turn_no_show", phone=farmer.phone).exists()


# --- pump day ------------------------------------------------------------------------------------------

def test_pump_day(clock, owner, farmer, confirmed, second, pump, make_owner):
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    ev(owner, confirmed, "start")
    body = as_user(owner).get(f"/api/pumps/{pump.id}/day/").json()
    assert body["date"] == "2027-02-06" and body["running_booking_id"] == confirmed.id
    assert [b["slot_no"] for b in body["bookings"]] == [1, 2]
    assert as_user(farmer).get(f"/api/pumps/{pump.id}/day/").status_code == 403
    assert as_user(make_owner("01912000009", "Other")).get(f"/api/pumps/{pump.id}/day/").status_code == 404


# --- jobs ----------------------------------------------------------------------------------------------

def test_job_next_turn_alert_window(clock, owner, confirmed):
    clock.move_to(dhaka(2027, 2, 6, 5, 44))
    assert run_all()["send_next_turn_alerts"] == 0
    clock.move_to(dhaka(2027, 2, 6, 5, 45))
    assert run_all()["send_next_turn_alerts"] == 1
    assert run_all()["send_next_turn_alerts"] == 0  # idempotent


def test_r5_auto_stop_and_priority(clock, owner, farmer, plot, pump, confirmed):
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    ev(owner, confirmed, "start")
    clock.move_to(dhaka(2027, 2, 6, 6, 30))
    ev(owner, confirmed, "pause", reason="power_cut")
    clock.move_to(dhaka(2027, 2, 6, 7, 30))
    assert run_all()["enforce_pause_limit"] == 0  # exactly 60 min: not yet
    clock.move_to(dhaka(2027, 2, 6, 7, 31))
    assert run_all()["enforce_pause_limit"] == 1
    confirmed.refresh_from_db()
    assert confirmed.status == "completed" and confirmed.auto_stopped is True
    bill = Bill.objects.get(booking=confirmed)
    assert bill.billed_minutes == 30 and bill.amount_taka == 50
    stop = confirmed.events.order_by("id").last()
    assert (stop.reason, stop.source, stop.actor_id) == ("auto_pause_limit", "system", None)
    assert SmsMessage.objects.filter(kind="bill_issued").count() == 1
    assert run_all()["enforce_pause_limit"] == 0  # idempotent
    nxt = as_user(farmer).post("/api/bookings/", {"pump_id": pump.id, "plot_id": plot.id, "date": "2027-02-07",
                                                   "slot_no": 1}, format="json").json()
    assert nxt["is_priority"] is True


def test_r6_overrun_alert_once(clock, owner, confirmed):
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    ev(owner, confirmed, "start")
    clock.move_to(dhaka(2027, 2, 6, 8, 30))
    assert run_all()["send_overrun_alerts"] == 0  # exactly +30 min: not yet
    clock.move_to(dhaka(2027, 2, 6, 8, 31))
    assert run_all()["send_overrun_alerts"] == 1
    sms = SmsMessage.objects.get(kind="overrun_alert")
    assert sms.phone == owner.phone and "31 মিনিট" in sms.body
    clock.move_to(dhaka(2027, 2, 6, 9, 31))
    assert run_all()["send_overrun_alerts"] == 0
    live = as_user(confirmed.farmer).get(f"/api/bookings/{confirmed.id}/live/").json()
    assert live["overrun_seconds"] == 91 * 60


def test_r7_reminder_and_auto_accept(clock, owner, farmer, confirmed):
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    ev(owner, confirmed, "start")
    clock.move_to(dhaka(2027, 2, 6, 7, 0))
    ev(owner, confirmed, "stop")
    clock.move_to(dhaka(2027, 2, 7, 6, 59))
    assert run_all()["bill_reminders"] == 0
    clock.move_to(dhaka(2027, 2, 7, 7, 0))
    assert run_all()["bill_reminders"] == 1
    assert run_all()["bill_reminders"] == 0
    assert SmsMessage.objects.filter(kind="bill_reminder", phone=farmer.phone).count() == 1
    clock.move_to(dhaka(2027, 2, 9, 6, 59))
    assert run_all()["auto_accept_bills"] == 0
    clock.move_to(dhaka(2027, 2, 9, 7, 0))
    assert run_all()["auto_accept_bills"] == 1
    bill = Bill.objects.get(booking=confirmed)
    assert bill.status == "auto_accepted" and bill.responded_at == dhaka(2027, 2, 9, 7, 0)
    assert Notification.objects.filter(kind="bill_auto_accepted").count() == 2  # farmer + owner
    assert not SmsMessage.objects.filter(kind="bill_auto_accepted").exists()
    assert run_all()["auto_accept_bills"] == 0


def test_retry_failed_sms_max_3(farmer, monkeypatch):
    from apps.applink.base import ApplinkUnavailable
    from apps.applink.mock import MockApplinkClient
    from apps.notifications.services import send_sms

    def down(self, phones, message):
        raise ApplinkUnavailable("down")

    monkeypatch.setattr(MockApplinkClient, "sms_send", down)
    msg = send_sms(farmer, "hello")
    assert msg.status == "failed"
    for _ in range(3):
        assert run_all()["retry_failed_sms"] == 1
    assert run_all()["retry_failed_sms"] == 0
    msg.refresh_from_db()
    assert msg.retries == 3 and msg.status == "failed"
    monkeypatch.undo()
    m2 = send_sms(farmer, "x")
    m2.status, m2.retries = "failed", 0
    m2.save()
    assert run_all()["retry_failed_sms"] == 1
    m2.refresh_from_db()
    assert m2.status == "sent" and m2.retries == 1


def test_jobs_idempotent_full_run(clock, owner, confirmed):
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    ev(owner, confirmed, "start")
    clock.move_to(dhaka(2027, 2, 6, 6, 30))
    ev(owner, confirmed, "pause", reason="power_cut")
    clock.move_to(dhaka(2027, 2, 9, 12, 0))
    first = run_all()
    second_run = run_all()
    assert first["enforce_pause_limit"] == 1 and first["auto_accept_bills"] == 0
    assert all(v == 0 for k, v in second_run.items() if k != "auto_accept_bills")


def test_run_jobs_command_prints_counts(capsys, db):
    call_command("run_jobs")
    out = capsys.readouterr().out.strip().splitlines()
    assert out == ["send_next_turn_alerts: 0", "enforce_pause_limit: 0", "send_overrun_alerts: 0",
                   "bill_reminders: 0", "auto_accept_bills: 0", "retry_failed_sms: 0",
                   "issue_season_installments: 0", "close_finished_agreements: 0"]  # + BIGHA_MODE jobs
