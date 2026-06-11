"""Tests for M4 pipeline_run() end-to-end brain loop (issue #103)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from bst_coffee.memory.store import MemoryStore
from bst_coffee.pipeline_runner import pipeline_run

REPO_ROOT = Path(__file__).resolve().parent.parent


def _csv(tmp_path: Path, lines: list[str], name: str = "prices.csv") -> Path:
    p = tmp_path / name
    p.write_text("\n".join(lines))
    return p


def test_well_formed(tmp_path: Path) -> None:
    """2-row CSV with price_usd, origin, date → 2 dicts each with selling_price float."""
    csv_file = _csv(tmp_path, [
        "price_usd,origin,date",
        "100.0,Colombia,2024-01-01",
        "200.0,Ethiopia,2024-01-02",
    ])
    store = MemoryStore(":memory:")
    results = pipeline_run(csv_file, store=store)
    assert len(results) == 2
    assert all(isinstance(r["selling_price"], float) for r in results)


def test_stores_in_memory(tmp_path: Path) -> None:
    """After pipeline_run, store.get(key) is non-None for each row's topic key."""
    csv_file = _csv(tmp_path, [
        "price_usd,origin,date",
        "150.0,Brazil,2024-03-01",
    ])
    store = MemoryStore(":memory:")
    pipeline_run(csv_file, store=store)
    assert store.get("Brazil_2024-03-01") is not None


def test_key_fallback(tmp_path: Path) -> None:
    """Row missing origin and date → topic key is 'unknown_unknown'."""
    csv_file = _csv(tmp_path, [
        "price_usd",
        "100.0",
    ])
    store = MemoryStore(":memory:")
    pipeline_run(csv_file, store=store)
    assert store.get("unknown_unknown") is not None


def test_empty_csv(tmp_path: Path) -> None:
    """Header-only file → [] and MemoryStore has 0 entries."""
    csv_file = _csv(tmp_path, ["price_usd"])
    store = MemoryStore(":memory:")
    results = pipeline_run(csv_file, store=store)
    assert results == []
    assert store.all() == []


def test_propagates_errors(tmp_path: Path) -> None:
    """Non-existent file → FileNotFoundError propagates unchanged."""
    with pytest.raises(FileNotFoundError):
        pipeline_run(tmp_path / "nonexistent.csv")


# ---------------------------------------------------------------------------
# Scope guard
# ---------------------------------------------------------------------------


def test_no_unrelated_modifications() -> None:
    """Diff vs origin/main touches only the M4 deliverable files."""
    result = subprocess.run(
        ["git", "diff", "--name-only", "origin/main", "HEAD"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        check=False,
    )
    if result.returncode != 0:
        pytest.fail("git diff against origin/main unavailable — add fetch-depth: 0 to CI checkout")
    files = {line.strip() for line in result.stdout.splitlines() if line.strip()}
    expected = {
        "src/bst_coffee/pipeline_runner.py",
        "tests/test_pipeline_runner.py",
        # feat/log-emit-m5 (#108): emit wiring + cumulative guard update
        "src/bst_coffee/log_emit.py",
        "tests/test_log_emit.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "pyproject.toml",
        "uv.lock",
    }
    if not files & expected:
        pytest.skip("not on the feat/pipeline-runner-m4 PR branch (expected files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
