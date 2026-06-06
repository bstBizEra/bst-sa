"""ICO unit normalization: US cents/lb → USD/kg."""

from __future__ import annotations

LB_PER_KG: float = 2.2046226218


def cents_per_lb_to_usd_per_kg(price_cents_per_lb: float) -> float:
    """Convert an ICO price from US cents per pound to USD per kilogram.

    Raises ``ValueError`` for negative input. ``0`` returns ``0.0``.
    Result is always ``float >= 0``.
    """
    if price_cents_per_lb < 0:
        raise ValueError("price_cents_per_lb must be non-negative")
    return (price_cents_per_lb / 100) * LB_PER_KG
