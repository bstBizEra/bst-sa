"""Tests for the USD→LAK exchange-rate provider (mocked, no network)."""

from __future__ import annotations

import pytest

from bst_coffee.exchange_rate import LAST_KNOWN_RATE, get_usd_lak_rate


def test_live_rate() -> None:
    assert get_usd_lak_rate(fetcher=lambda: 21500.0) == 21500.0


def test_timeout_fallback() -> None:
    def boom() -> float:
        raise TimeoutError("network down")

    assert get_usd_lak_rate(fetcher=boom) == LAST_KNOWN_RATE


def test_bad_value_fallback() -> None:
    assert get_usd_lak_rate(fetcher=lambda: 0) == LAST_KNOWN_RATE


def test_default_no_fetcher() -> None:
    rate = get_usd_lak_rate()
    assert rate > 0
