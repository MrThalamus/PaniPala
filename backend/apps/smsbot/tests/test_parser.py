import pytest

from apps.smsbot.parser import Command, ParseError, parse


@pytest.mark.parametrize("text,expected", [
    ("PANI HELP", Command("HELP")),
    ("  pani   help ", Command("HELP")),
    ("PANI", Command("HELP")),
    ("PANI SLOT 6", Command("SLOT", {"day": 6})),
    ("PANI SLOT ৬", Command("SLOT", {"day": 6})),
    ("pani slot ১২", Command("SLOT", {"day": 12})),
    ("PANI BOOK 6 4", Command("BOOK", {"day": 6, "slot": 4, "plot": None})),
    ("PANI BOOK 6 4 2", Command("BOOK", {"day": 6, "slot": 4, "plot": 2})),
    ("PANI CANCEL k4p1", Command("CANCEL", {"code": "K4P1"})),
    ("PANI STATUS", Command("STATUS")),
    ("PANI OK AB23", Command("OK", {"code": "AB23"})),
    ("PANI NO AB23 80", Command("NO", {"code": "AB23", "minutes": 80})),
    ("PANI NO AB23 ৮০", Command("NO", {"code": "AB23", "minutes": 80})),
    ("PANI DUE", Command("DUE")),
    ("PANI LIST", Command("LIST")),
    ("PANI START K4P1", Command("START", {"code": "K4P1"})),
    ("PANI PAUSE", Command("PAUSE", {"reason": "power_cut"})),
    ("PANI PAUSE fault", Command("PAUSE", {"reason": "pump_fault"})),
    ("PANI PAUSE FARMER", Command("PAUSE", {"reason": "farmer_request"})),
    ("PANI PAUSE OTHER", Command("PAUSE", {"reason": "other"})),
    ("PANI RESUME", Command("RESUME")),
    ("PANI STOP", Command("STOP")),
])
def test_valid(text, expected):
    assert parse(text) == expected


@pytest.mark.parametrize("text,code", [
    ("HELP", "missing_keyword"),
    ("", "missing_keyword"),
    ("WATER SLOT 6", "missing_keyword"),
    ("PANI JUMP", "unknown_command"),
    ("PANI SLOT", "malformed"),
    ("PANI SLOT 32", "malformed"),
    ("PANI SLOT 0", "malformed"),
    ("PANI SLOT six", "malformed"),
    ("PANI BOOK 6", "malformed"),
    ("PANI BOOK 6 x", "malformed"),
    ("PANI BOOK 6 4 0", "malformed"),
    ("PANI CANCEL K4P", "malformed"),
    ("PANI CANCEL K4P1X", "malformed"),
    ("PANI OK", "malformed"),
    ("PANI NO AB23", "malformed"),
    ("PANI NO AB23 -5", "malformed"),
    ("PANI NO AB23 lots", "malformed"),
    ("PANI PAUSE NAP", "malformed"),
    ("PANI STATUS NOW", "malformed"),
    ("PANI STOP NOW", "malformed"),
])
def test_invalid(text, code):
    assert parse(text) == ParseError(code)


def test_keyword_optional():
    assert parse("SLOT 6", keyword_required=False) == Command("SLOT", {"day": 6})
    assert parse("PANI SLOT 6", keyword_required=False) == Command("SLOT", {"day": 6})
    assert parse("HELP", keyword="PANI", keyword_required=False) == Command("HELP")


def test_custom_keyword():
    assert parse("JOL HELP", keyword="JOL") == Command("HELP")
