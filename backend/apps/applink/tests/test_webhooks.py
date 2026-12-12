import pytest

from apps.applink.models import ApplinkCallLog, SmsMessage
from apps.subscriptions.models import Subscription

from .conftest import SECRET

pytestmark = pytest.mark.django_db

RECEIVE = "/api/applink/sms/receive/"
REPORT = "/api/applink/sms/report/"
NOTIFY = "/api/applink/subscription/notify/"

MO = {"version": "1.0", "applicationId": "APP_000375", "sourceAddress": "tel:8801912000002",
      "message": "PANI HELP", "requestId": "RQ1", "encoding": "0"}


@pytest.mark.parametrize("url", [RECEIVE, REPORT, NOTIFY])
@pytest.mark.parametrize("query", ["", "?token=wrong"])
def test_bad_token_403(post_json, url, query):
    res = post_json(url + query, MO)
    assert res.status_code == 403
    log = ApplinkCallLog.objects.get()
    assert log.direction == "inbound" and log.http_status == 403


def test_receive_stores_and_replies(post_json, farmer):
    res = post_json(f"{RECEIVE}?token={SECRET}", MO)
    assert res.status_code == 200
    assert res.json() == {"statusCode": "S1000", "statusDetail": "Success"}
    inbound = SmsMessage.objects.get(direction="in")
    assert (inbound.phone, inbound.body, inbound.status, inbound.user) == ("8801912000002", "PANI HELP",
                                                                           "received", farmer)
    reply = SmsMessage.objects.get(direction="out")
    assert reply.body.startswith("PaniPala: PANI SLOT") and reply.phone == "8801912000002"  # farmer help
    log = ApplinkCallLog.objects.get(direction="inbound")
    assert log.status_code == "S1000" and log.request_json["message"] == "PANI HELP"


def test_receive_without_trailing_slash(post_json):
    assert post_json(f"/api/applink/sms/receive?token={SECRET}", MO).status_code == 200


def test_receive_invalid_json(post_json):
    res = post_json(f"{RECEIVE}?token={SECRET}", "not json")
    assert res.status_code == 400
    assert ApplinkCallLog.objects.get().http_status == 400


def test_receive_invalid_phone(post_json):
    res = post_json(f"{RECEIVE}?token={SECRET}", {**MO, "sourceAddress": "tel:123"})
    assert res.status_code == 400 and res.json()["error"]["code"] == "invalid_phone"


def test_get_not_allowed(client):
    assert client.get(f"{RECEIVE}?token={SECRET}").status_code == 405


def test_ip_allow_list(post_json, settings):
    settings.APPLINK_ALLOWED_IPS = ["10.0.0.5"]
    assert post_json(f"{RECEIVE}?token={SECRET}", MO).status_code == 403
    ok = post_json(f"{RECEIVE}?token={SECRET}", MO, HTTP_X_FORWARDED_FOR="10.0.0.5, 172.16.0.1")
    assert ok.status_code == 200


def test_application_id_checked_in_live_mode(post_json, settings):
    settings.APPLINK_MODE = "live"
    res = post_json(f"{RECEIVE}?token={SECRET}", {**MO, "applicationId": "APP_OTHER"})
    assert res.status_code == 403
    settings.APPLINK_MODE = "mock"
    assert post_json(f"{RECEIVE}?token={SECRET}", {**MO, "applicationId": "APP_OTHER"}).status_code == 200


@pytest.mark.parametrize("key", ["requestId", "messageId"])
def test_delivery_report_updates_status(post_json, farmer, key):
    msg = SmsMessage.objects.create(direction="out", phone=farmer.phone, body="x", status="sent", mode="live",
                                    applink_request_id="REQ9", applink_message_id="MID9")
    value = "REQ9" if key == "requestId" else "MID9"
    res = post_json(f"{REPORT}?token={SECRET}", {"destinationAddress": "tel:8801912000002",
                                                 "timeStamp": "2612121030", key: value,
                                                 "deliveryStatus": "DELIVERED"})
    assert res.status_code == 200
    msg.refresh_from_db()
    assert msg.delivery_status == "DELIVERED"


def test_delivery_report_unknown_status(post_json, farmer):
    msg = SmsMessage.objects.create(direction="out", phone=farmer.phone, body="x", status="sent", mode="live",
                                    applink_message_id="MID9")
    post_json(f"{REPORT}?token={SECRET}", {"requestId": "MID9", "deliveryStatus": "WEIRD"})
    msg.refresh_from_db()
    assert msg.delivery_status == "UNKNOWN"


def test_subscription_notify(post_json, owner):
    body = {"timeStamp": "20261212103000", "version": "1.0", "applicationId": "APP_000375",
            "password": "real-pass", "subscriberId": "tel:8801912000001", "frequency": "monthly",
            "status": "UNREGISTERED"}
    res = post_json(f"{NOTIFY}?token={SECRET}", body)
    assert res.status_code == 200
    sub = Subscription.objects.get(owner=owner)
    assert (sub.status, sub.frequency) == ("UNREGISTERED", "monthly")
    assert sub.last_notified_at is not None
    assert sub.last_payload["password"] == "***"
    assert ApplinkCallLog.objects.get().request_json["password"] == "***"


def test_subscription_notify_unknown_phone_logged(post_json, farmer):
    body = {"subscriberId": "tel:8801912000002", "status": "REGISTERED"}  # a farmer, not an owner
    res = post_json(f"{NOTIFY}?token={SECRET}", body)
    assert res.status_code == 200
    assert not Subscription.objects.exists()
    assert ApplinkCallLog.objects.filter(direction="inbound").count() == 1


def test_subscription_notify_other_status_is_pending(post_json, owner):
    post_json(f"{NOTIFY}?token={SECRET}", {"subscriberId": "tel:8801912000001", "status": "TEMPORARY BLOCKED"})
    assert Subscription.objects.get(owner=owner).status == "PENDING"
