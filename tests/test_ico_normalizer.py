"""Tests for the ICO unit normalizer (cents/lb → USD/kg)."""

from __future__ import annotations

import pytest

from bst_coffee.ico_normalizer import LB_PER_KG, cents_per_lb_to_usd_per_kg


def test_normal_case() -> None:
    assert cents_per_lb_to_usd_per_kg(100) == pytest.approx(2.2046226218, abs=1e-6)


def test_zero_price() -> None:
    assert cents_per_lb_to_usd_per_kg(0) == 0.0


def test_negative_price() -> None:
    with pytest.raises(ValueError):
        cents_per_lb_to_usd_per_kg(-5)


def test_constant_used() -> None:
    price = 137.5
    assert cents_per_lb_to_usd_per_kg(price) == (price / 100) * LB_PER_KG
