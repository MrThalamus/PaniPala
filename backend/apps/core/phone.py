"""Phone normalization (MASTER_PROMPT 4.11). Stored form: 8801XXXXXXXXX (13 digits)."""

import re

from django.conf import settings

from .exceptions import DomainError

PHONE_RE = re.compile(r"^8801[3-9]\d{8}$")
_BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_STRIP = str.maketrans("", "", " -()")


def normalize_phone(raw) -> str:
    s = str(raw or "").translate(_BANGLA_DIGITS).translate(_STRIP).strip()
    if s.lower().startswith("tel:"):
        s = s[4:]
    if s.startswith("+"):
        s = s[1:]
    if s.startswith("01") and len(s) == 11:
        s = "88" + s
    if not PHONE_RE.match(s):
        raise DomainError("invalid_phone", "Invalid Bangladesh mobile number.", status=400)
    return s


def is_banglalink(phone: str) -> bool:
    return phone[3:5] in ("19", "14")


def to_applink(phone: str) -> str:
    return "tel:" + ("+" if settings.APPLINK_TEL_PLUS else "") + phone


def from_applink(addr: str) -> str:
    return normalize_phone(addr)
