"""Gross-margin retail-price calculator: LAK cost → LAK retail price."""

from __future__ import annotations

DEFAULT_MARGIN: float = 0.30


def suggest_retail_price(lak_cost: float, margin_pct: float = DEFAULT_MARGIN) -> float:
    """Return the suggested retail price for a given LAK landed cost.

    ``margin_pct`` is the gross margin as a fraction of **price** (not of
    cost), so the formula is ``lak_cost / (1 - margin_pct)``. Raises
    ``ValueError`` for negative cost, negative margin, or margin >= 1.
    ``lak_cost == 0`` returns ``0.0``. Always returns ``float >= 0``.
    """
    if lak_cost < 0:
        raise ValueError("lak_cost must be non-negative")
    if margin_pct < 0 or margin_pct >= 1:
        raise ValueError("margin_pct must be in [0, 1)")
    return lak_cost / (1 - margin_pct)
