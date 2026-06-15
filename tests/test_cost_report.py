"""Tests for the batch cost report (no network)."""

from __future__ import annotations

import copy

import pytest

from bst_coffee.coffee_cost import LANDED_MULTIPLIER, LandedRates, calculate_lak_cost
from bst_coffee.cost_report import build_cost_report
from bst_coffee.selling_price import DEFAULT_MARGIN, suggest_retail_price


def test_normal_batch() -> None:
    rows = [{"price_usd": 100}, {"price_usd": 200}, {"price_usd": 50}]
    out = build_cost_report(rows, exchange_rate=20000)
    assert len(out) == len(rows)
    for original, reported in zip(rows, out, strict=True):
        assert reported["lak_cost"] == original["price_usd"] * 20000 * LANDED_MULTIPLIER


def test_empty() -> None:
    assert build_cost_report([]) == []


def test_bad_row_raises() -> None:
    rows = [{"price_usd": 100}, {"price_usd": "abc"}, {"price_usd": 50}]
    with pytest.raises(ValueError) as excinfo:
        build_cost_report(rows, exchange_rate=20000)
    assert "1" in str(excinfo.value)


def test_shared_rate() -> None:
    rows = [{"price_usd": 100}, {"price_usd": 200}]
    out = build_cost_report(rows, exchange_rate=20000)
    assert out[0]["lak_cost"] == 100 * 20000 * LANDED_MULTIPLIER
    assert out[1]["lak_cost"] == 200 * 20000 * LANDED_MULTIPLIER


def test_input_not_mutated() -> None:
    rows = [{"price_usd": 100, "country": "BR"}, {"price_usd": 200, "country": "VN"}]
    original = copy.deepcopy(rows)
    build_cost_report(rows, exchange_rate=20000)
    assert rows == original


# --- #218: suggested retail price (margin) column -------------------------
#
# Reuses bst_coffee.selling_price.suggest_retail_price (cost / (1 - margin));
# the batch tests assert equality against that reused function (exact, no float
# tolerance) plus the exact m=0.5 arithmetic spot check.


def test_retail_column_present_default() -> None:
    """suggested_retail_lak is present and == suggest_retail_price(lak_cost, 0.30)."""
    out = build_cost_report([{"price_usd": 1.0}], exchange_rate=20000)
    assert "suggested_retail_lak" in out[0]
    assert out[0]["suggested_retail_lak"] == suggest_retail_price(
        out[0]["lak_cost"], DEFAULT_MARGIN
    )


def test_retail_explicit_margin_exact() -> None:
    """margin=0.5 → suggested_retail_lak == 2 * lak_cost (exact arithmetic)."""
    out = build_cost_report(
        [{"price_usd": 100}, {"price_usd": 200}], exchange_rate=20000, margin=0.5
    )
    for r in out:
        assert r["suggested_retail_lak"] == 2 * r["lak_cost"]


def test_default_margin_path_matches_explicit() -> None:
    """The default-margin path equals an explicit margin=0.30 result."""
    rows = [{"price_usd": 100}, {"price_usd": 50}]
    assert build_cost_report(rows, exchange_rate=20000) == build_cost_report(
        rows, exchange_rate=20000, margin=0.30
    )


@pytest.mark.parametrize("bad_margin", [-0.1, 1.0, 1.5])
def test_bad_margin_raises(bad_margin: float) -> None:
    """A margin outside [0,1) is rejected via the delegated suggest_retail_price contract."""
    with pytest.raises(ValueError):
        build_cost_report([{"price_usd": 100}], exchange_rate=20000, margin=bad_margin)


def test_empty_with_bad_margin_raises() -> None:
    """Empty input → []; but empty + bad margin still raises (the up-front guard)."""
    assert build_cost_report([], margin=0.30) == []
    with pytest.raises(ValueError):
        build_cost_report([], margin=1.5)


def test_input_not_mutated_retail() -> None:
    """Input rows gain no lak_cost / suggested_retail_lak keys after the call."""
    rows = [{"price_usd": 100, "country": "BR"}]
    original = copy.deepcopy(rows)
    build_cost_report(rows, exchange_rate=20000, margin=0.5)
    assert rows == original
    assert "lak_cost" not in rows[0]
    assert "suggested_retail_lak" not in rows[0]


# --- #220: itemized landed-cost rates threaded through --------------------


def test_report_rates_none_is_legacy() -> None:
    """rates=None (default) keeps the legacy × LANDED_MULTIPLIER landed cost."""
    out = build_cost_report([{"price_usd": 100}], exchange_rate=20000)
    assert out[0]["lak_cost"] == 100 * 20000 * LANDED_MULTIPLIER


def test_report_with_rates_itemized() -> None:
    """With a LandedRates, lak_cost == calculate_lak_cost(price, rate, rates)."""
    rates = LandedRates(
        freight_usd=16, insurance_pct=0.25, duty_pct=0.5, vat_pct=0.25, handling_usd=0.5
    )
    rows = [{"price_usd": 64}, {"price_usd": 128}]
    out = build_cost_report(rows, exchange_rate=2, rates=rates)
    for original, reported in zip(rows, out, strict=True):
        assert reported["lak_cost"] == calculate_lak_cost(
            original["price_usd"], 2, rates
        )


def test_report_with_rates_not_mutated_and_empty() -> None:
    """With rates: input rows unmutated and empty input → empty list."""
    rates = LandedRates(duty_pct=0.5)
    rows = [{"price_usd": 100, "country": "BR"}]
    original = copy.deepcopy(rows)
    build_cost_report(rows, exchange_rate=2, rates=rates)
    assert rows == original
    assert build_cost_report([], rates=rates) == []
