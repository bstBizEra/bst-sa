"""Tests for the pure export cost build-up engine (#228) — no IO/FX/clock.

The pre-flight case (powers-of-two/quarters → exact in binary float) pins the
whole stack order: parchment ratio 1.25, Arabica, farm_gate_usd = 2.00 →
raw 2.50 → +hull 0.25 +grade 0.25 = 3.00 → ÷(1−0.25) = 4.00 → +pack 0.50
+wh 0.50 = 5.00 → ÷(1−0.50) = EXW 10.00 → +inland/clear/docs/border/transit/thc
(=2.00) = fob_before 12.00 → +levy 0.25×12 = 3.00 → FOB 15.00.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from bst_coffee.export_cost import (
    CONTAINER_KG,
    DEFAULT_BONDED_DELIVERY_USD,
    DEFAULT_CONVERSION,
    DEFAULT_TRANSIT_BINH_DUONG_USD,
    DEFAULT_TRANSIT_USD,
    DELIVERY_MODE_ORDER,
    DELIVERY_MODES,
    ExportParams,
    _addons_for,
    compare_delivery_modes,
    cost_breakdown,
    default_export_params,
    delivered_cost,
    delivered_cost_pure,
    exw_cost,
    fob_cost,
    max_farm_gate_for_margin,
)


def _preflight() -> ExportParams:
    return ExportParams(
        entry_point="parchment",
        coffee_type="arabica",
        conversion_ratio=1.25,
        reject_pct=0.25,
        wet_usd=99.0,  # parchment EXCLUDES wet → must NOT contribute
        hulling_usd=0.25,
        grading_usd=0.25,
        packaging_usd=0.50,
        warehousing_usd=0.50,
        margin=0.50,
        inland_usd=0.50,
        clearance_usd=0.25,
        docs_usd=0.25,
        border_usd=0.25,
        transit_usd=0.50,
        thc_usd=0.25,
        export_levy_pct=0.25,
    )


def test_full_stack_exact() -> None:
    bd = cost_breakdown(2.00, _preflight())
    assert bd["raw"] == 2.50
    assert bd["wet"] == 0.0  # parchment → wet not applied (despite 99.0)
    assert bd["processing_total"] == 0.50
    assert bd["pre_reject"] == 3.00
    assert bd["reject_adjusted"] == 4.00  # ÷(1−0.25)
    assert bd["exw_cost_base"] == 5.00
    assert bd["exw"] == 10.00  # ÷(1−0.50)
    assert bd["fob_before_levy"] == 12.00
    assert bd["export_levy"] == 3.00  # 0.25 × 12
    assert bd["fob"] == 15.00


def test_exw_fob_wrappers_match() -> None:
    p = _preflight()
    assert exw_cost(2.00, p) == 10.00
    assert fob_cost(2.00, p) == 15.00


@pytest.mark.parametrize(
    "entry, ctype, ratio",
    [
        ("cherry", "arabica", 5.5),
        ("cherry", "robusta", 5.0),
        ("natural", "arabica", 2.0),
        ("natural", "robusta", 2.0),
        ("parchment", "arabica", 1.25),
        ("green", "arabica", 1.0),
    ],
)
def test_conversion_per_entry_type(entry: str, ctype: str, ratio: float) -> None:
    p = ExportParams(
        entry_point=entry, coffee_type=ctype, conversion_ratio=ratio, reject_pct=0.0
    )
    assert cost_breakdown(2.0, p)["raw"] == 2.0 * ratio
    assert DEFAULT_CONVERSION[(entry, ctype)] == ratio


def test_stage_applicability() -> None:
    """All fees set; only the entry point's applicable stages contribute."""
    fees = {"wet_usd": 1.0, "hulling_usd": 1.0, "grading_usd": 1.0, "reject_pct": 0.0}

    def mk(e):
        return ExportParams(
            entry_point=e, coffee_type="arabica", conversion_ratio=1.0, **fees
        )

    assert (
        cost_breakdown(0.0, mk("cherry"))["processing_total"] == 3.0
    )  # wet+hull+grade
    assert cost_breakdown(0.0, mk("natural"))["processing_total"] == 2.0  # hull+grade
    assert cost_breakdown(0.0, mk("parchment"))["processing_total"] == 2.0
    assert cost_breakdown(0.0, mk("green"))["processing_total"] == 1.0  # grade only
    assert cost_breakdown(0.0, mk("cherry"))["wet"] == 1.0
    assert cost_breakdown(0.0, mk("green"))["wet"] == 0.0


def test_reject_divide() -> None:
    base = {
        "entry_point": "green",
        "coffee_type": "arabica",
        "conversion_ratio": 1.0,
        "grading_usd": 0.0,
        "margin": 0.0,
    }
    assert (
        cost_breakdown(1.0, ExportParams(reject_pct=0.5, **base))["reject_adjusted"]
        == 2.0
    )  # 1/(1−0.5)
    assert (
        cost_breakdown(1.0, ExportParams(reject_pct=0.0, **base))["reject_adjusted"]
        == 1.0
    )  # unchanged


def test_levy_zero_means_fob_equals_before() -> None:
    p0 = ExportParams(
        entry_point="green",
        coffee_type="arabica",
        conversion_ratio=1.0,
        reject_pct=0.0,
        margin=0.0,
        grading_usd=0.0,
        export_levy_pct=0.0,
    )
    bd0 = cost_breakdown(1.0, p0)
    assert bd0["export_levy"] == 0.0
    assert bd0["fob"] == bd0["fob_before_levy"]


@pytest.mark.parametrize(
    "kwargs",
    [
        {
            "entry_point": "cherryX",
            "coffee_type": "arabica",
            "conversion_ratio": 1.0,
            "reject_pct": 0.0,
        },
        {
            "entry_point": "cherry",
            "coffee_type": "liberica",
            "conversion_ratio": 1.0,
            "reject_pct": 0.0,
        },
        {
            "entry_point": "cherry",
            "coffee_type": "arabica",
            "conversion_ratio": 0.0,
            "reject_pct": 0.0,
        },
        {
            "entry_point": "cherry",
            "coffee_type": "arabica",
            "conversion_ratio": -1.0,
            "reject_pct": 0.0,
        },
        {
            "entry_point": "cherry",
            "coffee_type": "arabica",
            "conversion_ratio": 1.0,
            "reject_pct": 1.0,
        },
        {
            "entry_point": "cherry",
            "coffee_type": "arabica",
            "conversion_ratio": 1.0,
            "reject_pct": -0.1,
        },
        {
            "entry_point": "cherry",
            "coffee_type": "arabica",
            "conversion_ratio": 1.0,
            "reject_pct": 0.0,
            "margin": 1.0,
        },
        {
            "entry_point": "cherry",
            "coffee_type": "arabica",
            "conversion_ratio": 1.0,
            "reject_pct": 0.0,
            "export_levy_pct": 1.5,
        },
        {
            "entry_point": "cherry",
            "coffee_type": "arabica",
            "conversion_ratio": 1.0,
            "reject_pct": 0.0,
            "hulling_usd": -1.0,
        },
    ],
)
def test_validation_errors(kwargs: dict) -> None:
    with pytest.raises(ValueError):
        ExportParams(**kwargs)


def test_negative_farm_gate_raises() -> None:
    with pytest.raises(ValueError):
        cost_breakdown(-1.0, default_export_params("green", "arabica"))


def test_default_export_params_factory() -> None:
    p = default_export_params("cherry", "robusta")
    assert p.conversion_ratio == 5.0
    assert p.export_levy_pct == 0.0  # ⚠ default 0 (confirm with Lao Customs)
    assert p.margin == 0.20


def test_presentation_per_mt_and_container() -> None:
    bd = cost_breakdown(2.0, _preflight())
    assert bd["fob"] * 1000 == 15000.0  # USD/MT
    assert bd["fob"] * CONTAINER_KG == 15.0 * 19200  # per-container
    assert CONTAINER_KG == 19200.0


def test_replace_keeps_validation() -> None:
    """Overriding via dataclasses.replace re-runs __post_init__."""
    with pytest.raises(ValueError):
        replace(default_export_params("green", "arabica"), margin=1.0)


# --- #229: delivery-mode dimension -------------------------------------------


def _mode_preflight(delivery_mode: str, **over) -> ExportParams:
    """The §6 exact stack: exw == 10.00, add-ons inland .50/clear .25/docs .25/
    border .25/transit .50/thc .25/bonded .50, levy 0 — overridable per case."""
    base = {
        "entry_point": "parchment",
        "coffee_type": "arabica",
        "conversion_ratio": 1.25,
        "reject_pct": 0.25,
        "hulling_usd": 0.25,
        "grading_usd": 0.25,
        "packaging_usd": 0.50,
        "warehousing_usd": 0.50,
        "margin": 0.50,
        "inland_usd": 0.50,
        "clearance_usd": 0.25,
        "docs_usd": 0.25,
        "border_usd": 0.25,
        "transit_usd": 0.50,
        "thc_usd": 0.25,
        "bonded_delivery_usd": 0.50,
        "export_levy_pct": 0.0,
        "delivery_mode": delivery_mode,
    }
    base.update(over)
    return ExportParams(**base)


def test_addons_for_each_mode() -> None:
    """The applicability map: exw none; fob has thc not bonded; dap has bonded not thc."""
    assert _addons_for("exw") == ()
    assert _addons_for("fob_laem_chabang") == (
        "inland",
        "clearance",
        "docs",
        "border",
        "transit",
        "thc",
    )
    fob, dap = _addons_for("fob_laem_chabang"), _addons_for("dap_bonded_binh_duong")
    assert "thc" in fob and "bonded_delivery" not in fob
    assert "bonded_delivery" in dap and "thc" not in dap


def test_fob_mode_delivered_back_compat() -> None:
    """fob_laem_chabang delivered == 12.00 (== today's FOB); bonded excluded."""
    bd = cost_breakdown(2.00, _mode_preflight("fob_laem_chabang"))
    assert bd["exw"] == 10.00
    assert bd["delivered"] == 12.00
    assert bd["delivered"] == bd["fob"]  # alias holds
    assert bd["bonded_delivery"] == 0.0  # not applied in FOB mode


def test_dap_bonded_delivered_excludes_thc() -> None:
    """dap_bonded_binh_duong (transit .75) → 12.50; thc EXCLUDED even when thc_usd set."""
    bd = cost_breakdown(
        2.00, _mode_preflight("dap_bonded_binh_duong", transit_usd=0.75)
    )
    assert bd["exw"] == 10.00
    assert bd["delivered"] == 12.50  # 10 + .5+.25+.25+.25+.75+.50
    assert bd["thc"] == 0.0  # excluded despite thc_usd=0.25
    assert bd["bonded_delivery"] == 0.50  # applied
    assert bd["delivery_mode"] == "dap_bonded_binh_duong"


def test_exw_mode_delivered_equals_exw() -> None:
    """exw mode → no add-ons; delivered == exw == 10.00."""
    bd = cost_breakdown(2.00, _mode_preflight("exw"))
    assert bd["delivered"] == 10.00 == bd["exw"]
    assert bd["thc"] == 0.0 and bd["bonded_delivery"] == 0.0 and bd["transit"] == 0.0


def test_default_mode_breakdown_byte_identical() -> None:
    """The pre-#229 keys/values are unchanged for the default mode; fob/fob_cost intact."""
    p = _preflight()  # no delivery_mode → defaults to fob_laem_chabang
    bd = cost_breakdown(2.00, p)
    # The #228 values are exactly as before (test_full_stack_exact pins these).
    assert bd["exw"] == 10.00
    assert bd["fob_before_levy"] == 12.00
    assert bd["fob"] == 15.00
    # The new keys alias the old ones (back-compat).
    assert bd["fob_before_levy"] == bd["delivered_before_levy"]
    assert bd["fob"] == bd["delivered"]
    assert fob_cost(2.00, p) == 15.00
    assert delivered_cost(2.00, p) == bd["fob"]


def test_delivery_mode_validation() -> None:
    """A bad delivery_mode and a negative bonded_delivery_usd both raise ValueError."""
    common = {
        "entry_point": "green",
        "coffee_type": "arabica",
        "conversion_ratio": 1.0,
        "reject_pct": 0.0,
    }
    with pytest.raises(ValueError):
        ExportParams(delivery_mode="dap_bonded_da_nang", **common)
    with pytest.raises(ValueError):
        ExportParams(bonded_delivery_usd=-0.1, **common)


def test_delivered_cost_pure_is_margin_zero_delivered() -> None:
    """delivered_cost_pure == cost_breakdown(replace(margin=0))['delivered'] (#244)."""
    p = replace(default_export_params("green", "arabica"), margin=0.5)
    expected = cost_breakdown(2.00, replace(p, margin=0.0))["delivered"]
    assert delivered_cost_pure(2.00, p) == expected


def test_delivered_cost_pure_independent_of_margin() -> None:
    """The pure cost is the same whatever the cost-plus margin is set to."""
    base = default_export_params("green", "arabica")
    assert delivered_cost_pure(2.00, replace(base, margin=0.5)) == delivered_cost_pure(
        2.00, replace(base, margin=0.2)
    )
    # ...and strictly below the cost-plus delivered (which marks the cost up).
    assert delivered_cost_pure(2.00, base) < delivered_cost(2.00, base)


def test_delivered_cost_pure_respects_delivery_mode() -> None:
    """The pure cost follows delivery_mode — DAP-bonded ≠ FOB (different add-ons)."""
    fob = default_export_params("green", "arabica", "fob_laem_chabang")
    dap = default_export_params("green", "arabica", "dap_bonded_binh_duong")
    assert delivered_cost_pure(2.00, fob) != delivered_cost_pure(2.00, dap)


def test_default_export_params_seeds_mode_routes() -> None:
    """default_export_params(..., mode) seeds the BD transit + bonded defaults."""
    fob = default_export_params("green", "arabica")  # defaulted mode
    assert fob.delivery_mode == "fob_laem_chabang"
    assert fob.transit_usd == DEFAULT_TRANSIT_USD
    dap = default_export_params("green", "arabica", "dap_bonded_binh_duong")
    assert dap.delivery_mode == "dap_bonded_binh_duong"
    assert dap.transit_usd == DEFAULT_TRANSIT_BINH_DUONG_USD
    assert dap.bonded_delivery_usd == DEFAULT_BONDED_DELIVERY_USD
    assert "dap_bonded_binh_duong" in DELIVERY_MODES


# --- #257: compare_delivery_modes + DELIVERY_MODE_ORDER -----------------------


def _compare_preflight() -> ExportParams:
    """Exact pre-flight: at margin 0, delivered = exw 2.00 / fob 2.50 / dap 2.75.

    green/arabica, conversion 1.0, no reject/processing/pack/wh, margin 0 → exw_cost_base
    = raw 2.00; +inland 0.50 → FOB 2.50; +inland 0.50 +bonded 0.25 (no thc) → DAP 2.75.
    """
    return ExportParams(
        entry_point="green",
        coffee_type="arabica",
        conversion_ratio=1.0,
        reject_pct=0.0,
        grading_usd=0.0,
        packaging_usd=0.0,
        warehousing_usd=0.0,
        margin=0.0,
        inland_usd=0.50,
        clearance_usd=0.0,
        docs_usd=0.0,
        border_usd=0.0,
        transit_usd=0.0,
        thc_usd=0.0,
        bonded_delivery_usd=0.25,
        export_levy_pct=0.0,
    )


def test_delivery_mode_order_is_canonical() -> None:
    """The order tuple is least→most service, and its frozenset equals DELIVERY_MODES."""
    assert DELIVERY_MODE_ORDER == ("exw", "fob_laem_chabang", "dap_bonded_binh_duong")
    # Guards future mode additions: a new mode forces updating the order tuple.
    assert frozenset(DELIVERY_MODE_ORDER) == DELIVERY_MODES


def test_compare_delivery_modes_keys_and_order() -> None:
    """Keys are exactly DELIVERY_MODE_ORDER, in that insertion order (deterministic)."""
    result = compare_delivery_modes(2.00, _compare_preflight())
    assert list(result.keys()) == list(DELIVERY_MODE_ORDER)


def test_compare_delivery_modes_value_identity() -> None:
    """Each value == cost_breakdown(replace(p, delivery_mode=m))['delivered'] — reuse, no new math."""
    p = _compare_preflight()
    result = compare_delivery_modes(2.00, p)
    for m in DELIVERY_MODE_ORDER:
        assert (
            result[m] == cost_breakdown(2.00, replace(p, delivery_mode=m))["delivered"]
        )


def test_compare_delivery_modes_exact_preflight() -> None:
    """The exact pre-flight prices: exw 2.00 / fob 2.50 / dap 2.75 (delivered, margin 0)."""
    result = compare_delivery_modes(2.00, _compare_preflight())
    assert result["exw"] == 2.00
    assert result["fob_laem_chabang"] == 2.50
    assert result["dap_bonded_binh_duong"] == 2.75


def test_compare_delivery_modes_independent_of_params_mode() -> None:
    """The input p.delivery_mode is irrelevant — each mode is re-derived."""
    p = _compare_preflight()
    assert compare_delivery_modes(2.00, replace(p, delivery_mode="exw")) == (
        compare_delivery_modes(2.00, replace(p, delivery_mode="dap_bonded_binh_duong"))
    )


# --- #259: max_farm_gate_for_margin (the buying-side ceiling) -----------------


def _breakeven_preflight() -> ExportParams:
    """Exact affine pre-flight (exw): delivered_cost_pure(fg) = 2·fg + 1.

    green/arabica, conversion 2.0, reject 0, levy 0, exw (no add-ons), grading 0.5 +
    packaging 0.3 + warehousing 0.2 = intercept b 1.0; slope a = 2.0/(1−0) = 2.0.
    → at price 4.0, target 0.5: max_cost 2.0 → max_fg (2.0−1.0)/2.0 = 0.5.
    """
    return ExportParams(
        entry_point="green",
        coffee_type="arabica",
        conversion_ratio=2.0,
        reject_pct=0.0,
        grading_usd=0.5,
        packaging_usd=0.3,
        warehousing_usd=0.2,
        margin=0.0,
        export_levy_pct=0.0,
        delivery_mode="exw",
    )


def test_max_farm_gate_preflight_and_roundtrip() -> None:
    """The exact pre-flight: max_fg == 0.5, and the cost at it hits the cost ceiling."""
    p = _breakeven_preflight()
    max_fg = max_farm_gate_for_margin(0.5, 4.0, p)
    assert max_fg == 0.5
    # round-trip: delivered cost at the answer == price × (1 − target_margin).
    assert delivered_cost_pure(max_fg, p) == 4.0 * (1 - 0.5)


def test_max_farm_gate_two_point_recovery() -> None:
    """The affine endpoints: cost(0) = b = 1.0, cost(1) = 3.0 → slope a = 2.0."""
    p = _breakeven_preflight()
    b = delivered_cost_pure(0.0, p)
    assert b == 1.0
    assert delivered_cost_pure(1.0, p) - b == 2.0


def test_max_farm_gate_infeasible_returns_negative() -> None:
    """An unreachable target → a NEGATIVE max_fg (no raise; the caller decides UX)."""
    # target 0.875 → max_cost 4·0.125 = 0.5 < intercept 1.0 → (0.5 − 1.0)/2.0 = −0.25.
    # (0.875/0.125/0.25 are binary-exact, unlike e.g. 0.9.)
    assert max_farm_gate_for_margin(0.875, 4.0, _breakeven_preflight()) == -0.25


@pytest.mark.parametrize(
    "target, price",
    [(1.0, 4.0), (-0.1, 4.0), (0.5, 0.0), (0.5, -1.0)],
)
def test_max_farm_gate_contract_raises(target: float, price: float) -> None:
    """target_margin ∉ [0,1) or price ≤ 0 → ValueError (contract violation)."""
    with pytest.raises(ValueError):
        max_farm_gate_for_margin(target, price, _breakeven_preflight())


def test_max_farm_gate_mode_dependence() -> None:
    """The intercept (add-ons) is mode-dependent → max_fg differs by delivery_mode."""
    p = replace(
        _breakeven_preflight(), inland_usd=0.1
    )  # fob applies inland; exw does not
    exw = max_farm_gate_for_margin(0.5, 4.0, replace(p, delivery_mode="exw"))
    fob = max_farm_gate_for_margin(
        0.5, 4.0, replace(p, delivery_mode="fob_laem_chabang")
    )
    assert exw != fob
    assert exw > fob  # fob carries the extra inland → less headroom for the farm-gate


def test_delivered_cost_pure_is_affine() -> None:
    """The forward-check's basis: cost(2) == 2a + b == 5.0 (exact)."""
    assert delivered_cost_pure(2.0, _breakeven_preflight()) == 5.0
