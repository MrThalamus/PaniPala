"""OTP login, registration, refresh, admin login, /me and role permissions (Phase 3)."""

from datetime import timedelta

import pytest
import time_machine
from django.core import signing
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory, force_authenticate

from apps.accounts.models import OtpRequest, User
from apps.applink.models import SmsMessage
from apps.core.permissions import IsAdminRole, IsFarmer, IsOwner
from apps.subscriptions.models import Subscription
from conftest import dhaka

pytestmark = pytest.mark.django_db

T0 = dhaka(2026, 12, 12, 10, 0)


@pytest.fixture(autouse=True)
def mock_mode(settings):
    settings.APPLINK_MODE = "mock"


@pytest.fixture
def clock():
    with time_machine.travel(T0, tick=False) as t:
        yield t


def post(api_client, url, body, **extra):
    return api_client.post(f"/api/{url}", body, format="json", **extra)


def request_code(api_client, phone="01912000002"):
    res = post(api_client, "auth/otp/request/", {"phone": phone})
    assert res.status_code == 200, res.json()
    return res.json()


def login(api_client, phone="01912000002", code="123456"):
    req = request_code(api_client, phone)
    return post(api_client, "auth/otp/verify/", {"request_id": req["request_id"], "code": code})


def signup(api_client, phone, role, name="Test", language="bn"):
    res = login(api_client, phone)
    assert res.json()["is_new"] is True
    return post(api_client, "auth/register/", {"signup_token": res.json()["signup_token"], "role": role,
                                               "name": name, "language": language})


# --- OTP request ----------------------------------------------------------------------------

def test_otp_request_banglalink(api_client, clock):
    body = request_code(api_client, "019 1200 0002")
    assert body["expires_in"] == 300 and body["is_banglalink"] is True and body["warning"] is None
    otp = OtpRequest.objects.get()
    assert otp.phone == "8801912000002" and otp.reference_no.startswith("MOCK-")
    assert otp.expires_at == T0 + timedelta(minutes=5)
    assert otp.ip == "127.0.0.1"
    assert SmsMessage.objects.filter(kind="otp", phone="8801912000002", body="PaniPala OTP: 123456").exists()


def test_otp_request_non_banglalink_warns(api_client, clock):
    body = request_code(api_client, "01712000006")
    assert body["is_banglalink"] is False and body["warning"] == "non_banglalink"


def test_otp_request_invalid_phone(api_client):
    res = post(api_client, "auth/otp/request/", {"phone": "12345"})
    assert res.status_code == 400 and res.json()["error"]["code"] == "invalid_phone"


def test_rate_limit_60_seconds(api_client, clock):
    request_code(api_client)
    res = post(api_client, "auth/otp/request/", {"phone": "01912000002"})
    assert res.status_code == 429
    err = res.json()["error"]
    assert err["code"] == "rate_limited" and err["fields"]["retry_after"] == 60
    clock.shift(timedelta(seconds=45))
    assert post(api_client, "auth/otp/request/", {"phone": "01912000002"}).json()["error"]["fields"][
        "retry_after"] == 15
    clock.shift(timedelta(seconds=15))
    assert post(api_client, "auth/otp/request/", {"phone": "01912000002"}).status_code == 200


def test_rate_limit_5_per_hour(api_client, clock):
    for _ in range(5):
        request_code(api_client)
        clock.shift(timedelta(seconds=61))
    res = post(api_client, "auth/otp/request/", {"phone": "01912000002"})
    assert res.status_code == 429
    clock.shift(timedelta(hours=1))
    assert post(api_client, "auth/otp/request/", {"phone": "01912000002"}).status_code == 200


def test_rate_limit_20_per_ip(api_client, clock):
    for i in range(20):
        request_code(api_client, f"019120001{i:02d}")
    res = post(api_client, "auth/otp/request/", {"phone": "01912000199"})
    assert res.status_code == 429
    other_ip = post(api_client, "auth/otp/request/", {"phone": "01912000199"}, REMOTE_ADDR="10.1.1.1")
    assert other_ip.status_code == 200


# --- OTP verify ----------------------------------------------------------------------------------

def test_new_user_gets_signup_token(api_client, clock):
    res = login(api_client)
    assert res.status_code == 200
    body = res.json()
    assert body["is_new"] is True and set(body) == {"is_new", "signup_token"}
    otp = OtpRequest.objects.get()
    assert otp.verified_at == T0 and otp.attempts == 1 and otp.applink_subscription_status == "INITIAL"


def test_wrong_code(api_client, clock):
    res = login(api_client, code="000000")
    assert res.status_code == 400 and res.json()["error"]["code"] == "otp_invalid"


def test_non_digit_code_counts_attempt(api_client, clock):
    req = request_code(api_client)
    res = post(api_client, "auth/otp/verify/", {"request_id": req["request_id"], "code": "abc"})
    assert res.json()["error"]["code"] == "otp_invalid"
    assert OtpRequest.objects.get().attempts == 1


def test_bad_request_id(api_client):
    res = post(api_client, "auth/otp/verify/", {"request_id": "forged", "code": "123456"})
    assert res.status_code == 400 and res.json()["error"]["code"] == "otp_invalid"


def test_expired(api_client, clock):
    req = request_code(api_client)
    clock.shift(timedelta(minutes=5, seconds=1))
    res = post(api_client, "auth/otp/verify/", {"request_id": req["request_id"], "code": "123456"})
    assert res.json()["error"]["code"] == "otp_expired"


def test_too_many_attempts(api_client, clock):
    req = request_code(api_client)
    for _ in range(5):
        res = post(api_client, "auth/otp/verify/", {"request_id": req["request_id"], "code": "000000"})
        assert res.json()["error"]["code"] == "otp_invalid"
    res = post(api_client, "auth/otp/verify/", {"request_id": req["request_id"], "code": "123456"})
    assert res.json()["error"]["code"] == "otp_too_many_attempts"


def test_code_cannot_be_reused(api_client, clock):
    req = request_code(api_client)
    post(api_client, "auth/otp/verify/", {"request_id": req["request_id"], "code": "123456"})
    res = post(api_client, "auth/otp/verify/", {"request_id": req["request_id"], "code": "123456"})
    assert res.json()["error"]["code"] == "otp_invalid"


def test_applink_unavailable(api_client, clock, monkeypatch):
    from apps.applink.base import ApplinkUnavailable
    from apps.applink.mock import MockApplinkClient

    def down(self, *a):
        raise ApplinkUnavailable("timeout")

    monkeypatch.setattr(MockApplinkClient, "otp_request", down)
    res = post(api_client, "auth/otp/request/", {"phone": "01912000002"})
    assert res.status_code == 503 and res.json()["error"]["code"] == "applink_unavailable"


# --- register ----------------------------------------------------------------------------------------

def test_register_owner(api_client, clock):
    res = signup(api_client, "01912000001", "owner", "Rahim Mia", "bn")
    assert res.status_code == 201
    body = res.json()
    assert set(body) == {"access", "refresh", "user"}
    assert body["user"] == {"id": body["user"]["id"], "phone": "8801912000001", "role": "owner",
                            "name": "Rahim Mia", "language": "bn", "is_banglalink": True}
    user = User.objects.get(phone="8801912000001")
    assert user.otp_verified_at == T0 and not user.has_usable_password()
    assert Subscription.objects.get(owner=user).status == "UNREGISTERED"


def test_register_farmer_no_subscription(api_client, clock):
    res = signup(api_client, "01412000003", "farmer", "Salma", "en")
    assert res.status_code == 201 and res.json()["user"]["language"] == "en"
    assert not Subscription.objects.exists()


@pytest.mark.parametrize("payload,field", [
    ({"role": "admin", "name": "X"}, "role"),
    ({"role": "farmer", "name": "  "}, "name"),
    ({"role": "farmer", "name": "X", "language": "fr"}, "language"),
])
def test_register_validation(api_client, clock, payload, field):
    token = login(api_client).json()["signup_token"]
    res = post(api_client, "auth/register/", {"signup_token": token, "language": "bn", **payload})
    assert res.status_code == 400 and field in res.json()["error"]["fields"]


def test_register_twice_409(api_client, clock):
    token = login(api_client, "01912000001").json()["signup_token"]
    body = {"signup_token": token, "role": "owner", "name": "Rahim"}
    assert post(api_client, "auth/register/", body).status_code == 201
    res = post(api_client, "auth/register/", {**body, "role": "farmer"})
    assert res.status_code == 409 and res.json()["error"]["code"] == "phone_exists"


def test_signup_token_expires(api_client, clock):
    token = login(api_client).json()["signup_token"]
    clock.shift(timedelta(minutes=15, seconds=1))
    res = post(api_client, "auth/register/", {"signup_token": token, "role": "farmer", "name": "Karim"})
    assert res.json()["error"]["code"] == "signup_token_invalid"


def test_forged_signup_token(api_client):
    token = signing.dumps({"phone": "8801912000002", "otp_id": 1}, salt="wrong")
    res = post(api_client, "auth/register/", {"signup_token": token, "role": "farmer", "name": "Karim"})
    assert res.json()["error"]["code"] == "signup_token_invalid"


def test_existing_user_logs_in(api_client, clock, farmer):
    clock.shift(timedelta(days=1))
    res = login(api_client)
    body = res.json()
    assert body["is_new"] is False and body["user"]["role"] == "farmer"
    assert set(body) == {"is_new", "access", "refresh", "user"}
    farmer.refresh_from_db()
    assert farmer.otp_verified_at == T0 + timedelta(days=1)  # R12, updated on every login


def test_inactive_user_cannot_log_in(api_client, clock, farmer):
    farmer.is_active = False
    farmer.save()
    res = login(api_client)
    assert res.status_code == 403 and res.json()["error"]["code"] == "account_disabled"


# --- tokens, me ------------------------------------------------------------------------------------------

def test_me_and_patch(api_client, clock):
    access = signup(api_client, "01912000002", "farmer", "Karim").json()["access"]
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    assert api_client.get("/api/me/").json()["name"] == "Karim"
    res = api_client.patch("/api/me/", {"name": " Karim Mia ", "language": "en"}, format="json")
    assert res.status_code == 200 and res.json()["name"] == "Karim Mia" and res.json()["language"] == "en"
    bad = api_client.patch("/api/me/", {"language": "xx"}, format="json")
    assert bad.status_code == 400 and bad.json()["error"]["fields"] == {"language": ["invalid"]}
    role = api_client.patch("/api/me/", {"role": "owner"}, format="json")  # ignored
    assert role.json()["role"] == "farmer"


def test_me_requires_auth(api_client):
    res = api_client.get("/api/me/")
    assert res.status_code == 401 and res.json()["error"]["code"] == "not_authenticated"


def test_refresh_rotates(api_client, clock):
    tokens = signup(api_client, "01912000002", "farmer", "Karim").json()
    res = post(api_client, "auth/refresh/", {"refresh": tokens["refresh"]})
    assert res.status_code == 200
    assert set(res.json()) == {"access", "refresh"} and res.json()["refresh"] != tokens["refresh"]


@pytest.mark.parametrize("body", [{}, {"refresh": ""}, {"refresh": "garbage"}])
def test_refresh_invalid(api_client, body):
    res = post(api_client, "auth/refresh/", body)
    assert res.status_code == 401 and res.json()["error"]["code"] == "token_not_valid"


def test_refresh_refused_for_deactivated_user(api_client, clock):
    tokens = signup(api_client, "01912000002", "farmer", "Karim").json()
    User.objects.filter(phone="8801912000002").update(is_active=False)
    res = post(api_client, "auth/refresh/", {"refresh": tokens["refresh"]})
    assert res.status_code == 401
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    assert api_client.get("/api/me/").status_code == 401


def test_access_token_expires_after_30_min(api_client, clock):
    access = signup(api_client, "01912000002", "farmer", "Karim").json()["access"]
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    clock.shift(timedelta(minutes=31))
    assert api_client.get("/api/me/").status_code == 401


def test_last_seen_updated_at_most_every_5_min(api_client, clock):
    access = signup(api_client, "01912000002", "farmer", "Karim").json()["access"]
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    api_client.get("/api/me/")
    user = User.objects.get(phone="8801912000002")
    assert user.last_seen_at == T0
    clock.shift(timedelta(minutes=4))
    api_client.get("/api/me/")
    user.refresh_from_db()
    assert user.last_seen_at == T0
    clock.shift(timedelta(minutes=1))
    api_client.get("/api/me/")
    user.refresh_from_db()
    assert user.last_seen_at == T0 + timedelta(minutes=5)


# --- admin login -------------------------------------------------------------------------------------

def test_admin_login(api_client):
    User.objects.create_superuser("01896229708", password="secret-123")
    res = post(api_client, "auth/admin-login/", {"phone": "01896229708", "password": "secret-123"})
    assert res.status_code == 200 and res.json()["user"]["role"] == "admin"


@pytest.mark.parametrize("phone,password", [("01896229708", "wrong"), ("bad", "secret-123"), ("01912000002", "")])
def test_admin_login_rejected(api_client, farmer, phone, password):
    User.objects.create_superuser("01896229708", password="secret-123")
    res = post(api_client, "auth/admin-login/", {"phone": phone, "password": password})
    assert res.status_code == 401 and res.json()["error"]["code"] == "invalid_credentials"


def test_admin_login_rejects_non_admin_even_with_password(api_client):
    u = User.objects.create_user("01912000002", role="farmer", name="Karim")
    u.set_password("secret-123")  # should never happen, but must still be refused
    u.save()
    res = post(api_client, "auth/admin-login/", {"phone": "01912000002", "password": "secret-123"})
    assert res.status_code == 401


# --- role permissions ----------------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([IsOwner])
def _owner_view(request):
    return Response({"ok": True})


@api_view(["GET"])
@permission_classes([IsFarmer])
def _farmer_view(request):
    return Response({"ok": True})


@api_view(["GET"])
@permission_classes([IsAdminRole])
def _admin_view(request):
    return Response({"ok": True})


@pytest.mark.parametrize("role,view,expected", [
    ("farmer", _owner_view, 403), ("owner", _owner_view, 200), ("admin", _owner_view, 403),
    ("farmer", _farmer_view, 200), ("owner", _farmer_view, 403),
    ("admin", _admin_view, 200), ("farmer", _admin_view, 403), ("owner", _admin_view, 403),
])
def test_role_permissions(role, view, expected):
    user = User.objects.create_user("01912000002", role=role, name="U")
    req = APIRequestFactory().get("/x")
    force_authenticate(req, user=user)
    assert view(req).status_code == expected


def test_role_permission_anonymous():
    req = APIRequestFactory().get("/x")
    assert _owner_view(req).status_code == 401
