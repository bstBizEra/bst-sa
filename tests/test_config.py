"""Tests for the pure TOML rates-config core (#222) — parse + resolve, no IO."""

from __future__ import annotations

import pytest

from bst_coffee.coffee_cost import DEFAULT_DUTY_BY_TYPE, default_landed_rates
from bst_coffee.config import ConfigValues, parse_config, resolve_settings
from bst_coffee.selling_price import DEFAULT_MARGIN

_EMPTY = ConfigValues(landed={}, coffee_type=None, margin=None)


# --- parse_config ---------------------------------------------------------


def test_parse_valid_full_config() -> None:
    """A full valid config normalizes to the expected ConfigValues."""
    cfg = parse_config(
        {
            "report": {"coffee_type": "roasted", "margin": 0.25},
            "landed": {"freight_usd": 0.4, "duty_pct": 0.07, "vat_pct": 0.1},
        }
    )
    assert cfg.coffee_type == "roasted"
    assert cfg.margin == 0.25
    assert cfg.landed == {"freight_usd": 0.4, "duty_pct": 0.07, "vat_pct": 0.1}


def test_unknown_landed_key_raises() -> None:
    """An unknown [landed] key (typo) is rejected, naming the key."""
    with pytest.raises(ValueError, match="duty_pec"):
        parse_config({"landed": {"duty_pec": 0.5}})


def test_unknown_report_key_raises() -> None:
    """An unknown [report] key is rejected, naming the key."""
    with pytest.raises(ValueError, match="margn"):
        parse_config({"report": {"margn": 0.3}})


def test_unknown_top_level_table_ignored() -> None:
    """An unknown top-level table (future [release]) is ignored — forward-compat.

    (#226 validated this design end-to-end: the formerly-unknown [fx] is now a
    recognized table — see the [fx] tests below.)
    """
    cfg = parse_config({"release": {"sign": True}, "landed": {"duty_pct": 0.05}})
    assert cfg.landed == {"duty_pct": 0.05}
    assert cfg.coffee_type is None and cfg.margin is None


def test_int_coerced_to_float() -> None:
    """An int rate is coerced to float."""
    cfg = parse_config({"landed": {"freight_usd": 1}})
    assert cfg.landed["freight_usd"] == 1.0
    assert isinstance(cfg.landed["freight_usd"], float)


@pytest.mark.parametrize("bad", [True, "0.3", "lots"])
def test_bool_or_str_numeric_raises(bad: object) -> None:
    """A bool or str for a numeric [landed] field is rejected (bool is not a rate)."""
    with pytest.raises(ValueError):
        parse_config({"landed": {"duty_pct": bad}})


def test_bad_margin_type_raises() -> None:
    """A non-numeric margin is rejected."""
    with pytest.raises(ValueError):
        parse_config({"report": {"margin": "high"}})


def test_coffee_type_invalid_raises() -> None:
    """An out-of-choice coffee_type is rejected."""
    with pytest.raises(ValueError, match="coffee_type"):
        parse_config({"report": {"coffee_type": "blue"}})


def test_coffee_type_roasted_ok() -> None:
    """A valid coffee_type is accepted."""
    assert parse_config({"report": {"coffee_type": "roasted"}}).coffee_type == "roasted"


# --- #226: [fx] table (FX-cache TTL) --------------------------------------


def test_fx_ttl_seconds_parsed() -> None:
    """[fx].ttl_seconds is parsed onto ConfigValues.fx_ttl_seconds (int → float)."""
    assert parse_config({"fx": {"ttl_seconds": 3600}}).fx_ttl_seconds == 3600.0


def test_fx_ttl_seconds_absent_is_none() -> None:
    """No [fx] table → fx_ttl_seconds is None (CLI uses DEFAULT_TTL_SECONDS)."""
    assert parse_config({}).fx_ttl_seconds is None


def test_unknown_fx_key_raises() -> None:
    """An unknown [fx] key is rejected, naming it (same discipline as [landed])."""
    with pytest.raises(ValueError, match="provider"):
        parse_config({"fx": {"provider": "bcel"}})


def test_fx_ttl_non_numeric_raises() -> None:
    """A non-numeric [fx].ttl_seconds is rejected."""
    with pytest.raises(ValueError):
        parse_config({"fx": {"ttl_seconds": "six hours"}})


def test_fx_ttl_non_positive_raises() -> None:
    """A zero/negative [fx].ttl_seconds is rejected (must be positive)."""
    with pytest.raises(ValueError, match="positive"):
        parse_config({"fx": {"ttl_seconds": 0}})


# --- #228: [processing] / [export] tables + resolve_export_params ---------


def test_processing_export_parsed() -> None:
    """[processing]/[export] known keys are parsed (int → float)."""
    cfg = parse_config(
        {
            "processing": {"wet": 0.2, "hulling": 1},
            "export": {"reject_pct": 0.08, "margin": 0.25},
        }
    )
    assert cfg.processing == {"wet": 0.2, "hulling": 1.0}
    assert cfg.export == {"reject_pct": 0.08, "margin": 0.25}


def test_unknown_processing_key_raises() -> None:
    with pytest.raises(ValueError, match="polishing"):
        parse_config({"processing": {"polishing": 0.1}})


def test_unknown_export_key_raises() -> None:
    with pytest.raises(ValueError, match="freight"):
        parse_config({"export": {"freight": 0.1}})


def test_resolve_export_params_precedence() -> None:
    """resolve_export_params applies flag > config > entry×type default."""
    from bst_coffee.config import resolve_export_params
    from bst_coffee.export_cost import default_export_params

    cfg = parse_config(
        {"export": {"reject_pct": 0.1, "margin": 0.3}, "processing": {"hulling": 0.5}}
    )
    # config applied when no flag; an untouched field keeps the entry×type default.
    p = resolve_export_params(cfg, entry_point="cherry", coffee_type="arabica")
    assert (p.reject_pct, p.margin, p.hulling_usd) == (0.1, 0.3, 0.5)
    assert (
        p.conversion_ratio
        == default_export_params("cherry", "arabica").conversion_ratio
    )
    # a flag overrides config.
    p2 = resolve_export_params(
        cfg, entry_point="cherry", coffee_type="arabica", reject_pct=0.2
    )
    assert p2.reject_pct == 0.2
    # default when neither flag nor config.
    p3 = resolve_export_params(
        parse_config({}), entry_point="green", coffee_type="arabica"
    )
    assert p3.margin == default_export_params("green", "arabica").margin


# --- #229: [export].delivery_mode + bonded_delivery ----------------------


def test_export_delivery_mode_parsed_and_validated() -> None:
    """[export].delivery_mode is a validated string kept off the numeric export dict."""
    cfg = parse_config(
        {"export": {"delivery_mode": "dap_bonded_binh_duong", "bonded_delivery": 0.04}}
    )
    assert cfg.export_delivery_mode == "dap_bonded_binh_duong"
    assert cfg.export == {"bonded_delivery": 0.04}  # numeric key stays; mode does not
    assert parse_config({}).export_delivery_mode is None


def test_export_delivery_mode_invalid_raises() -> None:
    with pytest.raises(ValueError, match="delivery_mode"):
        parse_config({"export": {"delivery_mode": "dap_bonded_da_nang"}})


def test_resolve_delivery_mode_precedence() -> None:
    """delivery_mode resolves flag > config > default, and seeds the per-route transit."""
    from bst_coffee.config import resolve_export_params
    from bst_coffee.export_cost import (
        DEFAULT_TRANSIT_BINH_DUONG_USD,
        DEFAULT_TRANSIT_USD,
    )

    # config sets the mode → resolve uses it (and its BD-route transit default).
    cfg = parse_config({"export": {"delivery_mode": "dap_bonded_binh_duong"}})
    p = resolve_export_params(cfg, entry_point="green", coffee_type="arabica")
    assert p.delivery_mode == "dap_bonded_binh_duong"
    assert p.transit_usd == DEFAULT_TRANSIT_BINH_DUONG_USD
    # a flag overrides config.
    p2 = resolve_export_params(
        cfg, entry_point="green", coffee_type="arabica", delivery_mode="exw"
    )
    assert p2.delivery_mode == "exw"
    # default when neither flag nor config; --bonded-delivery flag still overrides.
    p3 = resolve_export_params(
        parse_config({}),
        entry_point="green",
        coffee_type="arabica",
        bonded_delivery=0.09,
    )
    assert p3.delivery_mode == "fob_laem_chabang"
    assert p3.transit_usd == DEFAULT_TRANSIT_USD
    assert p3.bonded_delivery_usd == 0.09


# --- #244: [export].ico_differential -------------------------------------


def test_export_ico_differential_parsed() -> None:
    """[export].ico_differential is a numeric [export] key (int/float coerced)."""
    cfg = parse_config({"export": {"ico_differential": -0.25}})
    assert cfg.export == {"ico_differential": -0.25}


def test_resolve_ico_differential_precedence() -> None:
    """ico_differential resolves flag > config > default (-0.30)."""
    from bst_coffee.config import resolve_export_params
    from bst_coffee.export_cost import DEFAULT_ICO_DIFFERENTIAL

    cfg = parse_config({"export": {"ico_differential": -0.25}})
    # config applied when no flag.
    p = resolve_export_params(cfg, entry_point="green", coffee_type="arabica")
    assert p.ico_differential == -0.25
    # a flag overrides config.
    p2 = resolve_export_params(
        cfg, entry_point="green", coffee_type="arabica", ico_differential=-0.4
    )
    assert p2.ico_differential == -0.4
    # default when neither flag nor config.
    p3 = resolve_export_params(
        parse_config({}), entry_point="green", coffee_type="arabica"
    )
    assert p3.ico_differential == DEFAULT_ICO_DIFFERENTIAL == -0.30


# --- resolve_settings: precedence flag > config > #220 default ------------


def test_empty_config_is_220_defaults() -> None:
    """No config, no flags → the #220 green defaults + DEFAULT_MARGIN."""
    rates, margin, ctype = resolve_settings(_EMPTY)
    assert rates == default_landed_rates("green")
    assert margin == DEFAULT_MARGIN
    assert ctype == "green"


def test_config_only_applied() -> None:
    """Config values (no flags) overlay the type base; untouched fields keep defaults."""
    cfg = ConfigValues(landed={"duty_pct": 0.07}, coffee_type="roasted", margin=0.2)
    rates, margin, ctype = resolve_settings(cfg)
    assert ctype == "roasted"
    assert rates.duty_pct == 0.07  # config overlaid the roasted base
    assert rates.vat_pct == default_landed_rates("roasted").vat_pct  # untouched default
    assert margin == 0.2


def test_precedence_rate_field() -> None:
    """A rate field resolves flag > config > default."""
    cfg = ConfigValues(landed={"duty_pct": 0.07}, coffee_type=None, margin=None)
    assert resolve_settings(cfg, duty_pct=0.2)[0].duty_pct == 0.2  # flag wins
    assert resolve_settings(cfg)[0].duty_pct == 0.07  # config wins over default
    assert (
        resolve_settings(_EMPTY)[0].duty_pct == default_landed_rates("green").duty_pct
    )


def test_precedence_margin() -> None:
    """Margin resolves flag > config > DEFAULT_MARGIN."""
    cfg = ConfigValues(landed={}, coffee_type=None, margin=0.2)
    assert resolve_settings(cfg, margin=0.4)[1] == 0.4
    assert resolve_settings(cfg)[1] == 0.2
    assert resolve_settings(_EMPTY)[1] == DEFAULT_MARGIN


def test_precedence_coffee_type_and_duty_follows_type() -> None:
    """coffee_type resolves flag > config > 'green'; the duty default follows it."""
    cfg = ConfigValues(landed={}, coffee_type="green", margin=None)
    rates, _, ctype = resolve_settings(cfg, coffee_type="roasted")  # flag wins
    assert ctype == "roasted"
    assert rates.duty_pct == DEFAULT_DUTY_BY_TYPE["roasted"]
    rates, _, ctype = resolve_settings(cfg)  # config when no flag
    assert ctype == "green"
    assert rates.duty_pct == DEFAULT_DUTY_BY_TYPE["green"]


def test_config_out_of_range_rate_raises_via_post_init() -> None:
    """parse accepts a valid float; resolve rejects an out-of-[0,1) rate via __post_init__."""
    cfg = parse_config({"landed": {"duty_pct": 1.5}})  # 1.5 is a valid float → parses
    with pytest.raises(ValueError):
        resolve_settings(cfg)  # LandedRates.__post_init__ rejects 1.5
