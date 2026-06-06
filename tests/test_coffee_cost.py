"""Tests for the coffee landed-cost calculator (mocked, no network)."""

from __future__ import annotations

import pytest

from bst_coffee.coffee_cost import LANDED_MULTIPLIER, calculate_lak_cost
from bst_coffee.exchange_rate import LAST_KNOWN_RATE


def test_normal_case() -> None:
    assert calculate_lak_cost(100, exchange_rate=20000) == 2_300_000.0


def test_zero_price() -> None:
    assert calculate_lak_cost(0, exchange_rate=20000) == 0.0


def test_negative_price() -> None:
    with pytest.raises(ValueError):
        calculate_lak_cost(-10, exchange_rate=20000)


def test_api_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "bst_coffee.exchange_rate.get_usd_lak_rate", lambda: LAST_KNOWN_RATE
    )
    assert calculate_lak_cost(100, exchange_rate=None) == 100 * LAST_KNOWN_RATE * LANDED_MULTIPLIER
