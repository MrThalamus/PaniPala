"""applink_check command: always live, prints every answer, never prints the password (Phase 15)."""

from io import StringIO
from unittest.mock import MagicMock, patch

import pytest
from django.core.management import CommandError, call_command

from apps.applink.models import ApplinkCallLog

from .conftest import PASSWORD

pytestmark = pytest.mark.django_db

ANSWERS = {
    "/otp/request": {"version": "1.0", "statusCode": "S1000", "referenceNo": "REF777", "statusDetail": "Success"},
    "/otp/verify": {"version": "1.0", "statusCode": "S1000", "subscriptionStatus": "INITIAL",
                    "statusDetail": "Success", "subscriberId": "tel:8801912000002"},
    "/sms/send": {"version": "1.0", "statusCode": "S1000", "requestId": "RQ1", "statusDetail": "Success",
                  "destinationResponses": [{"address": "tel:8801912000002", "messageId": "M1",
                                            "statusCode": "S1000", "statusDetail": "Success"}]},
    "/subscription/getSubscriberChargingInfo": {
        "statusCode": "S1000", "destinationResponses": [
            {"subscriberId": "tel:8801912000002", "subscriptionStatus": "UNREGISTERED", "statusCode": "S1000"}]},
    "/subscription/query-base": {"statusCode": "S1000", "baseSize": "3"},
}


def fake_post(answers):
    def _post(url, json=None, headers=None, timeout=None):
        r = MagicMock()
        r.status_code = 200
        r.json.return_value = answers[url.split("api.applink.com.bd")[1]]
        return r
    return _post


def run(*args, answers=ANSWERS):
    out = StringIO()
    with patch("requests.post", side_effect=fake_post(answers)) as p:
        try:
            call_command("applink_check", *args, stdout=out)
            error = None
        except CommandError as exc:
            error = exc
    return out.getvalue(), p, error


def paths(p):
    return [c.args[0].split("api.applink.com.bd")[1] for c in p.call_args_list]


def test_full_run_calls_live_even_in_mock_mode(settings, no_password_leak):
    settings.APPLINK_MODE = "mock"  # the site stays on mock; the check still talks to Applink
    out, p, error = run("--phone", "01912000002")
    assert error is None
    assert paths(p) == ["/otp/request", "/sms/send", "/subscription/getSubscriberChargingInfo",
                        "/subscription/query-base"]
    assert "REF777" in out and '"base_size": 3' in out and "All steps answered S1000" in out
    assert "tel:8801912000002" in out
    assert ApplinkCallLog.objects.filter(mode="live").count() == 4
    assert PASSWORD not in out
    no_password_leak()


def test_verify_only(no_password_leak):
    out, p, error = run("--phone", "01912000002", "--reference", "REF777", "--otp", "123456")
    assert error is None
    assert paths(p) == ["/otp/verify"]
    assert p.call_args.kwargs["json"]["referenceNo"] == "REF777"
    assert '"subscription_status": "INITIAL"' in out
    assert PASSWORD not in out
    no_password_leak()


def test_bangla_sms_and_skip_sms():
    out, p, _ = run("--phone", "01912000002", "--bangla")
    sms = [c for c in p.call_args_list if c.args[0].endswith("/sms/send")][0]
    assert "পানি পালা" in sms.kwargs["json"]["message"]
    assert "পানি পালা" in out  # printed as text, not \u escapes
    _, p, _ = run("--phone", "01912000002", "--no-sms")
    assert "/sms/send" not in paths(p)


def test_failed_step_is_reported_and_others_still_run():
    answers = {**ANSWERS, "/otp/request": {"statusCode": "E1301", "statusDetail": "Invalid app"}}
    out, p, error = run("--phone", "01912000002", answers=answers)
    assert "FAILED  statusCode=E1301  statusDetail=Invalid app" in out
    assert len(paths(p)) == 4  # SMS and subscription calls still made
    assert error is not None and "1 step(s) failed" in str(error)


def test_password_never_printed_even_if_applink_echoes_it():
    answers = {**ANSWERS, "/subscription/query-base": {"statusCode": "S1000", "baseSize": "1",
                                                       "note": f"key {PASSWORD}"}}
    out, _, _ = run("--phone", "01912000002", answers=answers)
    assert PASSWORD not in out


@pytest.mark.parametrize("args, message", [
    (["--phone", "12345"], "--phone"),
    (["--phone", "01912000002", "--otp", "123456"], "--otp and --reference go together"),
])
def test_bad_arguments(args, message):
    with pytest.raises(CommandError, match=message):
        call_command("applink_check", *args, stdout=StringIO())


def test_missing_credentials(settings):
    settings.APPLINK_PASSWORD = ""
    with pytest.raises(CommandError, match="APPLINK_APP_ID and APPLINK_PASSWORD"):
        call_command("applink_check", "--phone", "01912000002", stdout=StringIO())
