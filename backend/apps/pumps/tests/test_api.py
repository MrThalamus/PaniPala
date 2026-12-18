"""Pumps, slots and plots API (Phase 4)."""

from datetime import date

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.bookings.state import transition
from apps.core.models import AuditLog
from apps.pumps.models import Plot, Pump
from apps.subscriptions.models import Subscription
from conftest import dhaka

pytestmark = pytest.mark.django_db

PUMP = {
    "name": "Rahim Mia pump", "village": "Sherpur", "upazila": "Sherpur", "district": "Bogura",
    "power_source": "electric", "hourly_rate": 100, "slot_minutes": 120, "open_time": "06:00",
    "close_time": "18:00", "season_start": "2026-12-01", "season_end": "2027-05-31",
}


def as_user(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def admin_user(db):
    return User.objects.create_superuser("01900000000", password="x-secret-123")


# --- pumps -------------------------------------------------------------------------------------

def test_owner_creates_pump(owner):
    res = as_user(owner).post("/api/pumps/", PUMP, format="json")
    assert res.status_code == 201, res.json()
    body = res.json()
    assert body["slot_count"] == 6 and body["open_time"] == "06:00" and body["close_time"] == "18:00"
    assert body["owner"] == {"id": owner.id, "name": "Rahim Mia", "phone": "8801912000001"}
    assert body["plan_active"] is True and body["is_active"] is True
    assert set(body) == {"id", "name", "village", "upazila", "district", "power_source", "hourly_rate",
                         "slot_minutes", "open_time", "close_time", "season_start", "season_end", "is_active",
                         "slot_count", "owner", "plan_active",
                         # + BIGHA_MODE 5
                         "billing_mode", "bigha_rate", "installments", "billing_mode_locked"}
    assert AuditLog.objects.filter(action="pump.create", object_id=str(body["id"])).exists()


def test_defaults_for_times_and_slot_length(owner):
    data = {k: v for k, v in PUMP.items() if k not in ("open_time", "close_time", "slot_minutes")}
    body = as_user(owner).post("/api/pumps/", data, format="json").json()
    assert (body["open_time"], body["close_time"], body["slot_minutes"], body["slot_count"]) == ("06:00", "18:00", 120, 6)


@pytest.mark.parametrize("changes,field,code", [
    ({"close_time": "06:00"}, "close_time", "after_open"),
    ({"close_time": "05:00"}, "close_time", "after_open"),
    ({"close_time": "07:00"}, "close_time", "too_short_for_slot"),
    ({"season_end": "2026-11-30"}, "season_end", "before_start"),
    ({"hourly_rate": 0}, "hourly_rate", "min_value"),
    ({"hourly_rate": 2001}, "hourly_rate", "max_value"),
    ({"slot_minutes": 100}, "slot_minutes", "invalid_choice"),
    ({"power_source": "solar"}, "power_source", "invalid_choice"),
    ({"name": ""}, "name", "blank"),
    ({"open_time": "6am"}, "open_time", "invalid"),
])
def test_pump_validation(owner, changes, field, code):
    res = as_user(owner).post("/api/pumps/", {**PUMP, **changes}, format="json")
    assert res.status_code == 400
    err = res.json()["error"]
    assert err["code"] == "validation_error" and err["fields"][field] == [code]


def test_missing_required_fields(owner):
    res = as_user(owner).post("/api/pumps/", {}, format="json")
    fields = res.json()["error"]["fields"]
    for f in ("name", "village", "upazila", "power_source", "hourly_rate", "season_start", "season_end"):
        assert fields[f] == ["required"], f


def test_district_may_be_blank(owner):
    assert as_user(owner).post("/api/pumps/", {**PUMP, "district": ""}, format="json").status_code == 201


def test_farmer_cannot_create_pump(farmer):
    res = as_user(farmer).post("/api/pumps/", PUMP, format="json")
    assert res.status_code == 403


def test_patch_rate_only_changes_rate(owner, pump, farmer, plot, clock):
    b = transition(None, "create", farmer, pump=pump, plot=plot, date=date(2027, 2, 6), slot_no=1)
    b = transition(b, "confirm", owner)
    res = as_user(owner).patch(f"/api/pumps/{pump.id}/", {"hourly_rate": 150}, format="json")
    assert res.status_code == 200 and res.json()["hourly_rate"] == 150
    b.refresh_from_db()
    assert b.locked_rate == 100  # R3
    assert AuditLog.objects.filter(action="pump.update").count() == 1


def test_patch_validates_against_existing_values(owner, pump):
    res = as_user(owner).patch(f"/api/pumps/{pump.id}/", {"close_time": "07:00"}, format="json")
    assert res.json()["error"]["fields"] == {"close_time": ["too_short_for_slot"]}
    res = as_user(owner).patch(f"/api/pumps/{pump.id}/", {"slot_minutes": 60, "close_time": "07:00"}, format="json")
    assert res.status_code == 200 and res.json()["slot_count"] == 1


def test_other_owner_gets_404(pump, make_owner):
    other = make_owner("01912000009", "Other")
    c = as_user(other)
    assert c.get(f"/api/pumps/{pump.id}/").status_code == 404
    assert c.patch(f"/api/pumps/{pump.id}/", {"hourly_rate": 1}, format="json").status_code == 404
    assert c.get(f"/api/pumps/{pump.id}/slots/").status_code == 404


def test_farmer_reads_but_cannot_patch(farmer, pump):
    c = as_user(farmer)
    assert c.get(f"/api/pumps/{pump.id}/").status_code == 200
    assert c.patch(f"/api/pumps/{pump.id}/", {"hourly_rate": 1}, format="json").status_code == 403


def test_list_scoping(owner, pump, make_owner, farmer, admin_user):
    other = make_owner("01912000009", "Other")
    hidden = Pump.objects.create(owner=other, name="Closed pump", village="X", upazila="Y", power_source="diesel",
                                 hourly_rate=80, season_start=date(2026, 12, 1), season_end=date(2027, 5, 31),
                                 is_active=False)
    names = lambda u: {p["name"] for p in as_user(u).get("/api/pumps/").json()["results"]}  # noqa: E731
    assert names(owner) == {pump.name}
    assert names(other) == {"Closed pump"}
    assert names(farmer) == {pump.name}  # inactive pumps hidden from farmers
    assert names(admin_user) == {pump.name, "Closed pump"}
    assert as_user(farmer).get(f"/api/pumps/{hidden.id}/").status_code == 404


def test_search(farmer, pump):
    c = as_user(farmer)
    assert len(c.get("/api/pumps/", {"q": "sherp"}).json()["results"]) == 1
    assert len(c.get("/api/pumps/", {"q": "রহিম"}).json()["results"]) == 1
    assert c.get("/api/pumps/", {"q": "nothing"}).json()["results"] == []


def test_plan_active_flag(farmer, owner, pump, settings):
    settings.SUBSCRIPTION_REQUIRED = True
    Subscription.objects.filter(owner=owner).update(status="UNREGISTERED")
    assert as_user(farmer).get(f"/api/pumps/{pump.id}/").json()["plan_active"] is False
    settings.SUBSCRIPTION_REQUIRED = False
    assert as_user(farmer).get(f"/api/pumps/{pump.id}/").json()["plan_active"] is True


def test_unauthenticated(pump):
    assert APIClient().get("/api/pumps/").status_code == 401


# --- slots -------------------------------------------------------------------------------------------

def test_slots_states(clock, owner, farmer, pump, plot, make_farmer, make_plot):
    # clock: 2027-02-05 10:00 Dhaka
    salma = make_farmer("01412000003", "Salma")
    transition(None, "create", farmer, pump=pump, plot=plot, date=date(2027, 2, 6), slot_no=1)
    transition(None, "create", salma, pump=pump, plot=make_plot(salma, pump), date=date(2027, 2, 6), slot_no=3)

    res = as_user(farmer).get(f"/api/pumps/{pump.id}/slots/", {"date": "2027-02-06"})
    assert res.status_code == 200
    body = res.json()
    assert body["date"] == "2027-02-06" and len(body["slots"]) == 6
    assert body["slots"][0] == {"slot_no": 1, "start": "06:00", "end": "08:00", "state": "mine"}
    assert [s["state"] for s in body["slots"]] == ["mine", "free", "taken", "free", "free", "free"]
    assert body["slots"][5] == {"slot_no": 6, "start": "16:00", "end": "18:00", "state": "free"}

    owner_view = as_user(owner).get(f"/api/pumps/{pump.id}/slots/", {"date": "2027-02-06"}).json()
    assert [s["state"] for s in owner_view["slots"]] == ["taken", "free", "taken", "free", "free", "free"]


def test_slots_past_today_and_default_date(clock, farmer, pump):
    body = as_user(farmer).get(f"/api/pumps/{pump.id}/slots/").json()  # today = 2027-02-05, 10:00
    assert body["date"] == "2027-02-05"
    # slot 3 starts exactly at 10:00 -> past (slot_start <= now)
    assert [s["state"] for s in body["slots"]] == ["past", "past", "past", "free", "free", "free"]


def test_slots_closed_out_of_season(clock, farmer, pump):
    body = as_user(farmer).get(f"/api/pumps/{pump.id}/slots/", {"date": "2027-06-01"}).json()
    assert {s["state"] for s in body["slots"]} == {"closed"}


def test_cancelled_booking_frees_slot(clock, farmer, pump, plot):
    b = transition(None, "create", farmer, pump=pump, plot=plot, date=date(2027, 2, 6), slot_no=2)
    transition(b, "cancel", farmer)
    body = as_user(farmer).get(f"/api/pumps/{pump.id}/slots/", {"date": "2027-02-06"}).json()
    assert body["slots"][1]["state"] == "free"


def test_slots_bad_date(farmer, pump):
    res = as_user(farmer).get(f"/api/pumps/{pump.id}/slots/", {"date": "06-02-2027"})
    assert res.status_code == 400 and res.json()["error"]["fields"] == {"date": ["invalid"]}


def test_admin_cannot_use_slots(admin_user, pump):
    assert as_user(admin_user).get(f"/api/pumps/{pump.id}/slots/").status_code == 403


def test_slots_after_close_time(farmer, pump):
    pump.slot_minutes = 90
    pump.save()
    with __import__("time_machine").travel(dhaka(2027, 2, 6, 5, 0), tick=False):
        body = as_user(farmer).get(f"/api/pumps/{pump.id}/slots/").json()
    assert len(body["slots"]) == 8
    assert body["slots"][-1]["start"] == "16:30" and body["slots"][-1]["end"] == "18:00"


# --- plots -----------------------------------------------------------------------------------------------

def test_plots_crud_and_default_rule(farmer, pump):
    c = as_user(farmer)
    first = c.post("/api/plots/", {"name": "উত্তর জমি", "area_decimal": 66, "pump_id": pump.id}, format="json")
    assert first.status_code == 201
    p1 = first.json()
    assert p1 == {"id": p1["id"], "name": "উত্তর জমি", "area_decimal": 66, "pump_id": pump.id,
                  "pump_name": pump.name, "is_default": True, "number": 1}
    p2 = c.post("/api/plots/", {"name": "দক্ষিণ জমি", "area_decimal": 50, "pump_id": pump.id}, format="json").json()
    assert p2["is_default"] is False and p2["number"] == 2

    c.patch(f"/api/plots/{p2['id']}/", {"is_default": True}, format="json")
    rows = c.get("/api/plots/").json()["results"]
    assert [(r["number"], r["is_default"]) for r in rows] == [(1, False), (2, True)]

    # unsetting the only default is ignored: exactly one default
    c.patch(f"/api/plots/{p2['id']}/", {"is_default": False}, format="json")
    assert Plot.objects.filter(farmer=farmer, is_default=True).count() == 1

    assert c.delete(f"/api/plots/{p2['id']}/").status_code == 204
    assert Plot.objects.get(pk=p1["id"]).is_default is True  # default moved to the remaining plot


def test_new_default_on_create(farmer, pump):
    c = as_user(farmer)
    c.post("/api/plots/", {"name": "A", "area_decimal": 10}, format="json")
    b = c.post("/api/plots/", {"name": "B", "area_decimal": 10, "is_default": True}, format="json").json()
    assert b["is_default"] is True
    assert Plot.objects.filter(farmer=farmer, is_default=True).count() == 1


def test_plot_without_pump(farmer):
    p = as_user(farmer).post("/api/plots/", {"name": "A", "area_decimal": 33}, format="json").json()
    assert p["pump_id"] is None and p["pump_name"] is None


@pytest.mark.parametrize("body,field,code", [
    ({"name": "A", "area_decimal": 0}, "area_decimal", "min_value"),
    ({"name": "", "area_decimal": 10}, "name", "blank"),
    ({"name": "A", "area_decimal": 10, "pump_id": 99999}, "pump_id", "does_not_exist"),
])
def test_plot_validation(farmer, body, field, code):
    res = as_user(farmer).post("/api/plots/", body, format="json")
    assert res.status_code == 400 and res.json()["error"]["fields"][field] == [code]


def test_plot_with_inactive_pump_rejected(farmer, pump):
    pump.is_active = False
    pump.save()
    res = as_user(farmer).post("/api/plots/", {"name": "A", "area_decimal": 10, "pump_id": pump.id}, format="json")
    assert res.json()["error"]["fields"]["pump_id"] == ["does_not_exist"]


def test_plot_in_use(clock, farmer, pump, plot):
    transition(None, "create", farmer, pump=pump, plot=plot, date=date(2027, 2, 6), slot_no=1)
    res = as_user(farmer).delete(f"/api/plots/{plot.id}/")
    assert res.status_code == 409 and res.json()["error"]["code"] == "plot_in_use"


def test_plot_scoping(farmer, make_farmer, plot, owner):
    other = make_farmer("01412000003", "Salma")
    assert as_user(other).patch(f"/api/plots/{plot.id}/", {"name": "x"}, format="json").status_code == 404
    assert as_user(other).delete(f"/api/plots/{plot.id}/").status_code == 404
    assert as_user(other).get("/api/plots/").json()["results"] == []
    assert as_user(owner).get("/api/plots/").status_code == 403
