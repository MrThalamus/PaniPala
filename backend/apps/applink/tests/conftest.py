import json

import pytest

SECRET = "test-webhook-secret"
PASSWORD = "super-secret-api-key"


@pytest.fixture(autouse=True)
def applink_settings(settings):
    settings.APPLINK_MODE = "mock"
    settings.APPLINK_BASE_URL = "https://api.applink.com.bd"
    settings.APPLINK_APP_ID = "APP_000375"
    settings.APPLINK_PASSWORD = PASSWORD
    settings.APPLINK_OTP_APP_ID = "APP_000375"
    settings.APPLINK_OTP_PASSWORD = PASSWORD
    settings.APPLINK_SMS_SOURCE_ADDRESS = ""
    settings.APPLINK_TEL_PLUS = False
    settings.APPLINK_WEBHOOK_SECRET = SECRET
    settings.APPLINK_ALLOWED_IPS = []
    settings.APPLINK_TIMEOUT_SECONDS = 10
    settings.MOCK_SUBSCRIPTION_AUTO_CONFIRM = True
    settings.FRONTEND_URL = "http://localhost:5173"
    settings.DEV_TOOLS_ENABLED = True
    return settings


@pytest.fixture
def post_json(client):
    def _post(url, body, **extra):
        data = body if isinstance(body, (str, bytes)) else json.dumps(body)
        return client.post(url, data=data, content_type="application/json", **extra)

    return _post


@pytest.fixture
def no_password_leak():
    """Call at the end of a test: no ApplinkCallLog contains the API password."""
    from apps.applink.models import ApplinkCallLog

    def _check():
        for log in ApplinkCallLog.objects.all():
            dumped = json.dumps([log.request_json, log.response_json])
            assert PASSWORD not in dumped, log.endpoint

    return _check
