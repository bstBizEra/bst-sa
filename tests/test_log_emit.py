"""Tests for M5 log governance — log_emit + pipeline_run emit wiring (issue #108)."""

from __future__ import annotations

import json
from pathlib import Path

from bst_coffee.memory.store import MemoryStore
from bst_coffee.pipeline_runner import pipeline_run


def _csv(tmp_path: Path, lines: list[str], name: str = "prices.csv") -> Path:
    p = tmp_path / name
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


TWO_ROWS = [
    "price_usd,origin,date",
    "100.0,Colombia,2024-01-01",
    "200.0,Ethiopia,2024-01-02",
]


def test_custom_emit_receives_all_events(tmp_path: Path) -> None:
    """2-row CSV + list collector → 4 events (start + 2 row_stored + complete)."""
    events: list[dict] = []
    pipeline_run(
        _csv(tmp_path, TWO_ROWS), store=MemoryStore(":memory:"), emit=events.append
    )
    assert len(events) == 4
    assert [e["event"] for e in events[1:3]] == ["pipeline.row_stored"] * 2


def test_emit_event_names(tmp_path: Path) -> None:
    """First event is pipeline.start, last is pipeline.complete."""
    events: list[dict] = []
    pipeline_run(
        _csv(tmp_path, TWO_ROWS), store=MemoryStore(":memory:"), emit=events.append
    )
    assert events[0]["event"] == "pipeline.start"
    assert events[-1]["event"] == "pipeline.complete"


def test_emit_complete_rows_processed(tmp_path: Path) -> None:
    """pipeline.complete carries rows_processed == 2."""
    events: list[dict] = []
    pipeline_run(
        _csv(tmp_path, TWO_ROWS), store=MemoryStore(":memory:"), emit=events.append
    )
    assert events[-1]["rows_processed"] == 2


def test_default_emit_goes_to_stderr(tmp_path: Path, capsys) -> None:
    """No custom emit → JSONL lines on stderr, nothing on stdout."""
    pipeline_run(_csv(tmp_path, TWO_ROWS), store=MemoryStore(":memory:"))
    captured = capsys.readouterr()
    assert captured.out == ""
    lines = [line for line in captured.err.splitlines() if line.strip()]
    assert len(lines) >= 1
    for line in lines:
        evt = json.loads(line)
        assert "ts" in evt and "event" in evt and "level" in evt


def test_none_emit_uses_default(tmp_path: Path) -> None:
    """emit=None smoke: does not raise."""
    pipeline_run(_csv(tmp_path, TWO_ROWS), store=MemoryStore(":memory:"), emit=None)


def test_empty_csv_emits_start_and_complete(tmp_path: Path) -> None:
    """Header-only CSV → exactly 2 events: start + complete (rows_processed=0)."""
    events: list[dict] = []
    pipeline_run(
        _csv(tmp_path, ["price_usd"]), store=MemoryStore(":memory:"), emit=events.append
    )
    assert [e["event"] for e in events] == ["pipeline.start", "pipeline.complete"]
    assert events[-1]["rows_processed"] == 0
