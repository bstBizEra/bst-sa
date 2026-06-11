"""CSV I/O helpers — read price rows from a CSV file."""

from __future__ import annotations

import csv
import os


def read_price_rows(
    path: str | os.PathLike,
    errors: list[str] | None = None,
) -> list[dict]:
    """Read a CSV file and return rows as dicts with price_usd parsed to float.

    Args:
        path: Path to a CSV file that must contain a ``price_usd`` column.
        errors: M7 collector. ``None`` (default) keeps the original behavior:
            any non-numeric ``price_usd`` raises. When a list is passed,
            bad-price rows are skipped and a message is appended instead —
            the missing-column check still raises in both modes (caller
            error, not data error).

    Returns:
        List of row dicts; ``price_usd`` is float, all other columns are str.
        Returns ``[]`` for a header-only file (no data rows).

    Raises:
        ValueError: If ``price_usd`` column is absent; or (only when
            ``errors`` is None) any value is non-numeric.
    """
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None or "price_usd" not in reader.fieldnames:
            raise ValueError("CSV is missing required column 'price_usd'")
        rows: list[dict] = []
        for i, row in enumerate(reader):
            raw = row["price_usd"]
            try:
                row["price_usd"] = float(raw)
            except (ValueError, TypeError):
                message = f"Non-numeric price_usd at row {i}: {raw!r}"
                if errors is None:
                    raise ValueError(message) from None
                errors.append(message)
                continue
            rows.append(dict(row))
        return rows
