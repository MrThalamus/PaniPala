"""Live Applink adapter (MASTER_PROMPT 8.6). Only fields documented in 8.2 are used."""

from __future__ import annotations

import time

import requests
from django.conf import settings

from apps.core.phone import from_applink

from . import payloads
from .base import (OTP_USER_ERROR_CODES, STATUS_OK, ApplinkError, ApplinkUnavailable, log_call,
                   normalize_subscription_status)

HEADERS = {"Content-Type": "application/json;charset=utf-8"}
CHARGING_INFO_MAX = 10  # getSubscriberChargingInfo accepts at most 10 subscriberIds


def _phone(addr) -> str:
    try:
        return from_applink(addr)
    except Exception:
        return str(addr or "")


class LiveApplinkClient:
    mode = "live"

    # --- transport ---------------------------------------------------------------------

    def _post(self, path: str, body: dict) -> dict:
        url = settings.APPLINK_BASE_URL.rstrip("/") + path
        started = time.monotonic()
        http_status, data, error = None, None, ""
        try:
            resp = requests.post(url, json=body, headers=HEADERS, timeout=settings.APPLINK_TIMEOUT_SECONDS)
            http_status = resp.status_code
            try:
                data = resp.json()
            except ValueError:
                data = None
            if resp.status_code >= 400:
                error = f"HTTP {resp.status_code}"
            elif not isinstance(data, dict):
                error = "Response is not a JSON object"
        except requests.RequestException as exc:
            error = f"{type(exc).__name__}: {exc}"
        duration_ms = (time.monotonic() - started) * 1000
        log_call(path, self.mode, body, data, http_status=http_status,
                 status_code=str(data.get("statusCode", "")) if isinstance(data, dict) else "",
                 duration_ms=duration_ms, error=error)
        if error:
            raise ApplinkUnavailable(error)
        return data

    @staticmethod
    def _check(data: dict, allow=lambda code: False) -> str:
        code = str(data.get("statusCode", ""))
        if code != STATUS_OK and not allow(code):
            raise ApplinkError(code, str(data.get("statusDetail", "")))
        return code

    # --- OTP -------------------------------------------------------------------------------

    def otp_request(self, phone: str) -> dict:
        data = self._post("/otp/request", payloads.otp_request(phone))
        code = self._check(data)
        return {"reference_no": str(data.get("referenceNo", "")), "status_code": code, "raw": data}

    def otp_verify(self, reference_no: str, code: str) -> dict:
        data = self._post("/otp/verify", payloads.otp_verify(reference_no, code))
        status = self._check(data, allow=lambda c: c in OTP_USER_ERROR_CODES)
        return {
            "ok": status == STATUS_OK,
            "status_code": status,
            # TODO(applink): confirm whether verify returns REGISTERED (would mean a paid subscription, see 8.5).
            "subscription_status": str(data.get("subscriptionStatus", "")),
            "raw": data,
        }

    # --- SMS -----------------------------------------------------------------------------------

    def sms_send(self, phones: list[str], message: str) -> dict:
        data = self._post("/sms/send", payloads.sms_send(phones, message))
        # "P..." codes are partial success: per-destination codes tell which numbers failed.
        self._check(data, allow=lambda c: c.startswith("P"))
        results = [
            {
                "phone": _phone(r.get("address")),
                "message_id": str(r.get("messageId", "")),
                "status_code": str(r.get("statusCode", "")),
            }
            for r in data.get("destinationResponses") or []
        ]
        return {"request_id": str(data.get("requestId", "")), "results": results, "raw": data}

    # --- Subscription ----------------------------------------------------------------------------

    def subscription_send(self, phone: str, subscribe: bool) -> dict:
        data = self._post("/subscription/send", payloads.subscription_send(phone, subscribe))
        code = self._check(data)
        return {
            "status_code": code,
            # TODO(applink): confirm the exact pending value; anything not REGISTERED/UNREGISTERED -> PENDING.
            "subscription_status": normalize_subscription_status(data.get("subscriptionStatus")),
            "raw": data,
        }

    def subscription_charging_info(self, phones: list[str]) -> list[dict]:
        out: list[dict] = []
        for i in range(0, len(phones), CHARGING_INFO_MAX):
            data = self._post("/subscription/getSubscriberChargingInfo",
                              payloads.subscription_charging_info(phones[i:i + CHARGING_INFO_MAX]))
            self._check(data)
            for r in data.get("destinationResponses") or []:
                out.append({
                    "phone": _phone(r.get("subscriberId")),
                    "subscription_status": normalize_subscription_status(r.get("subscriptionStatus")),
                    "last_charged_date": str(r.get("lastChargedDate") or ""),
                    "last_charged_amount": str(r.get("lastChargedAmount") or ""),
                    "status_code": str(r.get("statusCode", "")),
                })
        return out

    def subscription_base_size(self) -> int | None:
        data = self._post("/subscription/query-base", payloads.subscription_base_size())
        self._check(data)
        try:
            return int(data.get("baseSize"))
        except (TypeError, ValueError):
            return None
