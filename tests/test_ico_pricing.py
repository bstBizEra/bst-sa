"""Tests for the pure ICO-benchmark pricing core (#244) — no IO/FX/clock.

Binary-exactness note: the headline −0.30 differential (×0.70) is NOT exact in
binary float, so it is asserted against the **same** ``ico × (1 + diff)``
computation, never a ``0.70`` literal (per the build directive). The exact-value
asserts use binary-friendly numbers (Robusta 4000 → 4.0; diff −0.25 → ×0.75).
"""

from __future__ import annotations

import inspect

import pytest

from bst_coffee import ico_pricing
from bst_coffee.ico_normalizer import cents_per_lb_to_usd_per_kg
from bst_coffee.ico_pricing import (
    DEFAULT_ICO_DIFFERENTIAL,
    ico_to_usd_per_kg,
    margin_of,
    realized_price,
)


def test_ico_to_usd_robusta_usd_mt_exact() -> None:
    """Robusta London USD/MT → USD/kg is /1000 (4000 → 4.0, binary-exact)."""
    assert ico_to_usd_per_kg(4000.0, "usd_mt") == 4.0
    assert ico_to_usd_per_kg(0.0, "usd_mt") == 0.0


def test_ico_to_usd_arabica_usc_lb_reuses_normalizer() -> None:
    """Arabica ICE 'C' USc/lb reuses cents_per_lb_to_usd_per_kg (identity, exact)."""
    assert ico_to_usd_per_kg(200.0, "usc_lb") == cents_per_lb_to_usd_per_kg(200.0)


def test_ico_to_usd_negative_value_raises() -> None:
    """A negative benchmark value raises ValueError in either unit."""
    with pytest.raises(ValueError):
        ico_to_usd_per_kg(-1.0, "usd_mt")
    with pytest.raises(ValueError):
        ico_to_usd_per_kg(-1.0, "usc_lb")


def test_ico_to_usd_bad_unit_raises() -> None:
    with pytest.raises(ValueError):
        ico_to_usd_per_kg(100.0, "usd_lb")


def test_realized_price_exact_and_identity() -> None:
    """×0.75 is exact; the default −0.30 is asserted via the same ico×(1+diff) form."""
    assert realized_price(4.0, -0.25) == 3.0  # ×0.75 exact
    ico = ico_to_usd_per_kg(4000.0, "usd_mt")  # 4.0
    # NOT a 0.70 literal — the same computation realized_price performs.
    assert realized_price(ico, -0.30) == ico * (1 + -0.30)
    # The default differential is DEFAULT_ICO_DIFFERENTIAL.
    assert realized_price(ico) == realized_price(ico, DEFAULT_ICO_DIFFERENTIAL)
    assert DEFAULT_ICO_DIFFERENTIAL == -0.30


def test_margin_of_exact() -> None:
    """(per_kg, pct) = (price − cost, (price − cost)/price); 3.0 over 2.25 → (0.75, 0.25)."""
    assert margin_of(3.0, 2.25) == (0.75, 0.25)


def test_margin_of_equal_is_zero() -> None:
    assert margin_of(2.0, 2.0) == (0.0, 0.0)


def test_margin_of_negative_is_honest() -> None:
    """cost > price → a NEGATIVE margin (the 'selling below cost' signal), not clamped."""
    per_kg, pct = margin_of(2.0, 3.0)
    assert per_kg == -1.0
    assert pct < 0


def test_margin_of_zero_price_guard() -> None:
    """price = 0 → pct 0.0 (no ZeroDivisionError); per_kg is the honest −cost."""
    per_kg, pct = margin_of(0.0, 1.5)
    assert pct == 0.0
    assert per_kg == -1.5


def test_module_is_pure() -> None:
    """Static guard: the pricing core imports nothing IO and calls no IO/clock tokens."""
    source = inspect.getsource(ico_pricing)
    for tok in (
        "open(",
        "subprocess",
        "socket",
        "urllib",
        "requests",
        "datetime",
        "time.",
        ".read_text",
        ".write_text",
        "Path(",
    ):
        assert tok not in source, tok
