"""Season (per-bigha) engine tests, docs/BIGHA_MODE.md R15-R17. Cases come from shared/season_cases.json
(the frontend runs the same file)."""

import json
from datetime import date
from pathlib import Path

import pytest

from apps.billing.engine import (BIGHA_DECIMALS, installment_amount, installment_due_dates, season_total,
                                 split_installments)
from apps.pumps.models import Plot

CASES = json.loads((Path(__file__).resolve().parents[4] / "shared" / "season_cases.json").read_text(encoding="utf-8"))


def test_has_the_required_cases():
    names = {c["name"] for group in CASES.values() for c in group}
    assert {"three_bigha", "two_bigha", "odd_area", "remainder_last", "half_up_rounds_up", "half_up_rounds_down",
            "small_plot", "adjust_first", "adjust_last", "due_dates"} <= names


def test_bigha_constant_matches_plots():
    assert BIGHA_DECIMALS == Plot.BIGHA_DECIMAL == 33


@pytest.mark.parametrize("case", CASES["totals"], ids=lambda c: c["name"])
def test_totals_and_split(case):
    total = season_total(case["area_decimal"], case["bigha_rate"])
    assert total == case["expect"]["total"]
    split = split_installments(total, case["installments"])
    assert split == case["expect"]["split"]
    assert sum(split) == total


@pytest.mark.parametrize("case", CASES["adjustments"], ids=lambda c: c["name"])
def test_adjustments(case):
    n, k = case["installments"], case["installment_no"]
    assert season_total(case["area_decimal"], case["bigha_rate"]) == 4500
    new_total = season_total(case["claimed_area_decimal"], case["bigha_rate"])
    assert new_total == case["expect"]["new_total"]
    assert installment_amount(new_total, n, k, case["earlier_amounts"]) == case["expect"]["amount"]
    then = case["expect"].get("then")
    if then:
        assert installment_amount(new_total, n, then["installment_no"], then["earlier_amounts"]) == then["amount"]


@pytest.mark.parametrize("case", CASES["due_dates"], ids=lambda c: c["name"])
def test_due_dates(case):
    got = installment_due_dates(date.fromisoformat(case["season_start"]), date.fromisoformat(case["season_end"]),
                                case["installments"])
    assert [d.isoformat() for d in got] == case["expect"]


def test_last_installment_never_negative():
    assert installment_amount(100, 2, 2, [250]) == 0


@pytest.mark.parametrize("call", [
    lambda: season_total(0, 1500),
    lambda: season_total(99, 0),
    lambda: split_installments(100, 0),
    lambda: split_installments(100, 4),
    lambda: split_installments(-1, 2),
    lambda: installment_amount(100, 2, 3, []),
    lambda: installment_due_dates(date(2027, 2, 1), date(2027, 1, 1), 2),
])
def test_invalid_inputs_raise(call):
    with pytest.raises(ValueError):
        call()
