"""Request bodies for Applink, exactly as documented in MASTER_PROMPT 8.2.

Shared by the live adapter (sent) and the mock adapter (logged, so the demo shows real shapes).
"""

from django.conf import settings

from apps.core.phone import to_applink

# TODO(applink): real applicationHash for a web PWA (docs example value is "abcdefgh").
APPLICATION_HASH = "abcdefgh"


def _app():
    return {"applicationId": settings.APPLINK_APP_ID, "password": settings.APPLINK_PASSWORD}


def _otp_app():
    # Separate Applink app for login is optional (risk in 8.5); falls back to the main app.
    return {
        "applicationId": settings.APPLINK_OTP_APP_ID or settings.APPLINK_APP_ID,
        "password": settings.APPLINK_OTP_PASSWORD or settings.APPLINK_PASSWORD,
    }


def otp_request(phone: str) -> dict:
    return {
        **_otp_app(),
        "subscriberId": to_applink(phone),
        "applicationHash": APPLICATION_HASH,
        # TODO(applink): confirm applicationMetaData values for a web PWA.
        "applicationMetaData": {
            "client": "WEBAPP",
            "device": "browser",
            "os": "web",
            "appCode": settings.FRONTEND_URL,
        },
    }


def otp_verify(reference_no: str, code: str) -> dict:
    return {**_otp_app(), "referenceNo": reference_no, "otp": code}


def sms_send(phones: list[str], message: str) -> dict:
    body = {
        "version": "1.0",
        **_app(),
        "message": message,
        "destinationAddresses": [to_applink(p) for p in phones],
        "deliveryStatusRequest": "1",
        # TODO(applink): confirm Bangla (Unicode) text works with encoding "0"; fallback SMS_FORCE_ENGLISH=1.
        "encoding": "0",
    }
    if settings.APPLINK_SMS_SOURCE_ADDRESS:
        body["sourceAddress"] = settings.APPLINK_SMS_SOURCE_ADDRESS
    return body


def subscription_send(phone: str, subscribe: bool) -> dict:
    return {**_app(), "subscriberId": to_applink(phone), "action": "1" if subscribe else "0"}


def subscription_charging_info(phones: list[str]) -> dict:
    return {**_app(), "subscriberIds": [to_applink(p) for p in phones]}


def subscription_base_size() -> dict:
    return _app()
