"""Tests for the coffee landed-cost calculator (mocked, no network)."""

from __future__ import annotations

import pytest

from bst_coffee.coffee_cost import (
    DEFAULT_DUTY_BY_TYPE,
    LANDED_MULTIPLIER,
    LandedRates,
    calculate_lak_cost,
    default_landed_rates,
    landed_breakdown,
    landed_cost_usd,
)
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
    assert (
        calculate_lak_cost(100, exchange_rate=None)
        == 100 * LAST_KNOWN_RATE * LANDED_MULTIPLIER
    )


# --- #220: itemized configurable landed-cost model ------------------------
#
# Pre-flight (exact in binary float): FOB=64, freight_usd=16, insurance_pct=0.25,
# duty_pct=0.5, vat_pct=0.25, handling_usd=0.5 → subtotal1=80 → insurance=20 →
# CIF=100 → duty=50 → duty-paid=150 → VAT=37.5 → +handling 0.5 → landed=188.0.
_STACK_RATES = LandedRates(
    freight_usd=16, insurance_pct=0.25, duty_pct=0.5, vat_pct=0.25, handling_usd=0.5
)


@pytest.mark.parametrize(
    "rates",
    [
        LandedRates(freight_usd=10),
        LandedRates(freight_pct=0.1),
        LandedRates(insurance_pct=0.1),
        LandedRates(duty_pct=0.1),
        LandedRates(vat_pct=0.1),
        LandedRates(handling_usd=10),
        LandedRates(handling_pct=0.1),
    ],
)
def test_each_component_isolated(rates: LandedRates) -> None:
    """With FOB=100 and exactly one 10%/$10 component (others 0), landed == 110."""
    assert landed_cost_usd(100.0, rates) == 110.0


def test_full_stack_order_exact() -> None:
    """The pinned FOB→CIF→duty→VAT→handling stack yields exactly 188.0."""
    assert landed_cost_usd(64.0, _STACK_RATES) == 188.0
    assert calculate_lak_cost(64.0, exchange_rate=1, rates=_STACK_RATES) == 188.0


def test_vat_compounds_on_duty_paid_not_cif() -> None:
    """VAT base is duty-paid, not CIF: cif=100, duty=50, dp=150, vat=0.5*150=75 → 225."""
    rates = LandedRates(duty_pct=0.5, vat_pct=0.5)
    assert landed_cost_usd(100.0, rates) == 225.0  # 200.0 if VAT were on CIF


def test_back_compat_rates_none_is_legacy() -> None:
    """rates=None reproduces the legacy × LANDED_MULTIPLIER exactly (ISSUE-001)."""
    assert (
        calculate_lak_cost(100, exchange_rate=20000) == 100 * 20000 * LANDED_MULTIPLIER
    )
    assert (
        calculate_lak_cost(100, exchange_rate=20000, rates=None)
        == 100 * 20000 * LANDED_MULTIPLIER
    )


def test_itemized_via_calculate_lak_cost() -> None:
    """calculate_lak_cost with rates == landed_cost_usd(fob, rates) * rate."""
    assert calculate_lak_cost(64.0, exchange_rate=2, rates=_STACK_RATES) == (
        landed_cost_usd(64.0, _STACK_RATES) * 2
    )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"freight_usd": -1},
        {"handling_usd": -0.5},
        {"insurance_pct": -0.1},
        {"duty_pct": 1.0},
        {"vat_pct": 1.5},
        {"freight_pct": 1.0},
    ],
)
def test_landed_rates_validation(kwargs: dict) -> None:
    """Negative field or _pct >= 1 → ValueError in __post_init__."""
    with pytest.raises(ValueError):
        LandedRates(**kwargs)


def test_negative_fob_raises() -> None:
    """A negative FOB is rejected by both pure entry points."""
    with pytest.raises(ValueError):
        landed_cost_usd(-1.0, LandedRates())
    with pytest.raises(ValueError):
        landed_breakdown(-1.0, LandedRates())


def test_all_zero_rates_is_fob() -> None:
    """All-zero rates (superset baseline) → landed == FOB; fob=0 → 0.0."""
    assert landed_cost_usd(100.0, LandedRates()) == 100.0
    assert landed_cost_usd(0.0, LandedRates()) == 0.0
    assert calculate_lak_cost(0.0, exchange_rate=20000, rates=LandedRates()) == 0.0


def test_default_duty_by_type_and_helper() -> None:
    """green/roasted duty defaults + the default-rates helper (other fields type-independent)."""
    assert DEFAULT_DUTY_BY_TYPE["green"] == 0.05
    assert DEFAULT_DUTY_BY_TYPE["roasted"] == 0.20
    green = default_landed_rates("green")
    assert green.duty_pct == 0.05
    assert (
        green.vat_pct,
        green.freight_usd,
        green.insurance_pct,
        green.handling_usd,
    ) == (
        0.10,
        0.30,
        0.01,
        0.10,
    )
    roasted = default_landed_rates("roasted")
    assert roasted.duty_pct == 0.20
    # VAT / freight / insurance / handling are the same for both types.
    assert roasted.vat_pct == green.vat_pct
    assert roasted.freight_usd == green.freight_usd
    assert roasted.insurance_pct == green.insurance_pct
    assert roasted.handling_usd == green.handling_usd


def test_landed_breakdown_keys_and_values() -> None:
    """landed_breakdown exposes every stage of the stack with the exact values."""
    bd = landed_breakdown(64.0, _STACK_RATES)
    assert set(bd) == {
        "fob",
        "freight",
        "insurance",
        "cif",
        "duty",
        "duty_paid",
        "vat",
        "handling",
        "landed",
    }
    assert bd["fob"] == 64.0
    assert bd["freight"] == 16.0
    assert bd["insurance"] == 20.0
    assert bd["cif"] == 100.0
    assert bd["duty"] == 50.0
    assert bd["duty_paid"] == 150.0
    assert bd["vat"] == 37.5
    assert bd["handling"] == 0.5
    assert bd["landed"] == 188.0
