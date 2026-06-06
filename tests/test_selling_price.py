"""Tests for the gross-margin retail-price calculator."""

from __future__ import annotations

import pytest

from bst_coffee.selling_price import DEFAULT_MARGIN, suggest_retail_price


def test_normal_case() -> None:
    assert suggest_retail_price(100000, 0.30) == 100000 / (1 - 0.30)


def test_zero_cost() -> None:
    assert suggest_retail_price(0, 0.30) == 0.0


def test_negative_cost() -> None:
    with pytest.raises(ValueError):
        suggest_retail_price(-1, 0.30)


@pytest.mark.parametrize("bad_margin", [1.0, -0.1])
def test_invalid_margin(bad_margin: float) -> None:
    with pytest.raises(ValueError):
        suggest_retail_price(100000, bad_margin)


def test_default_margin() -> None:
    assert suggest_retail_price(100000) == 100000 / (1 - DEFAULT_MARGIN)
