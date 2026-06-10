"""M4 end-to-end brain loop: CSV → compute → MemoryStore."""

from __future__ import annotations

import json
import os

from bst_coffee.csv_io import read_price_rows
from bst_coffee.memory.store import MemoryStore
from bst_coffee.pipeline import compute_selling_price


def pipeline_run(
    csv_path: str | os.PathLike,
    store: MemoryStore | None = None,
) -> list[dict]:
    if store is None:
        store = MemoryStore(":memory:")
    rows = read_price_rows(csv_path)
    results = []
    for row in rows:
        selling_price = compute_selling_price(price_cents_per_lb=row["price_usd"])
        key = f"{row.get('origin', 'unknown')}_{row.get('date', 'unknown')}"
        result = {**row, "selling_price": selling_price}
        store.add(topic=key, content=json.dumps(result), source_task="pipeline_run")
        results.append(result)
    return results
