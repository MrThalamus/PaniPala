"""Pure billing engine (MASTER_PROMPT 6.1).

No Django imports, no database, no clock: callers pass events and `now`.
The frontend port lives in frontend/src/lib/billing.ts; both run shared/billing_cases.json.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from apps.core.money import amount_for

__all__ = ["Ev", "BillCalc", "compute_bill", "amount_for", "live_state",
           "MAX_MAKEUP_SECONDS", "PAUSE_LIMIT_SECONDS",
           "BIGHA_DECIMALS", "season_total", "split_installments", "installment_amount", "installment_due_dates"]

START, PAUSE, RESUME, STOP = "start", "pause", "resume", "stop"
MAX_MAKEUP_SECONDS = 3600   # R5: make-up time cap
PAUSE_LIMIT_SECONDS = 3600  # R5: one continuous pause longer than this auto-stops the turn


@dataclass(frozen=True)
class Ev:
    type: str
    at: datetime
    reason: str = ""


@dataclass(frozen=True)
class BillCalc:
    run_seconds: int
    paused_seconds: int
    billed_minutes: int
    amount_taka: int
    runs: list[tuple[datetime, datetime]]
    pauses: list[tuple[datetime, datetime, str]]


@dataclass
class _Walk:
    state: str  # not_started | running | paused | stopped
    runs: list[tuple[datetime, datetime]]
    pauses: list[tuple[datetime, datetime, str]]
    since: datetime | None  # start of the open run/pause
    reason: str  # reason of the open pause


def _walk(events: list[Ev]) -> _Walk:
    w = _Walk("not_started", [], [], None, "")
    last: datetime | None = None
    for ev in events:
        if last is not None and ev.at < last:
            raise ValueError("events are not in time order")
        last = ev.at
        if ev.type == START:
            if w.state != "not_started":
                raise ValueError("start must be the first event and occur once")
            w.state, w.since = "running", ev.at
        elif ev.type == PAUSE:
            if w.state != "running":
                raise ValueError(f"cannot pause while {w.state}")
            w.runs.append((w.since, ev.at))
            w.state, w.since, w.reason = "paused", ev.at, ev.reason
        elif ev.type == RESUME:
            if w.state != "paused":
                raise ValueError(f"cannot resume while {w.state}")
            w.pauses.append((w.since, ev.at, w.reason))
            w.state, w.since, w.reason = "running", ev.at, ""
        elif ev.type == STOP:
            if w.state == "running":
                w.runs.append((w.since, ev.at))
            elif w.state == "paused":
                w.pauses.append((w.since, ev.at, w.reason))
            else:
                raise ValueError(f"cannot stop while {w.state}")
            w.state, w.since, w.reason = "stopped", None, ""
        else:
            raise ValueError(f"unknown event type {ev.type!r}")
    return w


def _total(intervals) -> timedelta:
    return sum((iv[1] - iv[0] for iv in intervals), timedelta())


def _secs(td: timedelta) -> int:
    return max(0, int(td.total_seconds()))


def compute_bill(events: list[Ev], rate: int) -> BillCalc:
    """R1/R2: bill run time only, rounded down to whole minutes; amount half-up."""
    if not events or events[0].type != START:
        raise ValueError("events must start with start")
    w = _walk(events)
    if w.state != "stopped":
        raise ValueError("events must end with stop")
    run_seconds = _secs(_total(w.runs))
    paused_seconds = _secs(_total(w.pauses))
    billed_minutes = run_seconds // 60
    return BillCalc(
        run_seconds=run_seconds,
        paused_seconds=paused_seconds,
        billed_minutes=billed_minutes,
        amount_taka=amount_for(billed_minutes, rate),
        runs=list(w.runs),
        pauses=list(w.pauses),
    )


def live_state(events: list[Ev], now: datetime, slot_start: datetime, slot_end: datetime) -> dict:
    """Live view of a turn at `now`. `slot_start` is accepted for API symmetry (not needed for the math)."""
    w = _walk(events) if events else _Walk("not_started", [], [], None, "")
    run = _total(w.runs)
    paused = _total(w.pauses)
    current_pause = timedelta()
    if w.state == "running":
        run += max(now - w.since, timedelta())
    elif w.state == "paused":
        current_pause = max(now - w.since, timedelta())
        paused += current_pause

    paused_seconds = _secs(paused)
    current_pause_seconds = _secs(current_pause)
    makeup_seconds = min(paused_seconds, MAX_MAKEUP_SECONDS)
    expected_end = slot_end + timedelta(seconds=makeup_seconds)
    active = w.state in ("running", "paused")
    return {
        "status": w.state,
        "run_seconds": _secs(run),
        "paused_seconds": paused_seconds,
        "current_pause_seconds": current_pause_seconds,
        "makeup_seconds": makeup_seconds,
        "expected_end": expected_end,
        "overrun_seconds": _secs(now - expected_end) if active else 0,
        "pause_limit_exceeded": current_pause_seconds > PAUSE_LIMIT_SECONDS,
    }


# --- per-bigha season billing (docs/BIGHA_MODE.md, R15-R17) --------------------------------------------

BIGHA_DECIMALS = 33  # 1 bigha = 33 decimal (same constant as pumps.Plot.BIGHA_DECIMAL)
MAX_INSTALLMENTS = 3


def _check_n(n: int) -> None:
    if not isinstance(n, int) or not 1 <= n <= MAX_INSTALLMENTS:
        raise ValueError(f"installments must be 1..{MAX_INSTALLMENTS}, got {n!r}")


def season_total(area_decimal: int, bigha_rate: int) -> int:
    """R15: area (decimal) x rate (taka per bigha) / 33, integer half-up. 99 dec x 1500 = 4500."""
    if area_decimal < 1:
        raise ValueError("area_decimal must be >= 1")
    if bigha_rate < 1:
        raise ValueError("bigha_rate must be >= 1")
    return (area_decimal * bigha_rate + BIGHA_DECIMALS // 2) // BIGHA_DECIMALS


def split_installments(total: int, n: int) -> list[int]:
    """R15: installments 1..n-1 get total // n, the last one gets the rest."""
    _check_n(n)
    if total < 0:
        raise ValueError("total must be >= 0")
    base = total // n
    return [base] * (n - 1) + [total - base * (n - 1)]


def installment_amount(total: int, n: int, k: int, earlier_amounts: list[int]) -> int:
    """R17: a non-last installment k is split(total, n)[k-1]; the last one is whatever keeps the season
    equal to `total` given the current amounts of the earlier installments (never below 0)."""
    _check_n(n)
    if not 1 <= k <= n:
        raise ValueError(f"installment {k} out of range 1..{n}")
    if k < n:
        return split_installments(total, n)[k - 1]
    return max(0, total - sum(earlier_amounts))


def installment_due_dates(season_start: date, season_end: date, n: int) -> list[date]:
    """R16: installment k is due season_start + floor((k-1) * season_days / n) days."""
    _check_n(n)
    if season_end < season_start:
        raise ValueError("season_end must not be before season_start")
    season_days = (season_end - season_start).days + 1
    return [season_start + timedelta(days=(k - 1) * season_days // n) for k in range(1, n + 1)]
