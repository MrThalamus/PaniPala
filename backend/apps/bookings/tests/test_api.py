"""Booking + notification API (Phase 5). Clock: 2027-02-05 10:00 Dhaka (fixture `clock`)."""

from datetime import date, timedelta

import pytest
from django.db.models.query import QuerySet
from rest_framework.test import APIClient

from apps.applink.models import SmsMessage
from apps.bookings.models import Booking
from apps.bookings.state import transition
from apps.notifications.models import Notification
from apps.subscriptions.models import Subscription
from conftest import dhaka

pytestmark = pytest.mark.django_db

TOMORROW = "2027-02-06"


def as_user(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture(autouse=True)
def sms_on(settings):
    settings.APPLINK_MODE = "mock"
    settings.SMS_ENABLED = True
    settings.SMS_FORCE_ENGLISH = False
    settings.SUBSCRIPTION_REQUIRED = True


def book(client, pump, plot, d=TOMORROW, slot=3):
    return client.post("/api/bookings/", {"pump_id": pump.id, "plot_id": plot.id, "date": d, "slot_no": slot},
                       format="json")


@pytest.fixture
def salma(make_farmer, make_plot, pump):
    s = make_farmer("01412000003", "Salma Begum")
    s.plot = make_plot(s, pump, "জমি", 33)
    return s


# --- the acceptance flow -------------------------------------------------------------------------

def test_book_confirm_flow(clock, owner, farmer, pump, plot):
    res = book(as_user(farmer), pump, plot)
    assert res.status_code == 201, res.json()
    b = res.json()
    assert set(b) == {"id", "code", "pump", "farmer", "plot", "date", "slot_no", "slot_start", "slot_end", "status",
                      "locked_rate", "removal_reason", "source", "is_priority", "started_at", "ended_at", "bill_id",
                      "created_at",
                      # + BIGHA_MODE 5
                      "billing_mode", "agreement_id", "run_seconds", "paused_seconds", "season_preview"}
    assert (b["status"], b["slot_no"], b["date"], b["locked_rate"], b["bill_id"]) == ("requested", 3, TOMORROW, None, None)
    assert b["slot_start"] == "2027-02-06T10:00:00+06:00" and b["slot_end"] == "2027-02-06T12:00:00+06:00"
    assert b["pump"] == {"id": pump.id, "name": pump.name}
    assert b["plot"] == {"id": plot.id, "name": plot.name, "area_decimal": 66}

    inbox = as_user(owner).get("/api/bookings/", {"status": "requested"}).json()["results"]
    assert [x["id"] for x in inbox] == [b["id"]]
    note = Notification.objects.get(user=owner)
    assert note.kind == "booking_requested" and note.params["booking_code"] == b["code"]
    assert note.params["start"] == "10:00" and note.params["farmer"] == "Karim"
    assert not SmsMessage.objects.filter(kind="booking_requested").exists()  # in-app only

    res = as_user(owner).post(f"/api/bookings/{b['id']}/confirm/")
    assert res.status_code == 200 and res.json()["status"] == "confirmed" and res.json()["locked_rate"] == 100
    detail = as_user(farmer).get(f"/api/bookings/{b['id']}/").json()
    assert detail["status"] == "confirmed" and detail["locked_rate"] == 100 and detail["events"] == []


def test_second_farmer_cannot_take_same_slot(clock, farmer, pump, plot, salma):
    assert book(as_user(farmer), pump, plot).status_code == 201
    res = book(as_user(salma), pump, salma.plot)
    assert res.status_code == 409 and res.json()["error"]["code"] == "slot_taken"


def test_race_unique_constraint_maps_to_slot_taken(clock, farmer, pump, plot, salma, monkeypatch, settings):
    settings.SUBSCRIPTION_REQUIRED = False
    book(as_user(farmer), pump, plot)
    real_exists = QuerySet.exists
    # simulate the race: the pre-check sees a free slot, the DB constraint catches it
    monkeypatch.setattr(QuerySet, "exists", lambda self: False if self.model is Booking else real_exists(self))
    res = book(as_user(salma), pump, salma.plot)
    assert res.status_code == 409 and res.json()["error"]["code"] == "slot_taken"


@pytest.mark.parametrize("d,code", [("2027-02-20", "out_of_window"), ("2027-02-04", "out_of_window")])
def test_booking_window(clock, farmer, pump, plot, d, code):
    res = book(as_user(farmer), pump, plot, d)
    assert res.status_code == 400 and res.json()["error"]["fields"] == {"date": [code]}


def test_season(clock, farmer, pump, plot):
    pump.season_end = date(2027, 2, 5)
    pump.save()
    res = book(as_user(farmer), pump, plot)
    assert res.json()["error"]["fields"] == {"date": ["out_of_season"]}


def test_plan_inactive(clock, owner, farmer, pump, plot):
    Subscription.objects.filter(owner=owner).update(status="UNREGISTERED")
    res = book(as_user(farmer), pump, plot)
    assert res.status_code == 403 and res.json()["error"]["code"] == "plan_inactive"


@pytest.mark.parametrize("body,field", [
    ({"plot_id": 1, "date": TOMORROW, "slot_no": 1}, "pump_id"),
    ({"pump_id": 1, "plot_id": 1, "date": "tomorrow", "slot_no": 1}, "date"),
    ({"pump_id": 1, "plot_id": 1, "date": TOMORROW, "slot_no": 0}, "slot_no"),
])
def test_create_input_validation(clock, farmer, body, field):
    res = as_user(farmer).post("/api/bookings/", body, format="json")
    assert res.status_code == 400 and field in res.json()["error"]["fields"]


def test_create_with_other_farmers_plot(clock, farmer, pump, salma):
    res = book(as_user(farmer), pump, salma.plot)
    assert res.json()["error"]["fields"] == {"plot_id": ["does_not_exist"]}


def test_owner_cannot_create(clock, owner, pump, plot):
    assert book(as_user(owner), pump, plot).status_code == 403


# --- cancel / remove -----------------------------------------------------------------------------

def test_cancel_and_2h_rule(clock, owner, farmer, pump, plot):
    c = as_user(farmer)
    b1 = book(c, pump, plot, slot=3).json()
    res = c.post(f"/api/bookings/{b1['id']}/cancel/")
    assert res.status_code == 200 and res.json()["status"] == "cancelled"
    assert Notification.objects.filter(user=owner, kind="booking_cancelled").exists()
    assert not SmsMessage.objects.filter(kind="booking_cancelled").exists()

    b2 = book(c, pump, plot, slot=1).json()  # 06:00 tomorrow
    clock.move_to(dhaka(2027, 2, 6, 4, 30))
    res = c.post(f"/api/bookings/{b2['id']}/cancel/")
    assert res.status_code == 409 and res.json()["error"]["code"] == "too_late_to_cancel"


def test_remove_requires_reason_and_notifies(clock, owner, farmer, pump, plot):
    b = book(as_user(farmer), pump, plot).json()
    res = as_user(owner).post(f"/api/bookings/{b['id']}/remove/", {"reason": " "}, format="json")
    assert res.status_code == 400 and res.json()["error"]["fields"] == {"reason": ["required"]}
    res = as_user(owner).post(f"/api/bookings/{b['id']}/remove/", {"reason": "pump repair"}, format="json")
    assert res.status_code == 200 and res.json()["status"] == "removed" and res.json()["removal_reason"] == "pump repair"
    note = Notification.objects.get(user=farmer, kind="booking_removed")
    assert note.params["reason"] == "pump repair"
    sms = SmsMessage.objects.get(kind="booking_removed")
    assert sms.phone == farmer.phone
    assert sms.body == "PaniPala: 6 Feb স্লট 3 বাতিল করেছেন মালিক। কারণ: pump repair"


def test_remove_confirmed_booking(clock, owner, farmer, pump, plot):
    b = book(as_user(farmer), pump, plot).json()
    as_user(owner).post(f"/api/bookings/{b['id']}/confirm/")
    res = as_user(owner).post(f"/api/bookings/{b['id']}/remove/", {"reason": "slot double-booked"}, format="json")
    assert res.json()["status"] == "removed"


# --- scoping / roles -----------------------------------------------------------------------------

def test_other_owner_gets_404(clock, farmer, pump, plot, make_owner):
    b = book(as_user(farmer), pump, plot).json()
    other = as_user(make_owner("01912000009", "Other"))
    assert other.get(f"/api/bookings/{b['id']}/").status_code == 404
    assert other.post(f"/api/bookings/{b['id']}/confirm/").status_code == 404
    assert other.post(f"/api/bookings/{b['id']}/remove/", {"reason": "x"}, format="json").status_code == 404
    assert other.get("/api/bookings/").json()["results"] == []


def test_other_farmer_gets_404(clock, farmer, pump, plot, salma):
    b = book(as_user(farmer), pump, plot).json()
    assert as_user(salma).get(f"/api/bookings/{b['id']}/").status_code == 404
    assert as_user(salma).post(f"/api/bookings/{b['id']}/cancel/").status_code == 404


def test_role_checks(clock, owner, farmer, pump, plot):
    b = book(as_user(farmer), pump, plot).json()
    assert as_user(farmer).post(f"/api/bookings/{b['id']}/confirm/").status_code == 403
    assert as_user(owner).post(f"/api/bookings/{b['id']}/cancel/").status_code == 403


def test_list_filters(clock, owner, farmer, pump, plot):
    c = as_user(farmer)
    b1 = book(c, pump, plot, TOMORROW, 3).json()
    b2 = book(c, pump, plot, "2027-02-07", 1).json()
    c.post(f"/api/bookings/{b2['id']}/cancel/")
    ids = lambda params: [x["id"] for x in c.get("/api/bookings/", params).json()["results"]]  # noqa: E731
    assert ids({}) == [b1["id"], b2["id"]]
    assert ids({"upcoming": "1"}) == [b1["id"]]
    assert ids({"status": "cancelled"}) == [b2["id"]]
    assert ids({"status": "requested,cancelled"}) == [b1["id"], b2["id"]]
    assert ids({"date": "2027-02-07"}) == [b2["id"]]
    assert ids({"pump": pump.id}) == [b1["id"], b2["id"]]
    assert c.get("/api/bookings/", {"date": "x"}).status_code == 400


# --- confirmed SMS policy ------------------------------------------------------------------------------

@pytest.mark.parametrize("last_seen,expect_sms", [(None, True), (timedelta(hours=25), True), (timedelta(hours=2), False)])
def test_confirmed_sms_only_when_farmer_away(clock, owner, farmer, pump, plot, last_seen, expect_sms):
    b = book(as_user(farmer), pump, plot).json()
    farmer.last_seen_at = None if last_seen is None else dhaka(2027, 2, 5, 10) - last_seen
    farmer.save(update_fields=["last_seen_at"])
    as_user(owner).post(f"/api/bookings/{b['id']}/confirm/")
    assert Notification.objects.filter(user=farmer, kind="booking_confirmed").exists()
    sms = SmsMessage.objects.filter(kind="booking_confirmed")
    assert sms.exists() is expect_sms
    if expect_sms:
        assert sms.get().body == f"PaniPala: 6 Feb 10:00-12:00 পালা নিশ্চিত। দর 100৳/ঘণ্টা। বুকিং {b['code']}"


def test_english_sms(clock, owner, farmer, pump, plot, settings):
    farmer.language = "en"
    farmer.save()
    b = book(as_user(farmer), pump, plot).json()
    farmer.last_seen_at = None  # booking just now marked the farmer as active; make them "away"
    farmer.save(update_fields=["last_seen_at"])
    as_user(owner).post(f"/api/bookings/{b['id']}/confirm/")
    assert SmsMessage.objects.get(kind="booking_confirmed").body.startswith("PaniPala: 6 Feb 10:00-12:00 turn confirmed")


def test_force_english_and_sms_disabled(clock, owner, farmer, pump, plot, settings):
    settings.SMS_FORCE_ENGLISH = True
    b = book(as_user(farmer), pump, plot).json()
    as_user(owner).post(f"/api/bookings/{b['id']}/remove/", {"reason": "x"}, format="json")
    assert SmsMessage.objects.get(kind="booking_removed").body.startswith("PaniPala: The owner cancelled")
    settings.SMS_ENABLED = False
    b = book(as_user(farmer), pump, plot, slot=4).json()
    as_user(owner).post(f"/api/bookings/{b['id']}/remove/", {"reason": "y"}, format="json")
    assert SmsMessage.objects.filter(kind="booking_removed").count() == 1
    assert Notification.objects.filter(user=farmer, kind="booking_removed").count() == 2


# --- R5 priority ---------------------------------------------------------------------------------------

def _auto_stopped(owner, farmer, pump, plot, clock):
    b = transition(None, "create", farmer, pump=pump, plot=plot, date=date(2027, 2, 6), slot_no=1)
    b = transition(b, "confirm", owner)
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    b = transition(b, "start", owner)
    clock.move_to(dhaka(2027, 2, 6, 6, 30))
    b = transition(b, "pause", owner, reason="power_cut")
    clock.move_to(dhaka(2027, 2, 6, 7, 31))
    return transition(b, "stop", None)


def test_priority_after_auto_stop(clock, owner, farmer, pump, plot):
    stopped = _auto_stopped(owner, farmer, pump, plot, clock)
    nxt = book(as_user(farmer), pump, plot, "2027-02-08", 2).json()
    assert nxt["is_priority"] is True
    stopped.refresh_from_db()
    assert stopped.priority_used_by_id == nxt["id"]
    again = book(as_user(farmer), pump, plot, "2027-02-09", 2).json()
    assert again["is_priority"] is False  # used once
    note = Notification.objects.filter(user=owner, kind="booking_requested").order_by("id")
    # the auto-stopped booking was created directly via the state machine (no notification)
    assert [n.params["is_priority"] for n in note] == [True, False]


def test_priority_expires_after_7_days(clock, owner, farmer, pump, plot):
    _auto_stopped(owner, farmer, pump, plot, clock)
    clock.move_to(dhaka(2027, 2, 13, 7, 32))
    assert book(as_user(farmer), pump, plot, "2027-02-14", 2).json()["is_priority"] is False


def test_inbox_lists_priority_first(clock, owner, farmer, pump, plot, salma):
    _auto_stopped(owner, farmer, pump, plot, clock)
    s = book(as_user(salma), pump, salma.plot, "2027-02-07", 1).json()
    k = book(as_user(farmer), pump, plot, "2027-02-08", 2).json()
    inbox = as_user(owner).get("/api/bookings/", {"status": "requested"}).json()["results"]
    assert [x["id"] for x in inbox] == [k["id"], s["id"]]


# --- notifications endpoint ------------------------------------------------------------------------------

def test_notifications_list_and_read_all(clock, owner, farmer, pump, plot):
    b = book(as_user(farmer), pump, plot).json()
    as_user(owner).post(f"/api/bookings/{b['id']}/confirm/")
    res = as_user(farmer).get("/api/notifications/").json()["results"]
    assert [n["kind"] for n in res] == ["booking_confirmed"]
    assert set(res[0]) == {"id", "kind", "params", "read_at", "created_at"} and res[0]["read_at"] is None
    assert as_user(farmer).post("/api/notifications/read-all/").json() == {"ok": True}
    assert as_user(farmer).get("/api/notifications/").json()["results"][0]["read_at"] is not None
    assert as_user(owner).get("/api/notifications/").json()["results"][0]["read_at"] is None  # per user


def test_notifications_latest_50(farmer):
    for i in range(55):
        Notification.objects.create(user=farmer, kind="booking_confirmed", params={"i": i})
    res = as_user(farmer).get("/api/notifications/").json()["results"]
    assert len(res) == 50 and res[0]["params"]["i"] == 54
