import pytest
from django.contrib import admin
from django.urls import reverse

from apps.accounts.models import User

pytestmark = pytest.mark.django_db

EXPECTED_MODELS = {
    "accounts.user", "accounts.otprequest", "pumps.pump", "pumps.plot", "bookings.booking",
    "bookings.turnevent", "billing.bill", "billing.payment", "notifications.notification",
    "subscriptions.subscription", "applink.smsmessage", "applink.applinkcalllog", "core.auditlog",
}
READ_ONLY = {"bookings.turnevent", "core.auditlog", "applink.applinkcalllog"}


@pytest.fixture
def admin_client_phone(client):
    user = User.objects.create_superuser("01900000000", password="secret-123")
    client.force_login(user)
    return client


def test_every_model_registered():
    registered = {m._meta.label_lower for m in admin.site._registry}
    assert EXPECTED_MODELS <= registered


@pytest.mark.parametrize("label", sorted(EXPECTED_MODELS))
def test_changelist_loads(admin_client_phone, label):
    app, model = label.split(".")
    res = admin_client_phone.get(reverse(f"admin:{app}_{model}_changelist"))
    assert res.status_code == 200


@pytest.mark.parametrize("label", sorted(READ_ONLY))
def test_read_only_models_cannot_be_added(admin_client_phone, label):
    app, model = label.split(".")
    res = admin_client_phone.get(reverse(f"admin:{app}_{model}_add"))
    assert res.status_code == 403
