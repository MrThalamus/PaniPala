"""Notification services. Phase 2: `send_sms` only (notify() arrives in Phase 5)."""

from django.conf import settings
from django.contrib.auth import get_user_model

from apps.applink.base import STATUS_OK, ApplinkError, ApplinkUnavailable
from apps.applink.client import get_client
from apps.applink.models import SmsMessage
from apps.core.phone import normalize_phone


def send_sms(user_or_phone, body: str, kind: str = "") -> SmsMessage:
    """Send one SMS through Applink and store it. Never raises for Applink failures:
    the message is saved with status=failed (the jobs runner retries it later)."""
    User = get_user_model()
    if isinstance(user_or_phone, User):
        user, phone = user_or_phone, user_or_phone.phone
    else:
        phone = normalize_phone(user_or_phone)
        user = User.objects.filter(phone=phone).first()

    msg = SmsMessage(direction=SmsMessage.Direction.OUT, phone=phone, body=body, status=SmsMessage.Status.QUEUED,
                     mode=settings.APPLINK_MODE, kind=kind, user=user)
    deliver(msg)
    return msg


def deliver(msg: SmsMessage) -> SmsMessage:
    """(Re)send a stored outgoing message and save the outcome."""
    try:
        res = get_client().sms_send([msg.phone], msg.body)
        result = (res.get("results") or [{}])[0]
        msg.applink_request_id = res.get("request_id", "")[:64]
        msg.applink_message_id = result.get("message_id", "")[:64]
        code = result.get("status_code") or STATUS_OK
        if code == STATUS_OK:
            msg.status, msg.error = SmsMessage.Status.SENT, ""
            if msg.mode == "mock":
                msg.delivery_status = SmsMessage.DeliveryStatus.DELIVERED
        else:
            msg.status, msg.error = SmsMessage.Status.FAILED, f"{code}"
    except ApplinkError as exc:
        msg.status, msg.error = SmsMessage.Status.FAILED, f"{exc.code}: {exc.detail}"[:255]
    except ApplinkUnavailable as exc:
        msg.status, msg.error = SmsMessage.Status.FAILED, f"unavailable: {exc}"[:255]
    msg.save()
    return msg
