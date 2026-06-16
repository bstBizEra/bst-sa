"""Export cost build-up model (#228): farm-gate → processing → EXW → FOB (USD/kg green).

The product's real direction — the operator is an **exporter** (buy from farmers →
hire factories to process → export green), so this replaces the #220 *import*
landed-cost direction (kept as legacy). Same engine pattern as #220: a frozen
:class:`ExportParams` rate/params dataclass + PURE functions over (price, params),
with **no IO / FX / clock in the core** — the FX value (LAK→USD) is applied in the
CLI shell before the core ever sees a USD price, exactly like
``landed_breakdown(fob_usd, rates)``.

The pinned stack (all USD/kg green; see :func:`cost_breakdown`):

    raw = farm_gate_usd × conversion_ratio          (purchased kg per 1 kg green)
    + applicable processing (wet / hulling / grading, by entry point)
    = pre_reject
    ÷ (1 − reject_pct)                               (rejects spread over sellable kg)
    + packaging + warehousing
    = exw_cost_base
    ÷ (1 − margin)                                   (exporter gate price — reuse #218)
    = EXW
    + inland + clearance + docs + border + transit + thc
    = fob_before_levy
    + export_levy_pct × fob_before_levy              (DEFAULT 0 — ⚠ confirm; see the docs)
    = FOB

All reference numbers are **labeled estimates, overridable** — see
``docs/research/coffee-export-cost-model.md``.
"""

from __future__ import annotations

from dataclasses import dataclass, fields, replace

from bst_coffee.ico_pricing import DEFAULT_ICO_DIFFERENTIAL  # #244 pricing differential
from bst_coffee.selling_price import suggest_retail_price  # #218 margin formula, reused

# --- valid selectors -------------------------------------------------------
ENTRY_POINTS = frozenset({"cherry", "natural", "parchment", "green"})
COFFEE_TYPES = frozenset({"arabica", "robusta"})
# Delivery term / destination (#229): the mode selects WHICH FOB add-ons apply
# (see :func:`_addons_for`). ``exw`` stops at the gate; ``fob_laem_chabang`` is the
# #228 default (Lao green → Thai port); ``dap_bonded_binh_duong`` delivers to LDC's
# customs-bonded warehouse in Binh Duong, VN (NO port THC/vessel/ocean).
DELIVERY_MODES = frozenset({"exw", "fob_laem_chabang", "dap_bonded_binh_duong"})
# Canonical display order (least → most service): exw → FOB → DAP-bonded. A tuple
# because ``DELIVERY_MODES`` is an unordered frozenset and alphabetical ``sorted()``
# would mis-order (dap → exw → fob). The frozenset of this tuple must equal
# ``DELIVERY_MODES`` (guarded by a test, so a new mode forces updating the order).
DELIVERY_MODE_ORDER: tuple[str, ...] = (
    "exw",
    "fob_laem_chabang",
    "dap_bonded_binh_duong",
)

# --- documented default estimates (issue midpoints; all overridable) -------
# Green-bean conversion: purchased kg per 1 kg green, per (entry, type). cherry is
# type-specific (Arabica washed ÷5.5, Robusta natural ÷5.0); the dried-parchment
# 1.25 is the inverse of the ICO 0.80 hull-loss factor; green = 1.0 (re-grade only).
DEFAULT_CONVERSION: dict[tuple[str, str], float] = {
    ("cherry", "arabica"): 5.5,
    ("cherry", "robusta"): 5.0,
    ("natural", "arabica"): 2.0,
    ("natural", "robusta"): 2.0,
    ("parchment", "arabica"): 1.25,
    ("parchment", "robusta"): 1.25,
    ("green", "arabica"): 1.0,
    ("green", "robusta"): 1.0,
}
# Processing fees, USD/kg green (issue-range midpoints).
DEFAULT_WET_USD: float = 0.20
DEFAULT_HULLING_USD: float = 0.12
DEFAULT_GRADING_USD: float = 0.10
DEFAULT_PACKAGING_USD: float = 0.11
DEFAULT_WAREHOUSING_USD: float = 0.05
# FOB add-ons, USD/kg green (Laos → Laem Chabang; landlocked add-on ~$0.08–0.18/kg).
DEFAULT_INLAND_USD: float = 0.06
DEFAULT_CLEARANCE_USD: float = 0.03
DEFAULT_DOCS_USD: float = 0.02
DEFAULT_BORDER_USD: float = 0.02
DEFAULT_TRANSIT_USD: float = 0.05
DEFAULT_THC_USD: float = 0.005
# DAP-bonded (LDC Binh Duong) route add-ons, USD/kg green — labeled estimates,
# overridable, "⚠ confirm with the operator's freight quote" posture (like the levy).
# Transit Laos→Thu Dau Mot/Binh Duong is a longer inland haul into the HCMC industrial
# belt with NO port leg; bonded_delivery is the in-gate delivery/handling at LDC's
# customs-bonded warehouse (import duty/VAT suspended at bond — buyer clears later).
DEFAULT_TRANSIT_BINH_DUONG_USD: float = 0.07
DEFAULT_BONDED_DELIVERY_USD: float = 0.03
# Headline rates.
DEFAULT_REJECT_PCT: float = 0.08
DEFAULT_EXPORT_MARGIN: float = 0.20
# ⚠ Export levy DEFAULT 0 — green-coffee export may be 0% zero-rated OR ~10%
# unfinished-goods VAT. Do NOT bake 10%; the CLI warns. (See the docs / #228.)
DEFAULT_EXPORT_LEVY_PCT: float = 0.0

# A 20ft container of green coffee ≈ 320 × 60 kg bags. Presentation only.
CONTAINER_KG: float = 19_200.0


@dataclass(frozen=True)
class ExportParams:
    """Frozen export-cost rate/params config (USD/kg green) — the rate side of the model.

    ``farm_gate_usd`` is the per-run *price input* (a function arg), NOT a field —
    mirroring the ``landed_breakdown(fob_usd, rates)`` split. Only the entry point's
    applicable processing stages are summed (see :func:`_stages_for`); a fee set on a
    non-applicable stage simply doesn't contribute (superset, no wrong-shape).
    Validated once in ``__post_init__`` (delegated, like ``LandedRates``).
    """

    entry_point: str  # cherry | natural | parchment | green
    coffee_type: str  # arabica | robusta
    conversion_ratio: float  # purchased kg per 1 kg green (> 0)
    reject_pct: float  # [0, 1)
    wet_usd: float = 0.0
    hulling_usd: float = 0.0
    grading_usd: float = 0.0
    packaging_usd: float = 0.0
    warehousing_usd: float = 0.0
    margin: float = DEFAULT_EXPORT_MARGIN
    inland_usd: float = 0.0
    clearance_usd: float = 0.0
    docs_usd: float = 0.0
    border_usd: float = 0.0
    transit_usd: float = 0.0
    thc_usd: float = 0.0
    export_levy_pct: float = 0.0
    # Delivery term (#229) — defaulted to the #228 mode for full back-compat. The mode
    # selects which add-ons apply (:func:`_addons_for`); ``bonded_delivery_usd`` only
    # contributes in ``dap_bonded_binh_duong``. ``_usd`` suffix → the non-negative loop.
    delivery_mode: str = "fob_laem_chabang"
    bonded_delivery_usd: float = 0.0
    # ICO-pricing differential (#244) — a resolved per-run pricing knob carried on the
    # params so resolve_export_params can thread it (flag > config > default). NOT used
    # by cost_breakdown (the cost build-up is unchanged); read by the CLI's ICO block.
    ico_differential: float = DEFAULT_ICO_DIFFERENTIAL

    def __post_init__(self) -> None:
        if self.entry_point not in ENTRY_POINTS:
            raise ValueError(
                f"entry_point must be one of {sorted(ENTRY_POINTS)}, got {self.entry_point!r}"
            )
        if self.coffee_type not in COFFEE_TYPES:
            raise ValueError(
                f"coffee_type must be one of {sorted(COFFEE_TYPES)}, got {self.coffee_type!r}"
            )
        if self.delivery_mode not in DELIVERY_MODES:
            raise ValueError(
                f"delivery_mode must be one of {sorted(DELIVERY_MODES)}, got {self.delivery_mode!r}"
            )
        if self.conversion_ratio <= 0:
            raise ValueError("conversion_ratio must be > 0")
        for name in ("reject_pct", "margin", "export_levy_pct"):
            value = getattr(self, name)
            if value < 0 or value >= 1:
                raise ValueError(f"{name} must be in [0, 1)")
        for f in fields(self):
            if f.name.endswith("_usd") and getattr(self, f.name) < 0:
                raise ValueError(f"{f.name} must be non-negative")


def _stages_for(entry_point: str) -> frozenset[str]:
    """The processing stages that apply to an entry point — pure.

    cherry → wet + hulling + grading; natural / parchment → hulling + grading;
    green → grading (re-grade/sort) only.
    """
    if entry_point == "cherry":
        return frozenset({"wet", "hulling", "grading"})
    if entry_point in ("natural", "parchment"):
        return frozenset({"hulling", "grading"})
    return frozenset({"grading"})  # green


def _addons_for(delivery_mode: str) -> tuple[str, ...]:
    """The post-EXW add-ons that apply to a delivery mode — pure (#229).

    Mirrors :func:`_stages_for`: the mode selects *which* add-ons the engine sums; a
    fee set on a non-applicable add-on simply doesn't contribute (applicable-or-0).

    - ``exw`` → ``()`` — stop at the factory gate, no add-ons.
    - ``fob_laem_chabang`` → the #228 add-ons (inland/clearance/docs/border/transit/thc).
    - ``dap_bonded_binh_duong`` → swap port ``thc`` for ``bonded_delivery``; NO thc/
      vessel/ocean (delivered to LDC's bonded warehouse, duty suspended at bond).
    """
    if delivery_mode == "exw":
        return ()
    if delivery_mode == "fob_laem_chabang":
        return ("inland", "clearance", "docs", "border", "transit", "thc")
    return ("inland", "clearance", "docs", "border", "transit", "bonded_delivery")


def cost_breakdown(farm_gate_usd_per_kg: float, p: ExportParams) -> dict:
    """Return EVERY line item of the export build-up (USD/kg green) — PURE, no IO/FX.

    The single source of the stack math (like ``landed_breakdown``). Keys:
    ``raw``, ``wet``, ``hulling``, ``grading``, ``processing_total``, ``pre_reject``,
    ``reject_adjusted``, ``packaging``, ``warehousing``, ``exw_cost_base``, ``exw``,
    ``inland``, ``clearance``, ``docs``, ``border``, ``transit``, ``thc``,
    ``fob_before_levy``, ``export_levy``, ``fob``, plus the #229 delivery-mode keys
    ``bonded_delivery``, ``delivered_before_levy``, ``delivered``, ``delivery_mode``.
    ``exw_cost_base`` is the pure cost; ``exw`` is the gate price (cost ÷ (1 − margin),
    via the reused #218 formula). Which add-ons contribute is selected by
    ``p.delivery_mode`` (see :func:`_addons_for`); ``fob_before_levy``/``fob`` are
    back-compat **aliases** of ``delivered_before_levy``/``delivered``.
    ``farm_gate_usd_per_kg`` must be ≥ 0.
    """
    if farm_gate_usd_per_kg < 0:
        raise ValueError("farm_gate_usd_per_kg must be non-negative")

    raw = farm_gate_usd_per_kg * p.conversion_ratio
    stages = _stages_for(p.entry_point)
    wet = p.wet_usd if "wet" in stages else 0.0
    hulling = p.hulling_usd if "hulling" in stages else 0.0
    grading = p.grading_usd if "grading" in stages else 0.0
    processing_total = wet + hulling + grading
    pre_reject = raw + processing_total
    reject_adjusted = pre_reject / (1 - p.reject_pct)
    packaging = p.packaging_usd
    warehousing = p.warehousing_usd
    exw_cost_base = reject_adjusted + packaging + warehousing
    exw = suggest_retail_price(exw_cost_base, p.margin)  # cost ÷ (1 − margin), #218
    # Mode-aware add-ons (#229): each contributes its value iff applicable to the
    # delivery mode, else 0 — same applicable-or-0 transparency as the stages above.
    addons = _addons_for(p.delivery_mode)
    inland = p.inland_usd if "inland" in addons else 0.0
    clearance = p.clearance_usd if "clearance" in addons else 0.0
    docs = p.docs_usd if "docs" in addons else 0.0
    border = p.border_usd if "border" in addons else 0.0
    transit = p.transit_usd if "transit" in addons else 0.0
    thc = p.thc_usd if "thc" in addons else 0.0
    bonded_delivery = p.bonded_delivery_usd if "bonded_delivery" in addons else 0.0
    delivered_before_levy = (
        exw + inland + clearance + docs + border + transit + thc + bonded_delivery
    )
    export_levy = p.export_levy_pct * delivered_before_levy
    delivered = delivered_before_levy + export_levy
    return {
        "raw": raw,
        "wet": wet,
        "hulling": hulling,
        "grading": grading,
        "processing_total": processing_total,
        "pre_reject": pre_reject,
        "reject_adjusted": reject_adjusted,
        "packaging": packaging,
        "warehousing": warehousing,
        "exw_cost_base": exw_cost_base,
        "exw": exw,
        "inland": inland,
        "clearance": clearance,
        "docs": docs,
        "border": border,
        "transit": transit,
        "thc": thc,
        # Back-compat aliases (#229): for the default fob_laem_chabang mode the values
        # below are byte-identical to pre-change — ``fob_before_levy``/``fob`` remain as
        # aliases of ``delivered_before_levy``/``delivered`` so #228/#240 readers + the
        # CSV + ``fob_cost`` stay green. ``bonded_delivery`` is 0 in every non-bonded mode.
        "fob_before_levy": delivered_before_levy,
        "export_levy": export_levy,
        "fob": delivered,
        "bonded_delivery": bonded_delivery,
        "delivered_before_levy": delivered_before_levy,
        "delivered": delivered,
        "delivery_mode": p.delivery_mode,
    }


def exw_cost(farm_gate_usd_per_kg: float, p: ExportParams) -> float:
    """EXW (factory-gate) price, USD/kg green — thin wrapper over :func:`cost_breakdown`."""
    return cost_breakdown(farm_gate_usd_per_kg, p)["exw"]


def fob_cost(farm_gate_usd_per_kg: float, p: ExportParams) -> float:
    """Delivered price, USD/kg green — thin wrapper over :func:`cost_breakdown`.

    Kept as the #228 name and a **back-compat alias** of :func:`delivered_cost`:
    returns ``cost_breakdown(...)["fob"]``, which equals ``["delivered"]`` in every
    mode (FOB Laem Chabang for the default mode). New consumers should prefer
    :func:`delivered_cost` + the ``delivery_mode`` key; ``fob`` stays for #228/#240.
    """
    return cost_breakdown(farm_gate_usd_per_kg, p)["fob"]


def delivered_cost(farm_gate_usd_per_kg: float, p: ExportParams) -> float:
    """Delivered price for the params' :attr:`delivery_mode`, USD/kg green (#229).

    The canonical mode-agnostic accessor — EXW for ``exw``, FOB for
    ``fob_laem_chabang``, DAP-to-bonded for ``dap_bonded_binh_duong``. Thin wrapper
    over ``cost_breakdown(...)["delivered"]``.
    """
    return cost_breakdown(farm_gate_usd_per_kg, p)["delivered"]


def delivered_cost_pure(farm_gate_usd_per_kg: float, p: ExportParams) -> float:
    """Pure delivered COST (USD/kg green) for ``p.delivery_mode`` — the build-up at
    ``margin = 0``, independent of ``p.margin`` (#244).

    The ICO-price margin view (#244) compares the realized price against the **pure**
    cost — no cost-plus markup. In :func:`cost_breakdown`,
    ``exw = exw_cost_base / (1 − margin)``, so at ``margin = 0`` ``exw == exw_cost_base``
    and ``delivered`` is raw + processing + packaging + warehousing + the mode's
    logistics add-ons + ``export_levy`` — a real tax cost is kept, only the markup is
    stripped. Reuses :func:`cost_breakdown` entirely via ``replace(p, margin=0.0)``;
    the cost-plus :func:`delivered_cost` is unchanged (back-compat).
    """
    return cost_breakdown(farm_gate_usd_per_kg, replace(p, margin=0.0))["delivered"]


def compare_delivery_modes(
    farm_gate_usd_per_kg: float, p: ExportParams
) -> dict[str, float]:
    """Delivered (cost-plus quoted) price per delivery mode, USD/kg green (#257).

    Re-derives the build-up for **each** mode in :data:`DELIVERY_MODE_ORDER` via
    ``replace(p, delivery_mode=m)`` over :func:`cost_breakdown` — **no new math**, just
    an iteration of the existing single-mode engine. The input ``p.delivery_mode`` is
    irrelevant (each mode is recomputed). The returned dict preserves
    :data:`DELIVERY_MODE_ORDER` insertion order (exw → FOB → DAP-bonded), so a caller
    can render a deterministic side-by-side table.
    """
    return {
        m: cost_breakdown(farm_gate_usd_per_kg, replace(p, delivery_mode=m))[
            "delivered"
        ]
        for m in DELIVERY_MODE_ORDER
    }


def max_farm_gate_for_margin(
    target_margin: float, price: float, p: ExportParams
) -> float:
    """Max farm-gate (USD/kg of the entry material) that still hits ``target_margin`` (#259).

    Inverts the cost engine: given a target gross margin and a (mode-independent) sell
    ``price`` (USD/kg green), find the most one can pay per **purchased** kg and still meet
    the margin for ``p.delivery_mode``. :func:`delivered_cost_pure` is **affine** in the
    farm-gate (slope ``a = [conversion_ratio/(1−reject_pct)]·(1+export_levy_pct)``, intercept
    ``b`` = the fixed processing+packaging+warehousing+add-ons), so this is an exact O(1)
    2-point solve (``b = cost(0)``, ``a = cost(1) − b``; ``max_fg = (price·(1−target) − b)/a``)
    plus a **forward-check** (recompute the margin at the answer — correct-or-loud against
    any future non-linearity).

    Returns the max farm-gate; a **negative** result means *infeasible* (even free coffee
    can't hit the target — the caller decides the UX). Raises :class:`ValueError` on a
    contract/correctness violation: ``target_margin`` ∉ ``[0, 1)``, ``price ≤ 0``, a
    degenerate ``a ≤ 0``, or a failed forward-check. (The forward-check uses the **inline**
    margin formula ``(price − cost)/price`` — no ``ico_pricing`` import, so the cost module
    gains no cross-module dependency.)
    """
    if not (0.0 <= target_margin < 1.0):
        raise ValueError("target_margin must be in [0, 1)")
    if price <= 0:
        raise ValueError("price must be positive")
    b = delivered_cost_pure(0.0, p)
    a = delivered_cost_pure(1.0, p) - b
    if a <= 0:
        raise ValueError("delivered cost is not increasing in farm-gate (a <= 0)")
    max_cost = price * (1.0 - target_margin)
    max_fg = (max_cost - b) / a
    if max_fg < 0:
        # Infeasible: skip the forward-check (delivered_cost_pure rejects a negative
        # farm-gate, and the linear solve is already valid + known-infeasible).
        return max_fg
    actual_cost = delivered_cost_pure(max_fg, p)
    if abs((price - actual_cost) / price - target_margin) > 1e-9:
        raise ValueError(
            "forward-check failed: delivered cost no longer affine in farm-gate"
        )
    return max_fg


def default_export_params(
    entry_point: str, coffee_type: str, delivery_mode: str = "fob_laem_chabang"
) -> ExportParams:
    """Build the documented default :class:`ExportParams` for an entry × type × mode.

    ``conversion_ratio`` is seeded from :data:`DEFAULT_CONVERSION`; processing / FOB
    fees from the ``DEFAULT_*`` estimate constants; ``export_levy_pct = 0`` (⚠). The
    ``delivery_mode`` (defaulted → back-compat for #228 callers) seeds the per-route
    ``transit_usd`` (Laem Chabang vs Binh Duong) and ``bonded_delivery_usd``. Every
    value is a labeled estimate, overridable (CLI flag / config). ``farm_gate`` is
    **never defaulted** — it is a required per-run user input.
    """
    transit_usd = (
        DEFAULT_TRANSIT_BINH_DUONG_USD
        if delivery_mode == "dap_bonded_binh_duong"
        else DEFAULT_TRANSIT_USD
    )
    return ExportParams(
        entry_point=entry_point,
        coffee_type=coffee_type,
        conversion_ratio=DEFAULT_CONVERSION[(entry_point, coffee_type)],
        reject_pct=DEFAULT_REJECT_PCT,
        wet_usd=DEFAULT_WET_USD,
        hulling_usd=DEFAULT_HULLING_USD,
        grading_usd=DEFAULT_GRADING_USD,
        packaging_usd=DEFAULT_PACKAGING_USD,
        warehousing_usd=DEFAULT_WAREHOUSING_USD,
        margin=DEFAULT_EXPORT_MARGIN,
        inland_usd=DEFAULT_INLAND_USD,
        clearance_usd=DEFAULT_CLEARANCE_USD,
        docs_usd=DEFAULT_DOCS_USD,
        border_usd=DEFAULT_BORDER_USD,
        transit_usd=transit_usd,
        thc_usd=DEFAULT_THC_USD,
        export_levy_pct=DEFAULT_EXPORT_LEVY_PCT,
        delivery_mode=delivery_mode,
        bonded_delivery_usd=DEFAULT_BONDED_DELIVERY_USD,
    )
