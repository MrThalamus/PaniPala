"""Mock Applink adapter (MASTER_PROMPT 8.5) used for development and the demo video.

Every call writes an ApplinkCallLog with the same request body the live adapter would send.
"""

from __future__ import annotations

import uuid

from django.conf import settings
from django.utils import timezone

from apps.core.phone import to_applink

from . import payloads
from .base import STATUS_OK, log_call, normalize_subscription_status

MOCK_OTP = "12345"  # 5 digits, like the real Applink OTP


def _mock_id() -> str:
    return f"MOCK-{uuid.uuid4().hex}"


def _ok(**extra) -> dict:
    return {"version": "1.0", "statusCode": STATUS_OK, "statusDetail": "Success", **extra}


class MockApplinkClient:
    mode = "mock"

    def _log(self, endpoint: str, request: dict, response: dict) -> None:
        log_call(endpoint, self.mode, request, response, http_status=200,
                 status_code=str(response.get("statusCode", "")))

    # --- OTP -------------------------------------------------------------------------------

    def otp_request(self, phone: str) -> dict:
        from .models import SmsMessage

        reference_no = _mock_id()
        response = _ok(referenceNo=reference_no)
        self._log("/otp/request", payloads.otp_request(phone), response)
        # In live mode Applink sends this SMS itself; the mock shows it in the dev inbox.
        SmsMessage.objects.create(
            direction=SmsMessage.Direction.OUT, phone=phone, body=f"PaniPala OTP: {MOCK_OTP}",
            status=SmsMessage.Status.SENT, delivery_status=SmsMessage.DeliveryStatus.DELIVERED,
            applink_message_id=_mock_id(), mode=self.mode, kind="otp",
        )
        return {"reference_no": reference_no, "status_code": STATUS_OK, "raw": response}

    def otp_verify(self, reference_no: str, code: str) -> dict:
        if code == MOCK_OTP:
            response = _ok(subscriptionStatus="INITIAL")
        else:
            response = {"version": "1.0", "statusCode": "E1850", "statusDetail": "Invalid OTP"}
        self._log("/otp/verify", payloads.otp_verify(reference_no, code), response)
        return {
            "ok": response["statusCode"] == STATUS_OK,
            "status_code": response["statusCode"],
            "subscription_status": response.get("subscriptionStatus", ""),
            "raw": response,
        }

    # --- SMS -----------------------------------------------------------------------------------

    def sms_send(self, phones: list[str], message: str) -> dict:
        request_id = _mock_id()
        now = timezone.localtime().strftime("%y%m%d%H%M")
        destination = [
            {"timeStamp": now, "address": to_applink(p), "messageId": _mock_id(),
             "statusCode": STATUS_OK, "statusDetail": "Success"}
            for p in phones
        ]
        response = _ok(requestId=request_id, destinationResponses=destination)
        self._log("/sms/send", payloads.sms_send(phones, message), response)
        results = [{"phone": p, "message_id": d["messageId"], "status_code": STATUS_OK}
                   for p, d in zip(phones, destination)]
        return {"request_id": request_id, "results": results, "raw": response}

    # --- Subscription ----------------------------------------------------------------------------

    def subscription_send(self, phone: str, subscribe: bool) -> dict:
        status = "PENDING" if subscribe else "UNREGISTERED"
        response = _ok(subscriptionStatus=status)
        self._log("/subscription/send", payloads.subscription_send(phone, subscribe), response)
        # Simulate Applink calling our notify webhook back.
        if not subscribe:
            self._callback(phone, "UNREGISTERED")
        elif settings.MOCK_SUBSCRIPTION_AUTO_CONFIRM:
            self._callback(phone, "REGISTERED")
        return {"status_code": STATUS_OK, "subscription_status": status, "raw": response}

    def _callback(self, phone: str, status: str) -> None:
        from .webhooks import handle_subscription_notify

        payload = {
            "timeStamp": timezone.localtime().strftime("%Y%m%d%H%M%S"),
            "version": "1.0",
            "applicationId": settings.APPLINK_APP_ID or "APP_MOCK",
            "password": "***",
            "subscriberId": to_applink(phone),
            "frequency": "monthly",
            "status": status,
        }
        log_call("/api/applink/subscription/notify/ (mock callback)", self.mode, payload,
                 {"statusCode": STATUS_OK, "statusDetail": "Success"}, http_status=200,
                 status_code=STATUS_OK, direction="inbound")
        handle_subscription_notify(payload)

    def subscription_charging_info(self, phones: list[str]) -> list[dict]:
        from apps.subscriptions.models import Subscription

        today = timezone.localdate().isoformat()
        subs = {s.owner.phone: s for s in Subscription.objects.select_related("owner").filter(owner__phone__in=phones)}
        out = []
        for p in phones:
            sub = subs.get(p)
            status = sub.status if sub else "UNREGISTERED"
            registered = status == "REGISTERED"
            out.append({
                "phone": p,
                "subscription_status": normalize_subscription_status(status),
                "last_charged_date": today if registered else "",
                "last_charged_amount": "50" if registered else "",
                "status_code": STATUS_OK,
            })
        log_call("/subscription/getSubscriberChargingInfo", self.mode, payloads.subscription_charging_info(phones),
                 _ok(destinationResponses=[{"subscriberId": to_applink(r["phone"]),
                                            "subscriptionStatus": r["subscription_status"]} for r in out]),
                 http_status=200, status_code=STATUS_OK)
        return out

    def subscription_base_size(self) -> int | None:
        from apps.subscriptions.models import Subscription

        size = Subscription.objects.filter(status="REGISTERED").count()
        self._log("/subscription/query-base", payloads.subscription_base_size(), _ok(baseSize=str(size)))
        return size
