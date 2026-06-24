"""ICO-benchmark export pricing (#244) — PURE functions, no IO/FX/clock.

The operator's realized export price is **ICO-benchmark-anchored, not cost-plus**:
the Lao-origin price runs ~30% below the ICO reference (≈ $2.49/kg realized vs a
~$3.67/kg robusta benchmark). This module turns an ICO benchmark **input** (per type:
Arabica = ICE 'C' in US cents/lb; Robusta = London in USD/MT) into a realized USD/kg
price via a configurable ``differential``, and reports the margin of that price over
the pure delivered cost (:func:`~bst_coffee.export_cost.delivered_cost_pure`).

A live ICO feed is **deferred** — the benchmark is a per-run market input (same
posture the FX rate could later take). Arabica conversion reuses
:func:`~bst_coffee.ico_normalizer.cents_per_lb_to_usd_per_kg` (not re-implemented).
"""

from __future__ import annotations

from bst_coffee.ico_normalizer import cents_per_lb_to_usd_per_kg

# Conservative floor — NOT a market estimate. Real Lao channels range from −30% to
# +200%+ (commodity robusta Thailand ~+23%; specialty arabica EU/Japan ~+81%–+217%).
# Confirm with your buyer. See docs/research/coffee-export-cost-model.md § ICO-benchmark
# channel ranges (ADR-0003) for the validated channel-range table.
DEFAULT_ICO_DIFFERENTIAL: float = -0.30

# Accepted ICO benchmark units (native per type).
ICO_UNITS = frozenset({"usc_lb", "usd_mt"})


def ico_to_usd_per_kg(value: float, unit: str) -> float:
    """Convert an ICO benchmark in its native ``unit`` to USD/kg green — pure.

    ``unit`` ∈ :data:`ICO_UNITS`:

    - ``"usc_lb"`` — ICE 'C' (Arabica), US cents/lb → reuse
      :func:`~bst_coffee.ico_normalizer.cents_per_lb_to_usd_per_kg`.
    - ``"usd_mt"`` — London (Robusta), USD per metric tonne → ``value / 1000`` (1 MT
      = 1000 kg).

    ``value`` must be ≥ 0 (else ``ValueError`` — delegated to the cents fn for
    ``usc_lb``, guarded here for ``usd_mt``); an unknown ``unit`` → ``ValueError``.
    """
    if unit == "usc_lb":
        return cents_per_lb_to_usd_per_kg(value)  # raises on value < 0
    if unit == "usd_mt":
        if value < 0:
            raise ValueError("value must be non-negative")
        return value / 1000.0
    raise ValueError(f"unit must be one of {sorted(ICO_UNITS)}, got {unit!r}")


def realized_price(
    ico_usd_per_kg: float, differential: float = DEFAULT_ICO_DIFFERENTIAL
) -> float:
    """Realized export price, USD/kg = ``ico_usd_per_kg × (1 + differential)`` — pure.

    The default ``differential = -0.30`` → ×0.70 (the Lao-origin discount).
    """
    return ico_usd_per_kg * (1 + differential)


def margin_of(price: float, cost: float) -> tuple[float, float]:
    """Margin of ``price`` over ``cost`` as ``(per_kg, pct)`` — pure.

    ``per_kg = price - cost``; ``pct = (price - cost) / price`` (gross margin on
    revenue, consistent with #218). Returns a **negative** margin honestly when
    ``cost > price`` (the "selling below cost" signal — never clamped). ``price <= 0``
    → ``pct = 0.0`` (divide-by-zero guard).
    """
    per_kg = price - cost
    pct = per_kg / price if price > 0 else 0.0
    return per_kg, pct
