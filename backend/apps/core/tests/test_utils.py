from datetime import date, time

import pytest
from rest_framework import exceptions

from apps.core import codes
from apps.core.exceptions import DomainError, exception_handler
from apps.core.money import amount_for
from apps.core.phone import from_applink, is_banglalink, normalize_phone, to_applink
from apps.core.timeutil import local_dt


# --- phone -------------------------------------------------------------------------

@pytest.mark.parametrize("raw", [
    "01912345678", "8801912345678", "+8801912345678", "tel:8801912345678", "tel:+8801912345678",
    "019-1234-5678", "(019) 1234 5678", " 01912345678 ", "০১৯১২৩৪৫৬৭৮", "+৮৮০১৯১২৩৪৫৬৭৮", "TEL:8801912345678",
])
def test_normalize_valid(raw):
    assert normalize_phone(raw) == "8801912345678"


@pytest.mark.parametrize("raw", [
    "", None, "12345", "0191234567", "019123456789", "01212345678", "8801212345678",
    "8801912345678x", "abc", "+44 7911 123456", "08801912345678",
])
def test_normalize_invalid(raw):
    with pytest.raises(DomainError) as e:
        normalize_phone(raw)
    assert e.value.code == "invalid_phone"


@pytest.mark.parametrize("phone,expected", [
    ("8801912345678", True), ("8801412345678", True), ("8801712345678", False),
    ("8801312345678", False), ("8801812345678", False), ("8801512345678", False),
])
def test_is_banglalink(phone, expected):
    assert is_banglalink(phone) is expected


def test_to_from_applink(settings):
    settings.APPLINK_TEL_PLUS = False
    assert to_applink("8801912345678") == "tel:8801912345678"
    settings.APPLINK_TEL_PLUS = True
    assert to_applink("8801912345678") == "tel:+8801912345678"
    assert from_applink("tel:+8801912345678") == "8801912345678"


# --- codes ---------------------------------------------------------------------------

def test_code_alphabet_excludes_ambiguous():
    for ch in "0O1IL":
        assert ch not in codes.ALPHABET
    assert len(set(codes.ALPHABET)) == len(codes.ALPHABET) == 31


def test_random_code_shape():
    for _ in range(200):
        c = codes.random_code()
        assert len(c) == 4 and set(c) <= set(codes.ALPHABET)


def _fake_model(taken: set[str]):
    class _QS:
        def __init__(self, hit):
            self.hit = hit

        def exists(self):
            return self.hit

    class _Manager:
        def filter(self, **kw):
            return _QS(kw["code"] in taken)

    return type("FakeModel", (), {"_default_manager": _Manager()})


def test_unique_code_retries_on_collision(monkeypatch):
    seq = iter(["AAAA", "BBBB"])
    monkeypatch.setattr(codes, "random_code", lambda length=4: next(seq))
    assert codes.unique_code(_fake_model({"AAAA"})) == "BBBB"


def test_unique_code_gives_up(monkeypatch):
    monkeypatch.setattr(codes, "random_code", lambda length=4: "AAAA")
    with pytest.raises(RuntimeError):
        codes.unique_code(_fake_model({"AAAA"}))


# --- money / time ------------------------------------------------------------------------

@pytest.mark.parametrize("minutes,rate,expected", [
    (90, 100, 150), (119, 100, 198), (7, 90, 11), (0, 100, 0), (80, 100, 133), (1, 30, 1), (1, 29, 0),
])
def test_amount_for(minutes, rate, expected):
    assert amount_for(minutes, rate) == expected


def test_local_dt_is_dhaka():
    dt = local_dt(date(2027, 2, 6), time(6, 0))
    assert dt.isoformat() == "2027-02-06T06:00:00+06:00"


# --- exception handler ----------------------------------------------------------------------

def test_domain_error_shape():
    res = exception_handler(DomainError("slot_taken", "Taken", status=409), {})
    assert res.status_code == 409
    assert res.data == {"error": {"code": "slot_taken", "message": "Taken", "fields": {}}}


def test_validation_error_shape():
    res = exception_handler(exceptions.ValidationError({"phone": ["required"]}), {})
    assert res.status_code == 400
    assert res.data["error"]["code"] == "validation_error"
    assert "phone" in res.data["error"]["fields"]


def test_not_authenticated_shape():
    res = exception_handler(exceptions.NotAuthenticated(), {})
    assert res.status_code == 401
    assert res.data["error"]["code"] == "not_authenticated"
