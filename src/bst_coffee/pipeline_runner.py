"""M4 end-to-end brain loop: CSV → compute → MemoryStore."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field

from bst_coffee.csv_io import read_price_rows
from bst_coffee.log_emit import EmitFn, event, make_emit
from bst_coffee.memory.store import MemoryStore
from bst_coffee.pipeline import compute_selling_price


@dataclass
class RunResult:
    """M6 structured outcome of a pipeline run (issue #109)."""

    rows_processed: int
    rows_failed: int
    elapsed_ms: float
    results: list[dict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def pipeline_run(
    csv_path: str | os.PathLike,
    store: MemoryStore | None = None,
    emit: EmitFn | None = None,
) -> RunResult:
    started = time.monotonic()
    emit_fn = make_emit(emit)
    if store is None:
        store = MemoryStore(":memory:")
    errors: list[str] = []
    rows = read_price_rows(csv_path, errors=errors)
    emit_fn(event("pipeline.start", csv_path=str(csv_path)))
    for message in errors:
        emit_fn(event("pipeline.row_error", level="error", error=message))
    results: list[dict] = []
    for row in rows:
        key = f"{row.get('origin', 'unknown')}_{row.get('date', 'unknown')}"
        try:
            selling_price = compute_selling_price(price_cents_per_lb=row["price_usd"])
            result = {**row, "selling_price": selling_price}
            store.add(topic=key, content=json.dumps(result), source_task="pipeline_run")
        except Exception as exc:  # noqa: BLE001  # per-row failure isolation: record error, keep the run going
            message = f"Row {key!r} failed: {exc}"
            errors.append(message)
            emit_fn(event("pipeline.row_error", level="error", error=message))
            continue
        results.append(result)
        emit_fn(event("pipeline.row_stored", key=key))
    elapsed_ms = (time.monotonic() - started) * 1000.0
    run_result = RunResult(
        rows_processed=len(results),
        rows_failed=len(errors),
        elapsed_ms=elapsed_ms,
        results=results,
        errors=errors,
    )
    emit_fn(
        event(
            "pipeline.complete",
            rows_processed=run_result.rows_processed,
            rows_failed=run_result.rows_failed,
            elapsed_ms=run_result.elapsed_ms,
        )
    )
    return run_result
