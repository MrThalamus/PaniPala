"""Live adapter tests: requests.post is patched (no network). Bodies must match MASTER_PROMPT 8.2."""

from unittest.mock import MagicMock, patch

import pytest
import requests

from apps.applink.base import ApplinkError, ApplinkUnavailable
from apps.applink.live import LiveApplinkClient
from apps.applink.models import ApplinkCallLog

from .conftest import PASSWORD

pytestmark = pytest.mark.django_db

BASE = "https://api.applink.com.bd"


def resp(json_body, status=200):
    r = MagicMock()
    r.status_code = status
    r.json.return_value = json_body
    return r


@pytest.fixture
def live(settings):
    settings.APPLINK_MODE = "live"
    return LiveApplinkClient()


def call_body(mock_post):
    args, kwargs = mock_post.call_args
    assert kwargs["headers"] == {"Content-Type": "application/json;charset=utf-8"}
    assert kwargs["timeout"] == 10
    return args[0], kwargs["json"]


# --- OTP ---------------------------------------------------------------------------------------

def test_otp_request_body(live, no_password_leak):
    with patch("requests.post", return_value=resp(
            {"version": "1.0", "statusCode": "S1000", "referenceNo": "REF123", "statusDetail": "Success"})) as p:
        res = live.otp_request("8801912000002")
    url, body = call_body(p)
    assert url == f"{BASE}/otp/request"
    assert set(body) == {"applicationId", "password", "subscriberId", "applicationHash", "applicationMetaData"}
    assert body["subscriberId"] == "tel:8801912000002" and body["password"] == PASSWORD
    assert set(body["applicationMetaData"]) == {"client", "device", "os", "appCode"}
    assert body["applicationMetaData"]["client"] == "WEBAPP"
    assert res == {"reference_no": "REF123", "status_code": "S1000", "raw": p.return_value.json.return_value}
    no_password_leak()


def test_otp_uses_separate_otp_app(live, settings):
    settings.APPLINK_OTP_APP_ID, settings.APPLINK_OTP_PASSWORD = "APP_OTP", "otp-pass"
    with patch("requests.post", return_value=resp({"statusCode": "S1000", "referenceNo": "R"})) as p:
        live.otp_request("8801912000002")
    assert call_body(p)[1]["applicationId"] == "APP_OTP"
    with patch("requests.post", return_value=resp({"statusCode": "S1000"})) as p:
        live.sms_send(["8801912000002"], "hi")
    assert call_body(p)[1]["applicationId"] == "APP_000375"


def test_otp_request_error_raises(live):
    with patch("requests.post", return_value=resp({"statusCode": "E1313", "statusDetail": "Bad number"})):
        with pytest.raises(ApplinkError) as e:
            live.otp_request("8801912000002")
    assert e.value.code == "E1313"


def test_otp_verify_ok(live):
    with patch("requests.post", return_value=resp({
            "version": "1.0", "statusCode": "S1000", "subscriptionStatus": "INITIAL",
            "statusDetail": "Success", "subscriberId": "tel:8801912000002"})) as p:
        res = live.otp_verify("REF123", "654321")
    url, body = call_body(p)
    assert url == f"{BASE}/otp/verify"
    assert set(body) == {"applicationId", "password", "referenceNo", "otp"}
    assert (body["referenceNo"], body["otp"]) == ("REF123", "654321")
    assert res["ok"] is True and res["subscription_status"] == "INITIAL"


@pytest.mark.parametrize("code", ["E1850", "E1851", "E1855"])
def test_otp_verify_user_errors_return_not_ok(live, code):
    with patch("requests.post", return_value=resp({"statusCode": code, "statusDetail": "x"})):
        res = live.otp_verify("REF", "000000")
    assert res["ok"] is False and res["status_code"] == code


@pytest.mark.parametrize("code", ["E1603", "E1856"])
def test_otp_verify_other_errors_raise(live, code):
    with patch("requests.post", return_value=resp({"statusCode": code, "statusDetail": "x"})):
        with pytest.raises(ApplinkError) as e:
            live.otp_verify("REF", "000000")
    assert e.value.code == code


# --- transport errors ------------------------------------------------------------------------------

@pytest.mark.parametrize("exc", [requests.Timeout("slow"), requests.ConnectionError("down")])
def test_network_errors_unavailable(live, exc):
    with patch("requests.post", side_effect=exc):
        with pytest.raises(ApplinkUnavailable):
            live.otp_request("8801912000002")
    log = ApplinkCallLog.objects.get()
    assert log.http_status is None and log.error


def test_http_500_unavailable(live):
    with patch("requests.post", return_value=resp({"statusCode": "S1000"}, status=500)):
        with pytest.raises(ApplinkUnavailable):
            live.sms_send(["8801912000002"], "hi")
    assert ApplinkCallLog.objects.get().http_status == 500


def test_non_json_unavailable(live):
    r = resp(None)
    r.json.side_effect = ValueError("no json")
    with patch("requests.post", return_value=r):
        with pytest.raises(ApplinkUnavailable):
            live.subscription_base_size()


# --- SMS ------------------------------------------------------------------------------------------------

SMS_OK = {
    "version": "1.0", "requestId": "REQ1", "statusCode": "S1000", "statusDetail": "Success",
    "destinationResponses": [{"timeStamp": "2612121030", "address": "tel:8801912000002", "messageId": "MID1",
                              "statusCode": "S1000", "statusDetail": "Success"}],
}


def test_sms_send_body_and_result(live, no_password_leak):
    with patch("requests.post", return_value=resp(SMS_OK)) as p:
        res = live.sms_send(["8801912000002"], "বিল ABCD")
    url, body = call_body(p)
    assert url == f"{BASE}/sms/send"
    assert set(body) == {"version", "applicationId", "password", "message", "destinationAddresses",
                         "deliveryStatusRequest", "encoding"}  # sourceAddress omitted when empty
    assert body["destinationAddresses"] == ["tel:8801912000002"]
    assert (body["version"], body["deliveryStatusRequest"], body["encoding"]) == ("1.0", "1", "0")
    assert res["request_id"] == "REQ1"
    assert res["results"] == [{"phone": "8801912000002", "message_id": "MID1", "status_code": "S1000"}]
    no_password_leak()


def test_sms_source_address_and_tel_plus(live, settings):
    settings.APPLINK_SMS_SOURCE_ADDRESS = "PaniPala"
    settings.APPLINK_TEL_PLUS = True
    with patch("requests.post", return_value=resp(SMS_OK)) as p:
        live.sms_send(["8801912000002"], "hi")
    body = call_body(p)[1]
    assert body["sourceAddress"] == "PaniPala"
    assert body["destinationAddresses"] == ["tel:+8801912000002"]


def test_sms_send_error(live):
    with patch("requests.post", return_value=resp({"statusCode": "E1325", "statusDetail": "No balance"})):
        with pytest.raises(ApplinkError):
            live.sms_send(["8801912000002"], "hi")


# --- Subscription ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("subscribe,action", [(True, "1"), (False, "0")])
def test_subscription_send(live, subscribe, action):
    with patch("requests.post", return_value=resp(
            {"version": "1.0", "statusCode": "S1000", "statusDetail": "ok",
             "subscriptionStatus": "REGISTERED" if subscribe else "UNREGISTERED"})) as p:
        res = live.subscription_send("8801912000001", subscribe)
    url, body = call_body(p)
    assert url == f"{BASE}/subscription/send"
    assert body == {"applicationId": "APP_000375", "password": PASSWORD, "subscriberId": "tel:8801912000001",
                    "action": action}
    assert res["subscription_status"] == ("REGISTERED" if subscribe else "UNREGISTERED")


def test_subscription_pending_values(live):
    with patch("requests.post", return_value=resp({"statusCode": "S1000", "subscriptionStatus": "PENDING CHARGE"})):
        assert live.subscription_send("8801912000001", True)["subscription_status"] == "PENDING"


def test_charging_info_chunks_of_ten(live):
    phones = [f"88019120000{i:02d}" for i in range(12)]

    def fake(url, json, headers, timeout):
        return resp({"statusCode": "S1000", "destinationResponses": [
            {"subscriberId": s, "subscriptionStatus": "REGISTERED", "lastChargedDate": "2026-12-01",
             "lastChargedAmount": "50", "numberType": "PREPAID", "statusCode": "S1000"}
            for s in json["subscriberIds"]]})

    with patch("requests.post", side_effect=fake) as p:
        out = live.subscription_charging_info(phones)
    assert p.call_count == 2
    first_body = p.call_args_list[0].args[0], p.call_args_list[0].kwargs["json"]
    assert first_body[0] == f"{BASE}/subscription/getSubscriberChargingInfo"
    assert set(first_body[1]) == {"applicationId", "password", "subscriberIds"}
    assert len(first_body[1]["subscriberIds"]) == 10
    assert len(out) == 12 and out[0]["phone"] == phones[0] and out[0]["last_charged_amount"] == "50"


def test_base_size(live):
    with patch("requests.post", return_value=resp({"statusCode": "S1000", "baseSize": "42"})) as p:
        assert live.subscription_base_size() == 42
    url, body = call_body(p)
    assert url == f"{BASE}/subscription/query-base"
    assert set(body) == {"applicationId", "password"}
