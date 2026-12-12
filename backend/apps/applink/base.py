"""Applink client interface, errors and call logging (MASTER_PROMPT 8.1)."""

from __future__ import annotations

from typing import Protocol

STATUS_OK = "S1000"
# OTP verify codes that mean "user typed a wrong/expired code" (returned as ok=False, not raised).
OTP_USER_ERROR_CODES = ("E1850", "E1851", "E1855")
SUBSCRIPTION_STATUSES = ("REGISTERED", "UNREGISTERED")


class ApplinkError(Exception):
    """Applink answered with a non-S1000 statusCode."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


class ApplinkUnavailable(Exception):
    """Network error, timeout, HTTP error or unreadable response."""


class ApplinkClient(Protocol):
    def otp_request(self, phone: str) -> dict: ...  # {"reference_no", "status_code", "raw"}

    def otp_verify(self, reference_no: str, code: str) -> dict: ...  # {"ok", "status_code", "subscription_status", "raw"}

    def sms_send(self, phones: list[str], message: str) -> dict: ...  # {"request_id", "results": [...], "raw"}

    def subscription_send(self, phone: str, subscribe: bool) -> dict: ...  # {"status_code", "subscription_status", "raw"}

    def subscription_charging_info(self, phones: list[str]) -> list[dict]: ...

    def subscription_base_size(self) -> int | None: ...


def mask(obj):
    """Copy of `obj` with every "password" value replaced by "***" (any depth)."""
    if isinstance(obj, dict):
        return {k: ("***" if str(k).lower() == "password" else mask(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [mask(v) for v in obj]
    return obj


def normalize_subscription_status(raw) -> str:
    """REGISTERED / UNREGISTERED as-is; anything else is stored as PENDING (8.2, 8.4)."""
    value = str(raw or "").upper()
    return value if value in SUBSCRIPTION_STATUSES else "PENDING"


def log_call(endpoint: str, mode: str, request_json, response_json=None, *, http_status=None,
             status_code: str = "", duration_ms: int = 0, error: str = "", direction: str = "outbound"):
    from .models import ApplinkCallLog

    return ApplinkCallLog.objects.create(
        endpoint=endpoint[:100],
        mode=mode,
        request_json=mask(request_json) if request_json is not None else {},
        response_json=mask(response_json) if response_json is not None else None,
        http_status=http_status,
        status_code=(status_code or "")[:10],
        duration_ms=max(0, int(duration_ms)),
        error=(error or "")[:255],
        direction=direction,
    )
