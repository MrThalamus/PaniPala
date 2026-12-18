import pytest

from apps.applink.models import SmsMessage
from apps.notifications.services import send_sms

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("method,url", [
    ("get", "/api/dev/sms/"), ("post", "/api/dev/sms/inbound/"),
    ("post", "/api/dev/subscription/notify/"), ("post", "/api/dev/run-jobs/"),
])
def test_dev_tools_disabled_404(client, settings, method, url):
    settings.DEV_TOOLS_ENABLED = False
    res = getattr(client, method)(url)
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "not_found"


def test_dev_sms_list_and_filter(client, farmer, make_farmer):
    salma = make_farmer("01412000003", "Salma")
    send_sms(farmer, "to karim")
    send_sms(salma, "to salma")
    res = client.get("/api/dev/sms/")
    assert res.status_code == 200
    rows = res.json()["results"]
    assert [r["body"] for r in rows] == ["to salma", "to karim"]  # newest first
    assert set(rows[0]) == {"id", "direction", "phone", "body", "status", "delivery_status", "kind", "mode",
                            "error", "retries", "user_name", "created_at"}
    assert rows[0]["created_at"].endswith("+06:00")
    filtered = client.get("/api/dev/sms/", {"phone": "01412000003"}).json()["results"]
    assert [r["body"] for r in filtered] == ["to salma"]
    partial = client.get("/api/dev/sms/", {"phone": "2000002"}).json()["results"]
    assert [r["body"] for r in partial] == ["to karim"]


def test_dev_inbound_runs_webhook_handler(client, farmer):
    res = client.post("/api/dev/sms/inbound/", {"phone": "01912000002", "message": "PANI HELP"},
                      content_type="application/json")
    assert res.status_code == 200 and res.json()["reply"].startswith("PaniPala: PANI SLOT")  # farmer help
    assert SmsMessage.objects.filter(direction="in", body="PANI HELP").exists()
    assert SmsMessage.objects.filter(direction="out", kind="sms_reply").exists()


def test_dev_inbound_validation(client):
    res = client.post("/api/dev/sms/inbound/", {"phone": "01912000002", "message": " "},
                      content_type="application/json")
    assert res.status_code == 400 and res.json()["error"]["fields"] == {"message": ["required"]}
    res = client.post("/api/dev/sms/inbound/", {"phone": "123", "message": "x"}, content_type="application/json")
    assert res.json()["error"]["code"] == "invalid_phone"


def test_dev_subscription_notify(client, owner):
    res = client.post("/api/dev/subscription/notify/", {"phone": "01912000001", "status": "UNREGISTERED"},
                      content_type="application/json")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "UNREGISTERED" and body["price_taka"] == 50
    assert set(body) == {"status", "frequency", "last_charged_date", "last_charged_amount", "last_notified_at",
                         "price_taka"}


def test_dev_subscription_notify_not_owner(client, farmer):
    res = client.post("/api/dev/subscription/notify/", {"phone": "01912000002", "status": "REGISTERED"},
                      content_type="application/json")
    assert res.status_code == 404


def test_dev_run_jobs(client):
    res = client.post("/api/dev/run-jobs/")
    assert res.status_code == 200
    assert res.json() == {"send_next_turn_alerts": 0, "enforce_pause_limit": 0, "send_overrun_alerts": 0,
                          "bill_reminders": 0, "auto_accept_bills": 0, "retry_failed_sms": 0,
                          "issue_season_installments": 0, "close_finished_agreements": 0}  # + BIGHA_MODE jobs
