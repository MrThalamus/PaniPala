"""POST /api/sync — offline outbox (Phase 11). Clock fixture: 2027-02-05 10:00 Dhaka."""

import uuid
from datetime import date

import pytest
from rest_framework.test import APIClient

from apps.billing.models import Bill, Payment
from apps.bookings.models import TurnEvent
from apps.bookings.state import transition
from apps.core.models import AuditLog
from conftest import dhaka

pytestmark = pytest.mark.django_db


def as_user(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture(autouse=True)
def mock_mode(settings):
    settings.APPLINK_MODE = "mock"
    settings.SUBSCRIPTION_REQUIRED = True


@pytest.fixture
def confirmed(clock, owner, farmer, pump, plot):
    b = transition(None, "create", farmer, pump=pump, plot=plot, date=date(2027, 2, 6), slot_no=1)
    return transition(b, "confirm", owner)


def act(kind, payload, device_time=None, cu=None):
    return {"client_uuid": cu or str(uuid.uuid4()), "kind": kind, "payload": payload, "device_time": device_time}


def turn(b, type_, at, **extra):
    return act("turn_event", {"booking_id": b.id, "type": type_, **extra}, device_time=at)


def test_offline_pause_resume_synced_in_order(clock, owner, confirmed):
    """Owner went offline at 06:30, paused 06:47 and resumed 07:22 offline; syncs at 07:30."""
    clock.move_to(dhaka(2027, 2, 6, 6, 2))
    as_user(owner).post(f"/api/bookings/{confirmed.id}/events/", {"type": "start"}, format="json")
    clock.move_to(dhaka(2027, 2, 6, 7, 30))
    actions = [
        turn(confirmed, "pause", "2027-02-06T06:47:00+06:00", reason="power_cut"),
        turn(confirmed, "resume", "2027-02-06T07:22:00+06:00"),
    ]
    res = as_user(owner).post("/api/sync/", {"actions": actions}, format="json")
    assert res.status_code == 200
    results = res.json()["results"]
    assert [r["ok"] for r in results] == [True, True]
    assert [r["client_uuid"] for r in results] == [a["client_uuid"] for a in actions]
    assert results[-1]["data"]["status"] == "running"
    events = list(TurnEvent.objects.filter(booking=confirmed).order_by("effective_time"))
    assert [(e.type, e.source) for e in events] == [("start", "app"), ("pause", "offline_sync"), ("resume", "offline_sync")]
    assert events[1].effective_time == dhaka(2027, 2, 6, 6, 47)

    clock.move_to(dhaka(2027, 2, 6, 8, 7))
    as_user(owner).post(f"/api/bookings/{confirmed.id}/events/", {"type": "stop"}, format="json")
    bill = Bill.objects.get(booking=confirmed)
    assert (bill.billed_minutes, bill.amount_taka) == (90, 150)
    assert AuditLog.objects.filter(action="booking.pause", source="offline_sync").exists()


def test_resending_same_outbox_does_not_duplicate(clock, owner, confirmed):
    clock.move_to(dhaka(2027, 2, 6, 6, 10))
    actions = [turn(confirmed, "start", "2027-02-06T06:00:00+06:00"),
               turn(confirmed, "pause", "2027-02-06T06:05:00+06:00", reason="other")]
    first = as_user(owner).post("/api/sync/", {"actions": actions}, format="json").json()["results"]
    again = as_user(owner).post("/api/sync/", {"actions": actions}, format="json").json()["results"]
    assert all(r["ok"] for r in first + again)
    assert [r["data"]["duplicate"] for r in again] == [True, True]
    assert TurnEvent.objects.filter(booking=confirmed).count() == 2


def test_failing_action_does_not_block_others(clock, owner, confirmed, farmer):
    clock.move_to(dhaka(2027, 2, 6, 6, 10))
    actions = [
        turn(confirmed, "pause", "2027-02-06T06:01:00+06:00", reason="other"),  # not running yet -> fails
        turn(confirmed, "start", "2027-02-06T06:00:00+06:00"),
        act("turn_event", {"booking_id": 999999, "type": "stop"}),
        {"client_uuid": "not-a-uuid", "kind": "turn_event", "payload": {}},
        act("teleport", {}),
        act("bill_accept", {"bill_id": 1}),  # owner may not accept bills
        turn(confirmed, "pause", "2027-02-06T06:05:00+06:00", reason="power_cut"),
    ]
    results = as_user(owner).post("/api/sync/", {"actions": actions}, format="json").json()["results"]
    assert [r["ok"] for r in results] == [False, True, False, False, False, False, True]
    assert [r.get("error_code") for r in results] == [
        "invalid_transition", None, "not_found", "validation_error", "validation_error", "forbidden", None]
    confirmed.refresh_from_db()
    assert confirmed.status == "paused"


def test_out_of_order_inside_batch_is_reported(clock, owner, confirmed):
    clock.move_to(dhaka(2027, 2, 6, 6, 30))
    actions = [turn(confirmed, "start", "2027-02-06T06:20:00+06:00"),
               turn(confirmed, "pause", "2027-02-06T06:10:00+06:00", reason="other")]
    results = as_user(owner).post("/api/sync/", {"actions": actions}, format="json").json()["results"]
    assert [r.get("error_code") for r in results] == [None, "out_of_order"]


def _bill(clock, owner, confirmed) -> Bill:
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    b = transition(confirmed, "start", owner)
    clock.move_to(dhaka(2027, 2, 6, 7, 0))
    transition(b, "stop", owner)
    return Bill.objects.get(booking=confirmed)


def test_bill_accept_and_dispute_offline(clock, owner, farmer, confirmed):
    bill = _bill(clock, owner, confirmed)
    cu = str(uuid.uuid4())
    action = act("bill_accept", {"bill_id": bill.id}, cu=cu)
    r1 = as_user(farmer).post("/api/sync/", {"actions": [action]}, format="json").json()["results"][0]
    r2 = as_user(farmer).post("/api/sync/", {"actions": [action]}, format="json").json()["results"][0]
    assert r1["ok"] and r1["data"]["status"] == "accepted" and r2["ok"]  # repeat is a no-op
    assert AuditLog.objects.filter(action="bill.accept", source="offline_sync").count() == 1


def test_bill_dispute_offline_and_repeat(clock, owner, farmer, confirmed):
    bill = _bill(clock, owner, confirmed)
    action = act("bill_dispute", {"bill_id": bill.id, "claimed_minutes": 50, "reason": "weak flow"})
    for _ in range(2):
        r = as_user(farmer).post("/api/sync/", {"actions": [action]}, format="json").json()["results"][0]
        assert r["ok"] and r["data"]["status"] == "disputed" and r["data"]["claimed_minutes"] == 50
    bad = act("bill_dispute", {"bill_id": bill.id, "claimed_minutes": 70, "reason": "x"})
    assert as_user(farmer).post("/api/sync/", {"actions": [bad]}, format="json").json()["results"][0]["error_code"] == \
        "invalid_transition"


def test_payment_record_offline_idempotent(clock, owner, farmer, pump, confirmed):
    action = act("payment_record", {"pump_id": pump.id, "farmer_id": farmer.id, "amount_taka": 100, "method": "cash"})
    for _ in range(2):
        r = as_user(owner).post("/api/sync/", {"actions": [action]}, format="json").json()["results"][0]
        assert r["ok"] and r["data"]["status"] == "confirmed"
    assert Payment.objects.count() == 1
    assert AuditLog.objects.filter(action="payment.record", source="offline_sync").exists()
    bad = act("payment_record", {"pump_id": pump.id, "farmer_id": farmer.id, "amount_taka": 0, "method": "cash"})
    assert as_user(owner).post("/api/sync/", {"actions": [bad]}, format="json").json()["results"][0]["error_code"] == \
        "validation_error"


def test_scoping(clock, confirmed, make_owner, make_farmer):
    other = make_owner("01912000009", "Other")
    r = as_user(other).post("/api/sync/", {"actions": [act("turn_event", {"booking_id": confirmed.id, "type": "start"})]},
                            format="json").json()["results"][0]
    assert r["error_code"] == "not_found"


def test_sync_input_validation(owner):
    c = as_user(owner)
    assert c.post("/api/sync/", {"actions": "x"}, format="json").status_code == 400
    assert c.post("/api/sync/", {"actions": [{}] * 101}, format="json").status_code == 400
    assert c.post("/api/sync/", {"actions": []}, format="json").json() == {"results": []}
    assert APIClient().post("/api/sync/", {"actions": []}, format="json").status_code == 401
