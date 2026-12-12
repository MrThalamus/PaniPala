import pytest

from apps.accounts.models import User
from apps.core.exceptions import DomainError

pytestmark = pytest.mark.django_db


def test_create_farmer_normalizes_and_has_unusable_password():
    u = User.objects.create_user("019-1200-0002", role="farmer", name="Karim")
    assert u.phone == "8801912000002"
    assert u.is_banglalink is True
    assert u.is_staff is False and u.is_superuser is False
    assert u.has_usable_password() is False
    assert u.language == "bn"
    assert u.otp_verified_at is None


def test_owner_password_ignored():
    u = User.objects.create_user("01712000006", role="owner", name="Habib", password="secret-123")
    assert u.is_banglalink is False
    assert u.has_usable_password() is False


def test_create_superuser_is_admin():
    u = User.objects.create_superuser("01900000000", password="secret-123")
    assert (u.phone, u.role, u.is_staff, u.is_superuser) == ("8801900000000", "admin", True, True)
    assert u.check_password("secret-123")


@pytest.mark.parametrize("typed", ["01896229708", "+8801896229708", "8801896229708", "018-9622-9708"])
def test_admin_login_accepts_any_phone_format(client, typed):
    User.objects.create_superuser("01896229708", password="secret-123")
    res = client.post("/admin/login/?next=/admin/", {"username": typed, "password": "secret-123"})
    assert res.status_code == 302 and res.url == "/admin/"


def test_admin_login_wrong_password_fails(client):
    User.objects.create_superuser("01896229708", password="secret-123")
    res = client.post("/admin/login/?next=/admin/", {"username": "01896229708", "password": "nope"})
    assert res.status_code == 200  # form re-rendered with an error


def test_is_staff_follows_role():
    u = User.objects.create_user("01412000003", role="farmer", name="Salma")
    u.is_staff = True
    u.save()
    u.refresh_from_db()
    assert u.is_staff is False


def test_invalid_phone_rejected():
    with pytest.raises(DomainError):
        User.objects.create_user("12345", role="farmer")


def test_phone_unique():
    from django.db import IntegrityError, transaction

    User.objects.create_user("01912000002", role="farmer")
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_user("+8801912000002", role="owner")
