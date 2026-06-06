"""Batch cost report: ICO price rows → LAK landed-cost rows."""

from __future__ import annotations

from bst_coffee.coffee_cost import calculate_lak_cost


def build_cost_report(
    rows: list[dict], exchange_rate: float | None = None
) -> list[dict]:
    """Return a list of rows with a computed ``lak_cost`` per input row.

    Each input row must contain a numeric ``price_usd``. The function
    delegates to :func:`bst_coffee.coffee_cost.calculate_lak_cost` for
    the actual landed-cost formula (no re-implementation). Output rows
    are new dicts — input rows are not mutated. Empty input returns an
    empty list. A missing or non-numeric ``price_usd`` raises
    ``ValueError`` whose message identifies the offending row index.
    """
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
        lak_cost = calculate_lak_cost(price_usd, exchange_rate=exchange_rate)
        out.append({**row, "lak_cost": lak_cost})
    return out
