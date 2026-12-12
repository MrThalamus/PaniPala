"""Dashboards and admin panel API (Phase 8)."""

from datetime import date

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.applink.models import SmsMessage
from apps.bookings.state import transition
from apps.core.models import AuditLog
from apps.subscriptions.models import Subscription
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
def admin_user(db):
    return User.objects.create_superuser("01900000000", password="x-secret-123")


@pytest.fixture
def scenario(clock, owner, farmer, pump, plot, make_farmer, make_plot):
    """Clock 2027-02-05 10:00. Karim: a completed turn today (pending bill) + a confirmed slot later today.
    Salma: a request for tomorrow."""
    done = transition(None, "create", farmer, pump=pump, plot=plot, date=date(2027, 2, 5), slot_no=4)  # 12:00
    done = transition(done, "confirm", owner)
    nxt = transition(None, "create", farmer, pump=pump, plot=plot, date=date(2027, 2, 5), slot_no=5)  # 14:00
    nxt = transition(nxt, "confirm", owner)
    clock.move_to(dhaka(2027, 2, 5, 12, 0))
    done = transition(done, "start", owner)
    clock.move_to(dhaka(2027, 2, 5, 13, 30))
    done = transition(done, "stop", owner)
    salma = make_farmer("01412000003", "Salma")
    transition(None, "create", salma, pump=pump, plot=make_plot(salma, pump), date=date(2027, 2, 6), slot_no=1)
    return {"done": done, "next": nxt, "salma": salma}


def test_farmer_dashboard(scenario, farmer):
    body = as_user(farmer).get("/api/dashboard/farmer/").json()
    assert set(body) == {"next_booking", "live", "bills_to_answer", "ledger", "unread"}
    assert body["next_booking"]["id"] == scenario["next"].id
    assert body["live"]["status"] == "not_started" and body["live"]["queue_position"] == 0
    assert [b["amount_taka"] for b in body["bills_to_answer"]] == [150]
    assert body["ledger"][0]["pending_taka"] == 150
    assert isinstance(body["unread"], int)


def test_farmer_dashboard_empty(farmer):
    body = as_user(farmer).get("/api/dashboard/farmer/").json()
    assert body == {"next_booking": None, "live": None, "bills_to_answer": [], "ledger": [], "unread": 0}


def test_farmer_dashboard_shows_running_turn(scenario, owner, farmer, clock):
    clock.move_to(dhaka(2027, 2, 5, 14, 5))
    transition(scenario["next"], "start", owner)
    body = as_user(farmer).get("/api/dashboard/farmer/").json()
    assert body["next_booking"]["status"] == "running" and body["live"]["status"] == "running"


def test_owner_dashboard(scenario, owner, clock):
    clock.move_to(dhaka(2027, 2, 5, 14, 0))
    transition(scenario["next"], "start", owner)
    body = as_user(owner).get("/api/dashboard/owner/").json()
    assert set(body) == {"pumps", "today", "running", "requests_count", "disputes_count", "pending_bills_count",
                         "dues_total_taka", "claimed_payments_count", "subscription", "unread"}
    assert len(body["pumps"]) == 1 and [b["slot_no"] for b in body["today"]] == [4, 5]
    assert body["running"]["booking_id"] == scenario["next"].id
    assert (body["requests_count"], body["disputes_count"], body["pending_bills_count"]) == (1, 0, 1)
    assert body["dues_total_taka"] == 0 and body["claimed_payments_count"] == 0
    assert body["subscription"]["status"] == "REGISTERED" and body["subscription"]["price_taka"] == 50
    assert body["unread"] == 0  # bookings above were created directly via the state machine (no notifications)


def test_owner_dashboard_counts_dues(scenario, owner, farmer):
    as_user(farmer).post(f"/api/bills/{scenario['done'].bill.id}/accept/")
    body = as_user(owner).get("/api/dashboard/owner/").json()
    assert body["dues_total_taka"] == 150 and body["pending_bills_count"] == 0


@pytest.mark.parametrize("url", ["/api/dashboard/farmer/", "/api/dashboard/owner/"])
def test_dashboard_roles(url, owner, farmer, admin_user):
    allowed = farmer if "farmer" in url else owner
    other = owner if allowed is farmer else farmer
    assert as_user(allowed).get(url).status_code == 200
    assert as_user(other).get(url).status_code == 403
    assert as_user(admin_user).get(url).status_code == 403


# --- admin -------------------------------------------------------------------------------------------------

ADMIN_URLS = ["/api/admin/stats/", "/api/admin/users/", "/api/admin/pumps/", "/api/admin/sms/", "/api/admin/audit/"]


@pytest.mark.parametrize("url", ADMIN_URLS)
def test_admin_endpoints_admin_only(url, owner, farmer, admin_user):
    assert as_user(owner).get(url).status_code == 403
    assert as_user(farmer).get(url).status_code == 403
    assert APIClient().get(url).status_code == 401
    assert as_user(admin_user).get(url).status_code == 200


def test_admin_stats(scenario, admin_user):
    SmsMessage.objects.create(direction="in", phone="8801912000002", body="PANI HELP", status="received", mode="mock")
    body = as_user(admin_user).get("/api/admin/stats/").json()
    assert body["users"] == {"farmer": 2, "owner": 1, "admin": 1}
    assert body["pumps"] == 1 and body["bookings_today"] == 2
    assert body["bills_by_status"]["pending"] == 1 and body["bills_by_status"]["accepted"] == 0
    assert set(body["bills_by_status"]) == {"pending", "accepted", "auto_accepted", "disputed", "adjusted", "kept"}
    assert body["sms"]["received"] == 1
    assert body["subscriptions"] == {"REGISTERED": 1, "PENDING": 0, "UNREGISTERED": 0}
    assert "applink_base_size" in body


def test_admin_users_paging_filter_search(admin_user, owner):
    for i in range(55):
        User.objects.create_user(f"017130{i:05d}", role="farmer", name=f"Farmer {i}")
    c = as_user(admin_user)
    page1 = c.get("/api/admin/users/").json()
    assert page1["count"] == 57 and len(page1["results"]) == 50 and page1["next"] and page1["previous"] is None
    assert set(page1["results"][0]) == {"id", "phone", "role", "name", "language", "is_banglalink", "is_active",
                                        "date_joined"}
    page2 = c.get("/api/admin/users/", {"page": 2}).json()
    assert len(page2["results"]) == 7
    assert c.get("/api/admin/users/", {"role": "owner"}).json()["count"] == 1
    assert c.get("/api/admin/users/", {"q": "Rahim"}).json()["count"] == 1
    assert c.get("/api/admin/users/", {"q": "01912000001"}).json()["count"] == 1


def test_admin_deactivates_user_who_then_cannot_refresh(admin_user, farmer):
    from rest_framework_simplejwt.tokens import RefreshToken

    refresh = str(RefreshToken.for_user(farmer))
    res = as_user(admin_user).patch(f"/api/admin/users/{farmer.id}/", {"is_active": False}, format="json")
    assert res.status_code == 200 and res.json()["is_active"] is False
    assert AuditLog.objects.filter(action="user.deactivate", source="admin").exists()
    r = APIClient().post("/api/auth/refresh/", {"refresh": refresh}, format="json")
    assert r.status_code == 401 and r.json()["error"]["code"] == "token_not_valid"
    res = as_user(admin_user).patch(f"/api/admin/users/{farmer.id}/", {"is_active": True}, format="json")
    assert res.json()["is_active"] is True
    assert APIClient().post("/api/auth/refresh/", {"refresh": refresh}, format="json").status_code == 200


def test_admin_user_patch_validation(admin_user, farmer):
    c = as_user(admin_user)
    assert c.patch(f"/api/admin/users/{farmer.id}/", {}, format="json").json()["error"]["fields"] == {"is_active": ["required"]}
    assert c.patch("/api/admin/users/99999/", {"is_active": False}, format="json").status_code == 404
    res = c.patch(f"/api/admin/users/{admin_user.id}/", {"is_active": False}, format="json")
    assert res.status_code == 409 and res.json()["error"]["code"] == "cannot_deactivate_self"


def test_admin_lists(scenario, admin_user):
    SmsMessage.objects.create(direction="out", phone="8801412000003", body="to salma", status="sent", mode="mock")
    SmsMessage.objects.create(direction="out", phone="8801912000002", body="to karim", status="sent", mode="mock")
    c = as_user(admin_user)
    assert c.get("/api/admin/pumps/").json()["results"][0]["name"]
    sms = c.get("/api/admin/sms/", {"phone": "01412000003"}).json()
    assert [m["body"] for m in sms["results"]] == ["to salma"]
    audit = c.get("/api/admin/audit/").json()
    assert audit["count"] >= 5
    assert set(audit["results"][0]) == {"id", "created_at", "actor_name", "action", "object_type", "object_id",
                                        "before", "after", "source"}


def test_owner_dashboard_plan_status(owner):
    Subscription.objects.filter(owner=owner).update(status="UNREGISTERED")
    assert as_user(owner).get("/api/dashboard/owner/").json()["subscription"]["status"] == "UNREGISTERED"
