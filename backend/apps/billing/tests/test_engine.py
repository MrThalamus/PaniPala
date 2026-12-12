"""Billing engine tests. Cases come from shared/billing_cases.json (same file as the frontend)."""

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from apps.billing.engine import Ev, amount_for, compute_bill, live_state

CASES_PATH = Path(__file__).resolve().parents[4] / "shared" / "billing_cases.json"
CASES = json.loads(CASES_PATH.read_text(encoding="utf-8"))


def evs(raw):
    return [Ev(e["type"], datetime.fromisoformat(e["at"]), e.get("reason", "")) for e in raw]


def t(hhmmss: str) -> datetime:
    return datetime.fromisoformat(f"2027-02-06T{hhmmss}+06:00")


def test_has_the_six_required_cases():
    names = {c["name"] for c in CASES}
    assert {"karim_power_cut", "no_pause", "half_up", "two_pauses", "stop_while_paused", "zero"} <= names


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["name"])
def test_shared_cases(case):
    calc = compute_bill(evs(case["events"]), case["rate"])
    exp = case["expect"]
    assert calc.run_seconds == exp["run_seconds"]
    assert calc.paused_seconds == exp["paused_seconds"]
    assert calc.billed_minutes == exp["billed_minutes"]
    assert calc.amount_taka == exp["amount_taka"]


def test_karim_details():
    case = next(c for c in CASES if c["name"] == "karim_power_cut")
    calc = compute_bill(evs(case["events"]), 100)
    assert (calc.billed_minutes, calc.amount_taka) == (90, 150)
    assert calc.runs == [(t("06:02:00"), t("06:47:00")), (t("07:22:00"), t("08:07:00"))]
    assert calc.pauses == [(t("06:47:00"), t("07:22:00"), "power_cut")]


def test_amount_for_half_up():
    assert amount_for(90, 100) == 150
    assert amount_for(7, 90) == 11


@pytest.mark.parametrize("seq", [
    [],
    [("stop", "06:00")],
    [("pause", "06:00"), ("stop", "07:00")],
    [("start", "06:00")],  # no stop
    [("start", "06:00"), ("start", "06:10"), ("stop", "07:00")],
    [("start", "06:00"), ("resume", "06:10"), ("stop", "07:00")],
    [("start", "06:00"), ("pause", "06:10"), ("pause", "06:20"), ("stop", "07:00")],
    [("start", "06:00"), ("stop", "07:00"), ("stop", "07:10")],
    [("start", "06:00"), ("stop", "07:00"), ("start", "07:10")],
    [("start", "06:30"), ("stop", "06:00")],  # time going backwards
    [("start", "06:00"), ("jump", "06:10"), ("stop", "07:00")],
])
def test_invalid_sequences(seq):
    with pytest.raises(ValueError):
        compute_bill([Ev(typ, t(at + ":00")) for typ, at in seq], 100)


# --- live_state ------------------------------------------------------------------------

SLOT_START, SLOT_END = t("06:00:00"), t("08:00:00")


def test_live_not_started():
    s = live_state([], t("05:50:00"), SLOT_START, SLOT_END)
    assert s["status"] == "not_started"
    assert s["run_seconds"] == s["paused_seconds"] == s["overrun_seconds"] == 0
    assert s["expected_end"] == SLOT_END
    assert s["pause_limit_exceeded"] is False


def test_live_running_counts_open_run():
    s = live_state([Ev("start", t("06:00:00"))], t("06:30:15"), SLOT_START, SLOT_END)
    assert s["status"] == "running"
    assert s["run_seconds"] == 30 * 60 + 15
    assert s["overrun_seconds"] == 0


def test_live_paused_makeup_and_current_pause():
    events = [Ev("start", t("06:00:00")), Ev("pause", t("06:45:00"), "power_cut")]
    s = live_state(events, t("07:05:00"), SLOT_START, SLOT_END)
    assert s["status"] == "paused"
    assert s["run_seconds"] == 45 * 60
    assert s["current_pause_seconds"] == s["paused_seconds"] == 20 * 60
    assert s["makeup_seconds"] == 20 * 60
    assert s["expected_end"] == SLOT_END + timedelta(minutes=20)
    assert s["pause_limit_exceeded"] is False


def test_live_makeup_capped_and_pause_limit():
    events = [Ev("start", t("06:00:00")), Ev("pause", t("06:10:00"), "power_cut")]
    s = live_state(events, t("07:10:01"), SLOT_START, SLOT_END)
    assert s["current_pause_seconds"] == 3601
    assert s["pause_limit_exceeded"] is True
    s2 = live_state(events, t("08:40:00"), SLOT_START, SLOT_END)
    assert s2["makeup_seconds"] == 3600  # cap
    assert s2["expected_end"] == SLOT_END + timedelta(hours=1)


def test_live_pause_exactly_60_min_is_not_exceeded():
    events = [Ev("start", t("06:00:00")), Ev("pause", t("06:10:00"), "power_cut")]
    assert live_state(events, t("07:10:00"), SLOT_START, SLOT_END)["pause_limit_exceeded"] is False


def test_live_overrun_while_running():
    events = [Ev("start", t("06:00:00")), Ev("pause", t("06:30:00"), "power_cut"), Ev("resume", t("06:40:00"))]
    s = live_state(events, t("08:25:00"), SLOT_START, SLOT_END)
    # expected end = 08:00 + 10 min make-up = 08:10 -> 15 min overrun
    assert s["expected_end"] == t("08:10:00")
    assert s["overrun_seconds"] == 15 * 60


def test_live_stopped_has_no_overrun():
    case = next(c for c in CASES if c["name"] == "karim_power_cut")
    s = live_state(evs(case["events"]), t("12:00:00"), SLOT_START, SLOT_END)
    assert s["status"] == "stopped"
    assert s["run_seconds"] == 5400 and s["paused_seconds"] == 2100
    assert s["overrun_seconds"] == 0
