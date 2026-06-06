"""Coffee landed-cost calculator: USD ICO price → LAK landed cost."""

from __future__ import annotations

from bst_coffee import exchange_rate as _exchange_rate

LANDED_MULTIPLIER: float = 1.15


def calculate_lak_cost(price_usd: float, exchange_rate: float | None = None) -> float:
    """Return the LAK landed cost for an ICO price in USD.

    ``price_usd`` must be non-negative (``ValueError`` otherwise). When
    ``exchange_rate`` is ``None``, delegate to
    :func:`bst_coffee.exchange_rate.get_usd_lak_rate` (which handles
    timeout / non-positive / ``None`` fallback to ``LAST_KNOWN_RATE``).
    Always returns ``float >= 0``.
    """
    if price_usd < 0:
        raise ValueError("price_usd must be non-negative")
    rate = exchange_rate if exchange_rate is not None else _exchange_rate.get_usd_lak_rate()
    return price_usd * rate * LANDED_MULTIPLIER
