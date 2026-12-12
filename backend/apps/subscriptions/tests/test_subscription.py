"""Owner Plan via Applink Subscription (Phase 10)."""

from datetime import date
from unittest.mock import MagicMock, patch

import pytest
from rest_framework.test import APIClient

from apps.applink.models import ApplinkCallLog
from apps.bookings.state import transition
from apps.core.models import AuditLog
from apps.notifications.models import Notification
from apps.subscriptions.models import Subscription
from conftest import dhaka

pytestmark = pytest.mark.django_db

SECRET = "sub-secret"


def as_user(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture(autouse=True)
def plan_settings(settings):
    settings.APPLINK_MODE = "mock"
    settings.SUBSCRIPTION_REQUIRED = True
    settings.MOCK_SUBSCRIPTION_AUTO_CONFIRM = True
    settings.APPLINK_WEBHOOK_SECRET = SECRET
    settings.APPLINK_ALLOWED_IPS = []
    settings.OWNER_PLAN_PRICE_TAKA = 50
    settings.DEV_TOOLS_ENABLED = True


@pytest.fixture
def new_owner(make_owner):
    return make_owner("01912000007", "New Owner", plan="UNREGISTERED")


def book(farmer, pump, plot, slot=1):
    return as_user(farmer).post("/api/bookings/", {"pump_id": pump.id, "plot_id": plot.id, "date": "2027-02-06",
                                                   "slot_no": slot}, format="json")


def test_get_shape(new_owner):
    body = as_user(new_owner).get("/api/subscription/").json()
    assert body == {"status": "UNREGISTERED", "frequency": "", "last_charged_date": "", "last_charged_amount": "",
                    "last_notified_at": None, "price_taka": 50}


def test_subscribe_auto_confirm_then_farmers_can_book(clock, new_owner, farmer, make_plot):
    from apps.pumps.models import Pump

    pump = Pump.objects.create(owner=new_owner, name="New pump", village="V", upazila="U", power_source="electric",
                               hourly_rate=100, season_start=date(2026, 12, 1), season_end=date(2027, 5, 31))
    plot = make_plot(farmer, pump)
    res = book(farmer, pump, plot)
    assert res.status_code == 403 and res.json()["error"]["code"] == "plan_inactive"

    res = as_user(new_owner).post("/api/subscription/subscribe/")
    assert res.status_code == 200 and res.json()["status"] == "REGISTERED" and res.json()["frequency"] == "monthly"
    assert ApplinkCallLog.objects.filter(endpoint="/subscription/send", direction="outbound").exists()
    callback = ApplinkCallLog.objects.get(direction="inbound")
    assert callback.request_json["status"] == "REGISTERED"
    assert {"subscription.notify", "subscription.subscribe"} <= set(AuditLog.objects.values_list("action", flat=True))
    note = Notification.objects.get(user=new_owner, kind="plan_status")
    assert note.params == {"status": "REGISTERED"}

    assert as_user(farmer).get(f"/api/pumps/{pump.id}/").json()["plan_active"] is True
    assert book(farmer, pump, plot).status_code == 201


def test_subscribe_pending_until_notify(new_owner, settings):
    settings.MOCK_SUBSCRIPTION_AUTO_CONFIRM = False
    res = as_user(new_owner).post("/api/subscription/subscribe/")
    assert res.json()["status"] == "PENDING"
    assert Notification.objects.get(user=new_owner, kind="plan_status").params == {"status": "PENDING"}
    c = APIClient()
    res = c.post(f"/api/applink/subscription/notify/?token={SECRET}",
                 {"subscriberId": "tel:8801912000007", "status": "REGISTERED", "frequency": "monthly",
                  "password": "secret-x"}, format="json")
    assert res.json()["statusCode"] == "S1000"
    sub = Subscription.objects.get(owner=new_owner)
    assert sub.status == "REGISTERED" and sub.last_notified_at and sub.last_payload["password"] == "***"


def test_subscribe_when_already_registered_is_noop(owner):
    res = as_user(owner).post("/api/subscription/subscribe/")
    assert res.json()["status"] == "REGISTERED"
    assert not ApplinkCallLog.objects.exists()


def test_unsubscribe_makes_pump_read_only_but_bills_visible(clock, owner, farmer, pump, plot):
    b = transition(None, "create", farmer, pump=pump, plot=plot, date=date(2027, 2, 6), slot_no=1)
    b = transition(b, "confirm", owner)
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    b = transition(b, "start", owner)
    clock.move_to(dhaka(2027, 2, 6, 7, 0))
    transition(b, "stop", owner)

    res = as_user(owner).post("/api/subscription/unsubscribe/")
    assert res.json()["status"] == "UNREGISTERED"
    assert as_user(farmer).get(f"/api/pumps/{pump.id}/").json()["plan_active"] is False
    res = book(farmer, pump, plot, slot=3)
    assert res.status_code == 403 and res.json()["error"]["code"] == "plan_inactive"
    assert as_user(farmer).get("/api/bills/").status_code == 200
    assert len(as_user(farmer).get("/api/bills/").json()["results"]) == 1
    assert as_user(farmer).get("/api/ledger/").json()["rows"][0]["pending_taka"] == 100


def test_unsubscribe_when_already_unregistered_is_noop(new_owner):
    assert as_user(new_owner).post("/api/subscription/unsubscribe/").json()["status"] == "UNREGISTERED"
    assert not ApplinkCallLog.objects.exists()


def test_running_turn_can_stop_after_plan_lapses(clock, owner, farmer, pump, plot):
    b = transition(None, "create", farmer, pump=pump, plot=plot, date=date(2027, 2, 6), slot_no=1)
    b = transition(b, "confirm", owner)
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    transition(b, "start", owner)
    # Applink tells us the plan ended while the turn runs
    APIClient().post(f"/api/applink/subscription/notify/?token={SECRET}",
                     {"subscriberId": "tel:8801912000001", "status": "UNREGISTERED"}, format="json")
    assert Subscription.objects.get(owner=owner).status == "UNREGISTERED"
    c = as_user(owner)
    clock.move_to(dhaka(2027, 2, 6, 6, 30))
    assert c.post(f"/api/bookings/{b.id}/events/", {"type": "pause", "reason": "power_cut"}, format="json").status_code == 200
    clock.move_to(dhaka(2027, 2, 6, 6, 40))
    assert c.post(f"/api/bookings/{b.id}/events/", {"type": "resume"}, format="json").status_code == 200
    clock.move_to(dhaka(2027, 2, 6, 7, 0))
    res = c.post(f"/api/bookings/{b.id}/events/", {"type": "stop"}, format="json")
    assert res.status_code == 200 and res.json()["status"] == "stopped"


def test_notify_unregistered_blocks_confirm(clock, owner, farmer, pump, plot):
    res = book(farmer, pump, plot)
    APIClient().post(f"/api/applink/subscription/notify/?token={SECRET}",
                     {"subscriberId": "tel:8801912000001", "status": "UNREGISTERED"}, format="json")
    res = as_user(owner).post(f"/api/bookings/{res.json()['id']}/confirm/")
    assert res.status_code == 403 and res.json()["error"]["code"] == "plan_inactive"


def test_notify_unknown_phone_logged_and_ignored(farmer):
    res = APIClient().post(f"/api/applink/subscription/notify/?token={SECRET}",
                           {"subscriberId": "tel:8801912000002", "status": "REGISTERED"}, format="json")
    assert res.status_code == 200
    assert not Subscription.objects.filter(owner=farmer).exists()
    assert ApplinkCallLog.objects.filter(direction="inbound").count() == 1


def test_notify_requires_token(owner):
    res = APIClient().post("/api/applink/subscription/notify/?token=wrong",
                           {"subscriberId": "tel:8801912000001", "status": "UNREGISTERED"}, format="json")
    assert res.status_code == 403
    assert Subscription.objects.get(owner=owner).status == "REGISTERED"


def test_dev_simulator_notify(owner):
    res = APIClient().post("/api/dev/subscription/notify/", {"phone": "01912000001", "status": "UNREGISTERED"},
                           format="json")
    assert res.json()["status"] == "UNREGISTERED"


def test_refresh_reads_charging_info(owner):
    res = as_user(owner).post("/api/subscription/refresh/").json()
    assert res["status"] == "REGISTERED" and res["last_charged_amount"] == "50" and res["last_charged_date"]
    assert AuditLog.objects.filter(action="subscription.refresh").exists()
    assert ApplinkCallLog.objects.filter(endpoint="/subscription/getSubscriberChargingInfo").exists()


def test_applink_unavailable(new_owner):
    from apps.applink.base import ApplinkUnavailable
    from apps.applink.mock import MockApplinkClient

    with patch.object(MockApplinkClient, "subscription_send", side_effect=ApplinkUnavailable("down")):
        res = as_user(new_owner).post("/api/subscription/subscribe/")
    assert res.status_code == 503 and res.json()["error"]["code"] == "applink_unavailable"
    assert Subscription.objects.get(owner=new_owner).status == "UNREGISTERED"


def test_live_mode_registered_response(new_owner, settings):
    settings.APPLINK_MODE = "live"
    resp = MagicMock(status_code=200)
    resp.json.return_value = {"statusCode": "S1000", "subscriptionStatus": "REGISTERED"}
    with patch("requests.post", return_value=resp):
        res = as_user(new_owner).post("/api/subscription/subscribe/")
    assert res.json()["status"] == "REGISTERED"


def test_owner_only(farmer):
    for url, method in [("/api/subscription/", "get"), ("/api/subscription/subscribe/", "post")]:
        assert getattr(as_user(farmer), method)(url).status_code == 403


def test_admin_stats_base_size(owner, make_owner):
    from apps.accounts.models import User

    make_owner("01912000008", "Other", plan="UNREGISTERED")
    admin = User.objects.create_superuser("01900000000", password="x-secret-123")
    assert as_user(admin).get("/api/admin/stats/").json()["applink_base_size"] == 1
