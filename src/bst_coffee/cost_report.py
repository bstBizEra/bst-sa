"""Batch cost report: ICO price rows → LAK landed-cost + suggested-retail rows."""

from __future__ import annotations

from bst_coffee.coffee_cost import LandedRates, calculate_lak_cost
from bst_coffee.selling_price import DEFAULT_MARGIN, suggest_retail_price


def build_cost_report(
    rows: list[dict],
    exchange_rate: float | None = None,
    margin: float = DEFAULT_MARGIN,
    rates: LandedRates | None = None,
) -> list[dict]:
    """Return rows enriched with ``lak_cost`` and ``suggested_retail_lak``.

    Each input row must contain a numeric ``price_usd``. The landed-cost
    formula is delegated to :func:`bst_coffee.coffee_cost.calculate_lak_cost`
    and the retail price to :func:`bst_coffee.selling_price.suggest_retail_price`
    (the gross-margin formula — reused, never re-implemented), so ``margin`` is
    the gross-margin fraction in ``[0, 1)`` (default :data:`DEFAULT_MARGIN`).
    ``rates`` (#220) is threaded straight into ``calculate_lak_cost``: ``None``
    (default) keeps the legacy ``× LANDED_MULTIPLIER`` landed cost — so every
    existing caller/test is unchanged — while a :class:`LandedRates` switches to
    the itemized model. Output rows are new dicts — input rows are not mutated.
    Empty input returns an empty list. A missing or non-numeric ``price_usd``
    raises ``ValueError`` whose message identifies the offending row index.
    """
    # Validate margin once via the canonical [0,1) bounds before the row loop —
    # 0.0 cost → 0.0, no re-implementation. This delegates to the authoritative
    # contract (not a parallel bounds check) AND makes rejection deterministic
    # regardless of row count, so empty-input + bad-margin errors instead of
    # silently writing an empty file.
    suggest_retail_price(0.0, margin)
    out: list[dict] = []
    for index, row in enumerate(rows):
        if "price_usd" not in row:
            raise ValueError(f"row index {index}: missing 'price_usd'")
        try:
            price_usd = float(row["price_usd"])
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"row index {index}: 'price_usd' is not numeric ({row['price_usd']!r})"
            ) from exc
        lak_cost = calculate_lak_cost(
            price_usd, exchange_rate=exchange_rate, rates=rates
        )
        retail = suggest_retail_price(lak_cost, margin)
        out.append({**row, "lak_cost": lak_cost, "suggested_retail_lak": retail})
    return out
