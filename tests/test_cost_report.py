"""Tests for the batch cost report (no network)."""

from __future__ import annotations

import copy

import pytest

from bst_coffee.coffee_cost import LANDED_MULTIPLIER
from bst_coffee.cost_report import build_cost_report


def test_normal_batch() -> None:
    rows = [{"price_usd": 100}, {"price_usd": 200}, {"price_usd": 50}]
    out = build_cost_report(rows, exchange_rate=20000)
    assert len(out) == len(rows)
    for original, reported in zip(rows, out):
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
