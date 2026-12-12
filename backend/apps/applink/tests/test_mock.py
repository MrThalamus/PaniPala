import pytest

from apps.applink.base import mask
from apps.applink.client import get_client
from apps.applink.live import LiveApplinkClient
from apps.applink.mock import MockApplinkClient
from apps.applink.models import ApplinkCallLog, SmsMessage
from apps.notifications.services import send_sms
from apps.subscriptions.models import Subscription

pytestmark = pytest.mark.django_db


def test_get_client_by_mode(settings):
    assert isinstance(get_client(), MockApplinkClient)
    settings.APPLINK_MODE = "live"
    assert isinstance(get_client(), LiveApplinkClient)


def test_mask_nested():
    assert mask({"password": "x", "a": [{"Password": "y", "b": 1}]}) == {"password": "***",
                                                                         "a": [{"Password": "***", "b": 1}]}


def test_send_sms_creates_out_message(farmer, no_password_leak):
    msg = send_sms(farmer, "PaniPala test", kind="test")
    msg.refresh_from_db()
    assert (msg.direction, msg.status, msg.mode, msg.delivery_status) == ("out", "sent", "mock", "DELIVERED")
    assert msg.phone == "8801912000002" and msg.user == farmer and msg.kind == "test"
    assert msg.applink_message_id.startswith("MOCK-") and msg.applink_request_id.startswith("MOCK-")
    log = ApplinkCallLog.objects.get(endpoint="/sms/send")
    assert log.direction == "outbound" and log.status_code == "S1000"
    assert log.request_json["password"] == "***"
    assert log.request_json["destinationAddresses"] == ["tel:8801912000002"]
    no_password_leak()


def test_send_sms_to_raw_phone_links_user(farmer):
    msg = send_sms("01912000002", "hi")
    assert msg.user == farmer


def test_send_sms_failure_is_saved_not_raised(farmer, monkeypatch):
    from apps.applink.base import ApplinkUnavailable

    def boom(self, phones, message):
        raise ApplinkUnavailable("timeout")

    monkeypatch.setattr(MockApplinkClient, "sms_send", boom)
    msg = send_sms(farmer, "hi")
    assert msg.pk and msg.status == "failed" and "timeout" in msg.error


def test_otp_request_writes_inbox_sms(no_password_leak):
    res = MockApplinkClient().otp_request("8801912000002")
    assert res["reference_no"].startswith("MOCK-") and res["status_code"] == "S1000"
    sms = SmsMessage.objects.get(kind="otp")
    assert sms.body == "PaniPala OTP: 123456" and sms.direction == "out"
    no_password_leak()


def test_otp_verify():
    c = MockApplinkClient()
    ok = c.otp_verify("MOCK-1", "123456")
    assert ok["ok"] is True and ok["subscription_status"] == "INITIAL"
    bad = c.otp_verify("MOCK-1", "000000")
    assert bad["ok"] is False and bad["status_code"] == "E1850"


def test_subscribe_auto_confirms_via_notify(owner):
    Subscription.objects.filter(owner=owner).update(status="UNREGISTERED")
    res = MockApplinkClient().subscription_send(owner.phone, True)
    assert res["subscription_status"] == "PENDING"
    assert Subscription.objects.get(owner=owner).status == "REGISTERED"
    assert ApplinkCallLog.objects.filter(direction="inbound").exists()


def test_subscribe_without_auto_confirm_stays(owner, settings):
    settings.MOCK_SUBSCRIPTION_AUTO_CONFIRM = False
    Subscription.objects.filter(owner=owner).update(status="UNREGISTERED")
    MockApplinkClient().subscription_send(owner.phone, True)
    assert Subscription.objects.get(owner=owner).status == "UNREGISTERED"


def test_unsubscribe(owner):
    res = MockApplinkClient().subscription_send(owner.phone, False)
    assert res["subscription_status"] == "UNREGISTERED"
    assert Subscription.objects.get(owner=owner).status == "UNREGISTERED"


def test_charging_info_and_base_size(owner, make_owner):
    other = make_owner("01412000010", "Other", plan="UNREGISTERED")
    info = MockApplinkClient().subscription_charging_info([owner.phone, other.phone])
    assert info[0]["subscription_status"] == "REGISTERED" and info[0]["last_charged_amount"] == "50"
    assert info[1]["subscription_status"] == "UNREGISTERED" and info[1]["last_charged_amount"] == ""
    assert MockApplinkClient().subscription_base_size() == 1
