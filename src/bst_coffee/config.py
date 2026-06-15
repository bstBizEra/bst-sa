"""Pure TOML-config core for ``bst-coffee report`` (#222) — parse + resolve, no IO.

The file read (``tomllib.load``) lives in the ``cli.py`` shell; this module is
**pure over dicts**. :func:`parse_config` normalizes + validates a raw TOML dict
into :class:`ConfigValues`; :func:`resolve_settings` applies the strict
**flag > config > #220-default** precedence and returns the concrete
``(LandedRates, margin, coffee_type)`` the report uses — reusing
:class:`~bst_coffee.coffee_cost.LandedRates` /
:func:`~bst_coffee.coffee_cost.default_landed_rates` so rate validation is
delegated to ``LandedRates.__post_init__`` and margin-range validation stays
delegated to ``suggest_retail_price`` downstream (no duplication).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

from bst_coffee.coffee_cost import (
    DEFAULT_DUTY_BY_TYPE,
    LandedRates,
    default_landed_rates,
)
from bst_coffee.export_cost import DELIVERY_MODES, ExportParams, default_export_params
from bst_coffee.selling_price import DEFAULT_MARGIN

# The [landed] keys that map 1:1 to LandedRates fields.
_LANDED_FIELDS = frozenset(
    {
        "freight_usd",
        "freight_pct",
        "insurance_pct",
        "duty_pct",
        "vat_pct",
        "handling_usd",
        "handling_pct",
    }
)
# The [report] keys (higher-level selectors).
_REPORT_FIELDS = frozenset({"coffee_type", "margin"})
# The [fx] keys (#226 — FX-cache settings). Only the cache TTL for now.
_FX_FIELDS = frozenset({"ttl_seconds"})
# The [processing] keys (#228 — export processing fees, USD/kg green).
_PROCESSING_FIELDS = frozenset(
    {"wet", "hulling", "grading", "packaging", "warehousing"}
)
# The [export] keys (#228 — export build-up rates / FOB add-ons; #229 adds the
# delivery_mode selector + the bonded_delivery add-on; #244 adds ico_differential).
_EXPORT_FIELDS = frozenset(
    {
        "conversion_ratio",
        "reject_pct",
        "margin",
        "export_levy_pct",
        "inland",
        "clearance",
        "docs",
        "border",
        "transit",
        "thc",
        "delivery_mode",
        "bonded_delivery",
        "ico_differential",
    }
)
# Valid coffee types — the same set coffee_cost keys its duty defaults on.
_COFFEE_TYPES = frozenset(DEFAULT_DUTY_BY_TYPE)


@dataclass(frozen=True)
class ConfigValues:
    """Normalized, validated config — **no precedence applied yet**.

    ``landed`` carries only the ``[landed]`` keys actually present, each coerced to
    ``float``; ``coffee_type`` is a validated choice or ``None``; ``margin`` is a
    number or ``None`` (its ``[0, 1)`` range is validated downstream by
    ``suggest_retail_price``, not here — no duplication).
    """

    landed: dict[str, float]
    coffee_type: str | None
    margin: float | None
    fx_ttl_seconds: float | None = None
    processing: dict[str, float] = field(default_factory=dict)  # #228 [processing]
    export: dict[str, float] = field(
        default_factory=dict
    )  # #228 [export] (numeric keys)
    export_delivery_mode: str | None = None  # #229 [export].delivery_mode (a string)


def _as_float(value: object, where: str) -> float:
    """Coerce ``int``/``float`` to ``float``; reject ``bool``/``str``/other clearly.

    ``bool`` is an ``int`` subclass, so ``True``/``False`` would silently become
    ``1.0``/``0.0`` — rejected explicitly (a rate is not a flag).
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{where} must be a number, got {value!r}")
    return float(value)


def parse_config(raw: dict) -> ConfigValues:
    """Normalize + validate a raw TOML dict into :class:`ConfigValues` — pure.

    Rejects an unknown key in ``[landed]``, ``[report]`` or ``[fx]`` with a
    ``ValueError`` naming it (a typo'd override → a silently-wrong report, which the
    #220 model forbids); **ignores** unknown top-level tables (forward-compat).
    Coerces ``int`` → ``float`` and rejects ``bool`` / ``str`` numerics; validates
    ``coffee_type`` ∈ ``{green, roasted}`` or ``None`` and ``[fx].ttl_seconds`` > 0.
    Does NOT apply precedence or build a ``LandedRates`` (that is
    :func:`resolve_settings`).
    """
    landed_raw = raw.get("landed") or {}
    report_raw = raw.get("report") or {}
    fx_raw = raw.get("fx") or {}

    unknown_landed = set(landed_raw) - _LANDED_FIELDS
    if unknown_landed:
        raise ValueError(f"unknown key in [landed]: {sorted(unknown_landed)[0]!r}")
    unknown_report = set(report_raw) - _REPORT_FIELDS
    if unknown_report:
        raise ValueError(f"unknown key in [report]: {sorted(unknown_report)[0]!r}")
    unknown_fx = set(fx_raw) - _FX_FIELDS
    if unknown_fx:
        raise ValueError(f"unknown key in [fx]: {sorted(unknown_fx)[0]!r}")

    landed = {k: _as_float(v, f"[landed].{k}") for k, v in landed_raw.items()}

    coffee_type = report_raw.get("coffee_type")
    if coffee_type is not None and coffee_type not in _COFFEE_TYPES:
        raise ValueError(
            f"[report].coffee_type must be one of {sorted(_COFFEE_TYPES)}, "
            f"got {coffee_type!r}"
        )

    margin = report_raw.get("margin")
    if margin is not None:
        margin = _as_float(margin, "[report].margin")

    fx_ttl_seconds = fx_raw.get("ttl_seconds")
    if fx_ttl_seconds is not None:
        fx_ttl_seconds = _as_float(fx_ttl_seconds, "[fx].ttl_seconds")
        if fx_ttl_seconds <= 0:
            raise ValueError(
                f"[fx].ttl_seconds must be positive, got {fx_ttl_seconds!r}"
            )

    processing_raw = raw.get("processing") or {}
    export_raw = raw.get("export") or {}
    unknown_processing = set(processing_raw) - _PROCESSING_FIELDS
    if unknown_processing:
        raise ValueError(
            f"unknown key in [processing]: {sorted(unknown_processing)[0]!r}"
        )
    unknown_export = set(export_raw) - _EXPORT_FIELDS
    if unknown_export:
        raise ValueError(f"unknown key in [export]: {sorted(unknown_export)[0]!r}")
    # #229: delivery_mode is a validated STRING selector (like [report].coffee_type),
    # kept off the numeric ``export`` dict; every other [export] key coerces to float.
    export_delivery_mode = export_raw.get("delivery_mode")
    if export_delivery_mode is not None and export_delivery_mode not in DELIVERY_MODES:
        raise ValueError(
            f"[export].delivery_mode must be one of {sorted(DELIVERY_MODES)}, "
            f"got {export_delivery_mode!r}"
        )
    processing = {
        k: _as_float(v, f"[processing].{k}") for k, v in processing_raw.items()
    }
    export = {
        k: _as_float(v, f"[export].{k}")
        for k, v in export_raw.items()
        if k != "delivery_mode"
    }

    return ConfigValues(
        landed=landed,
        coffee_type=coffee_type,
        margin=margin,
        fx_ttl_seconds=fx_ttl_seconds,
        processing=processing,
        export=export,
        export_delivery_mode=export_delivery_mode,
    )


def resolve_settings(
    cfg: ConfigValues,
    *,
    coffee_type: str | None = None,
    margin: float | None = None,
    freight: float | None = None,
    insurance_pct: float | None = None,
    duty_pct: float | None = None,
    vat_pct: float | None = None,
    handling: float | None = None,
) -> tuple[LandedRates, float, str]:
    """Apply **flag > config > #220-default** precedence per setting — pure.

    ``coffee_type`` is resolved **first** (it selects the duty default): flag →
    ``cfg.coffee_type`` → ``"green"``. The rate base is
    ``default_landed_rates(resolved_type)``, overlaid with the present ``cfg.landed``
    keys, then with the non-``None`` CLI flags — so a flag always wins over config,
    and config over the baked default. The final ``LandedRates(...)`` construction
    runs ``__post_init__`` (delegated validation → ``ValueError`` on a bad rate).
    ``margin`` resolves flag → ``cfg.margin`` → ``DEFAULT_MARGIN``. CLI values are
    explicit params (not an argparse ``Namespace``) so this core is argparse-free
    and trivially testable.
    """
    resolved_type = coffee_type or cfg.coffee_type or "green"
    base = default_landed_rates(resolved_type)

    overlay: dict[str, float] = dict(cfg.landed)  # config overlays the type base...
    cli_landed = {
        "freight_usd": freight,
        "insurance_pct": insurance_pct,
        "duty_pct": duty_pct,
        "vat_pct": vat_pct,
        "handling_usd": handling,
    }
    overlay.update(
        {k: v for k, v in cli_landed.items() if v is not None}
    )  # ...flags win
    rates = replace(base, **overlay)  # __post_init__ validates the resolved rates

    resolved_margin = (
        margin
        if margin is not None
        else (cfg.margin if cfg.margin is not None else DEFAULT_MARGIN)
    )
    return rates, resolved_margin, resolved_type


def resolve_export_params(
    cfg: ConfigValues,
    *,
    entry_point: str,
    coffee_type: str,
    delivery_mode: str | None = None,
    conversion_ratio: float | None = None,
    reject_pct: float | None = None,
    wet: float | None = None,
    hulling: float | None = None,
    grading: float | None = None,
    packaging: float | None = None,
    warehousing: float | None = None,
    margin: float | None = None,
    inland: float | None = None,
    clearance: float | None = None,
    docs: float | None = None,
    border: float | None = None,
    transit: float | None = None,
    thc: float | None = None,
    export_levy_pct: float | None = None,
    bonded_delivery: float | None = None,
    ico_differential: float | None = None,
) -> ExportParams:
    """Resolve the export :class:`ExportParams` with **flag > config > default** — pure (#228/#229).

    ``entry_point`` / ``coffee_type`` are the required CLI selectors (not config).
    ``delivery_mode`` (#229) is resolved **first** (flag → ``cfg.export_delivery_mode``
    → ``"fob_laem_chabang"``) because the per-route ``transit``/``bonded_delivery``
    defaults depend on it — exactly as ``coffee_type`` seeds the duty default. The base
    is :func:`~bst_coffee.export_cost.default_export_params(entry, type, mode)`; each
    setting is overlaid with the config ``[export]`` / ``[processing]`` value, then the
    non-``None`` CLI flag (flag wins). The final ``ExportParams(...)`` runs
    ``__post_init__`` (delegated validation). CLI values are explicit params (not an
    argparse ``Namespace``) so this core is testable.
    """
    resolved_mode = delivery_mode or cfg.export_delivery_mode or "fob_laem_chabang"
    base = default_export_params(entry_point, coffee_type, resolved_mode)
    # ``Any`` values: the keys map to ExportParams fields of mixed types (mostly float,
    # but the resolved overlay never includes the str ``delivery_mode``); typing as Any
    # lets the dataclasses.replace plugin accept the **unpack without a per-field clash.
    overlay: dict[str, Any] = {}

    def pick(
        param: str, source: dict[str, float], key: str, cli_value: float | None
    ) -> None:
        if cli_value is not None:
            overlay[param] = cli_value
        elif key in source:
            overlay[param] = source[key]

    pick("conversion_ratio", cfg.export, "conversion_ratio", conversion_ratio)
    pick("reject_pct", cfg.export, "reject_pct", reject_pct)
    pick("margin", cfg.export, "margin", margin)
    pick("export_levy_pct", cfg.export, "export_levy_pct", export_levy_pct)
    pick("inland_usd", cfg.export, "inland", inland)
    pick("clearance_usd", cfg.export, "clearance", clearance)
    pick("docs_usd", cfg.export, "docs", docs)
    pick("border_usd", cfg.export, "border", border)
    pick("transit_usd", cfg.export, "transit", transit)
    pick("thc_usd", cfg.export, "thc", thc)
    pick("bonded_delivery_usd", cfg.export, "bonded_delivery", bonded_delivery)
    pick("ico_differential", cfg.export, "ico_differential", ico_differential)  # #244
    pick("wet_usd", cfg.processing, "wet", wet)
    pick("hulling_usd", cfg.processing, "hulling", hulling)
    pick("grading_usd", cfg.processing, "grading", grading)
    pick("packaging_usd", cfg.processing, "packaging", packaging)
    pick("warehousing_usd", cfg.processing, "warehousing", warehousing)

    return replace(base, **overlay)  # __post_init__ validates the resolved params
