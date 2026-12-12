"""Applink webhooks (MASTER_PROMPT 8.3, 8.4): inbound SMS, delivery reports, subscription notify.

Unauthenticated and CSRF-exempt; protected by ?token=, optional IP allow-list and applicationId check.
Every inbound call is logged in ApplinkCallLog(direction=inbound).
"""

from __future__ import annotations

import json
import time

from django.conf import settings
from django.contrib.auth import get_user_model
from django.http import JsonResponse
from django.utils.crypto import constant_time_compare
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from apps.core.exceptions import DomainError
from apps.core.phone import from_applink

from .base import STATUS_OK, log_call
from .models import SmsMessage

SUCCESS = {"statusCode": STATUS_OK, "statusDetail": "Success"}
# Phase 2 placeholder reply; the real command handler arrives in Phase 9.
PLACEHOLDER_REPLY = "PaniPala: command received"


def client_ip(request) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()  # first hop, set by our own Nginx
    return request.META.get("REMOTE_ADDR", "")


def _error(code: str, message: str, status: int) -> JsonResponse:
    return JsonResponse({"error": {"code": code, "message": message, "fields": {}}}, status=status)


def _rejection(request, body) -> JsonResponse | None:
    token = request.GET.get("token", "")
    if not token or not constant_time_compare(token, settings.APPLINK_WEBHOOK_SECRET):
        return _error("forbidden", "Invalid token.", 403)
    allowed = settings.APPLINK_ALLOWED_IPS
    if allowed and client_ip(request) not in allowed:
        return _error("forbidden", "Source IP not allowed.", 403)
    if (settings.APPLINK_MODE == "live" and isinstance(body, dict) and "applicationId" in body
            and body["applicationId"] != settings.APPLINK_APP_ID):
        return _error("forbidden", "Unknown applicationId.", 403)
    return None


def webhook(handler):
    """Parse JSON, enforce security, log the inbound call, run `handler(body)`."""

    @csrf_exempt
    @require_POST
    def view(request):
        started = time.monotonic()
        try:
            body = json.loads(request.body or b"{}")
        except (ValueError, UnicodeDecodeError):
            body = None
        response = _rejection(request, body)
        if response is None and not isinstance(body, dict):
            response = _error("validation_error", "Body must be a JSON object.", 400)
        error = ""
        if response is None:
            try:
                handler(body)
                response = JsonResponse(SUCCESS)
            except DomainError as exc:  # e.g. invalid_phone in sourceAddress
                error = f"{exc.code}: {exc.message}"
                response = _error(exc.code, exc.message, exc.status)
            except Exception as exc:  # log and report; never leak a traceback to the caller
                error = f"{type(exc).__name__}: {exc}"
                response = _error("server_error", "Internal error.", 500)
        payload = json.loads(response.content)
        log_call(request.path, settings.APPLINK_MODE, body if isinstance(body, dict) else {"raw": "<invalid>"},
                 payload, http_status=response.status_code,
                 status_code=str(payload.get("statusCode", "")) if isinstance(payload, dict) else "",
                 duration_ms=(time.monotonic() - started) * 1000,
                 error=error or (payload.get("error", {}).get("message", "") if response.status_code >= 400 else ""),
                 direction="inbound")
        return response

    return view


# --- shared handlers (also used by mock adapter and dev tools) ------------------------------

def process_inbound_sms(phone: str, message: str, request_id: str = "") -> str:
    """Store an incoming SMS, compute the reply, send it. Returns the reply text."""
    from apps.notifications.services import send_sms

    user = get_user_model().objects.filter(phone=phone).first()
    SmsMessage.objects.create(
        direction=SmsMessage.Direction.IN, phone=phone, body=message, status=SmsMessage.Status.RECEIVED,
        applink_request_id=(request_id or "")[:64], mode=settings.APPLINK_MODE, user=user, kind="inbound",
    )
    reply = PLACEHOLDER_REPLY  # TODO(phase 9): smsbot.handlers.handle_inbound(phone, message)
    send_sms(user or phone, reply, kind="sms_reply")
    return reply


def handle_subscription_notify(payload: dict):
    from apps.subscriptions.services import apply_notify

    phone = from_applink(payload.get("subscriberId", ""))
    return apply_notify(phone, str(payload.get("status", "")), payload)


# --- webhook bodies --------------------------------------------------------------------------

def _sms_receive(body: dict) -> None:
    phone = from_applink(body.get("sourceAddress", ""))
    process_inbound_sms(phone, str(body.get("message", "")), str(body.get("requestId", "")))


def _sms_report(body: dict) -> None:
    status = str(body.get("deliveryStatus", "")).upper()
    if status not in SmsMessage.DeliveryStatus.values:
        status = SmsMessage.DeliveryStatus.UNKNOWN
    # TODO(applink): docs say reports match by messageId but the body shows requestId; try both.
    keys = [str(body.get(k)) for k in ("messageId", "requestId") if body.get(k)]
    msg = None
    for key in keys:
        msg = (SmsMessage.objects.filter(direction="out", applink_message_id=key).first()
               or SmsMessage.objects.filter(direction="out", applink_request_id=key).first())
        if msg:
            break
    if msg is not None:
        msg.delivery_status = status
        msg.save(update_fields=["delivery_status"])


def _subscription_notify(body: dict) -> None:
    handle_subscription_notify(body)  # unknown / non-owner phones are ignored (call is still logged)


sms_receive = webhook(_sms_receive)
sms_report = webhook(_sms_report)
subscription_notify = webhook(_subscription_notify)
