"""Notification services: in-app notifications + SMS (MASTER_PROMPT 6.7)."""

from django.conf import settings
from django.contrib.auth import get_user_model

from apps.applink.base import STATUS_OK, ApplinkError, ApplinkUnavailable
from apps.applink.client import get_client
from apps.applink.models import SmsMessage
from apps.core import timeutil
from apps.core.phone import normalize_phone

from .models import Notification
from .templates import render


def notify(user, kind: str, params: dict, sms: bool) -> Notification:
    """Create an in-app notification and, if `sms` and SMS_ENABLED, send the SMS template.
    SMS failures never raise (the message is stored as failed and retried by the jobs runner)."""
    note = Notification.objects.create(user=user, kind=kind, params=params)
    if sms and settings.SMS_ENABLED:
        lang = "en" if settings.SMS_FORCE_ENGLISH else (user.language or "bn")
        body = render(kind, lang, params)
        if body:
            send_sms(user, body, kind=kind)
    return note


def mark_all_read(user) -> int:
    return Notification.objects.filter(user=user, read_at__isnull=True).update(read_at=timeutil.now())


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
