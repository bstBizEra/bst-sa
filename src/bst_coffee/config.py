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

from dataclasses import dataclass, replace

from bst_coffee.coffee_cost import (
    DEFAULT_DUTY_BY_TYPE,
    LandedRates,
    default_landed_rates,
)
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

    return ConfigValues(
        landed=landed,
        coffee_type=coffee_type,
        margin=margin,
        fx_ttl_seconds=fx_ttl_seconds,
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
    overlay.update({k: v for k, v in cli_landed.items() if v is not None})  # ...flags win
    rates = replace(base, **overlay)  # __post_init__ validates the resolved rates

    resolved_margin = (
        margin
        if margin is not None
        else (cfg.margin if cfg.margin is not None else DEFAULT_MARGIN)
    )
    return rates, resolved_margin, resolved_type
