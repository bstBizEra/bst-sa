"""Tests for pipeline.compute_selling_price — issue #100."""

import pathlib

import pytest

from bst_coffee.pipeline import compute_selling_price
from bst_coffee.selling_price import DEFAULT_MARGIN


def test_full_pipeline_defaults() -> None:
    from bst_coffee.coffee_cost import calculate_lak_cost
    from bst_coffee.ico_normalizer import cents_per_lb_to_usd_per_kg
    from bst_coffee.selling_price import suggest_retail_price

    expected = suggest_retail_price(
        calculate_lak_cost(cents_per_lb_to_usd_per_kg(200.0)),
        margin_pct=DEFAULT_MARGIN,
    )
    assert compute_selling_price(200.0) == expected


def test_override_rate() -> None:
    result_default = compute_selling_price(200.0)
    result_explicit = compute_selling_price(200.0, exchange_rate=21500.0)
    # LAST_KNOWN_RATE is 21500.0 so both should match
    assert result_default == result_explicit


def test_override_margin() -> None:
    default_result = compute_selling_price(200.0, margin=DEFAULT_MARGIN)
    higher_margin = compute_selling_price(200.0, margin=0.40)
    assert higher_margin > default_result


def test_negative_input_raises() -> None:
    with pytest.raises(ValueError):
        compute_selling_price(-1.0)


def test_no_formula_in_pipeline() -> None:
    src = pathlib.Path(__file__).parent.parent / "src" / "bst_coffee" / "pipeline.py"
    text = src.read_text(encoding="utf-8")
    import re

    # Allow 0 and 1 (comparison literals); reject any other numeric constant
    forbidden = re.findall(r"\b(?!0\b|1\b)\d+(?:\.\d+)?\b", text)
    assert not forbidden, f"Numeric literals found in pipeline.py: {forbidden}"
