"""Pipeline composition: one call from ICO cents/lb to LAK selling price.

Delegates to the four existing stage modules — no formula constants here.
"""

from __future__ import annotations

from bst_coffee.coffee_cost import calculate_lak_cost
from bst_coffee.ico_normalizer import cents_per_lb_to_usd_per_kg
from bst_coffee.selling_price import DEFAULT_MARGIN, suggest_retail_price


def compute_selling_price(
    price_cents_per_lb: float,
    exchange_rate: float | None = None,
    margin: float = DEFAULT_MARGIN,
) -> float:
    """ICO cents/lb → LAK selling price, fully delegated."""
    usd_per_kg = cents_per_lb_to_usd_per_kg(price_cents_per_lb)
    lak_landed = calculate_lak_cost(usd_per_kg, exchange_rate=exchange_rate)
    return suggest_retail_price(lak_landed, margin_pct=margin)
