"""Tests for PaneGate serialization and drive_many stub (P7/ADR-0005 skeleton)."""

from __future__ import annotations

import subprocess
import threading
import time
from pathlib import Path

import pytest

from bst_coffee.maw.concurrency import PaneGate, drive_many

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_pane_gate_serializes_concurrent_dispatches() -> None:
    """PaneGate prevents two threads from holding the gate simultaneously."""
    gate = PaneGate()
    log: list[str] = []
    _log_lock = threading.Lock()

    entered = threading.Event()
    release = threading.Event()

    def holder() -> None:
        with gate:
            with _log_lock:
                log.append("A-in")
            entered.set()
            release.wait(timeout=2.0)
            with _log_lock:
                log.append("A-out")

    def waiter() -> None:
        entered.wait(timeout=1.0)
        with gate:
            with _log_lock:
                log.append("B-in")

    t1 = threading.Thread(target=holder, daemon=True)
    t2 = threading.Thread(target=waiter, daemon=True)
    t1.start()
    t2.start()

    entered.wait(timeout=1.0)
    time.sleep(0.05)  # let waiter block on acquire

    with _log_lock:
        snap = list(log)
    assert "B-in" not in snap, (
        f"gate did not serialize: B entered while A held gate; log={snap}"
    )

    release.set()
    t1.join(timeout=2.0)
    t2.join(timeout=2.0)

    assert "A-out" in log and "B-in" in log, f"threads did not complete: {log}"
    assert log.index("A-out") < log.index("B-in"), (
        f"B entered before A exited — gate failed to serialize: {log}"
    )


def test_drive_many_raises_not_implemented() -> None:
    """drive_many raises NotImplementedError until ADR-0005 is approved."""
    with pytest.raises(NotImplementedError, match="ADR-0005"):
        drive_many([], reader=object(), dispatcher=object(), max_iterations=1)  # type: ignore[arg-type]


def test_no_unrelated_modifications() -> None:
    """Branch diff vs origin/main only touches the P7 skeleton surface."""
    result = subprocess.run(
        ["git", "diff", "--name-only", "origin/main...HEAD"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        check=False,
    )
    if result.returncode != 0:
        pytest.skip("git diff against origin/main unavailable")
    files = {line.strip() for line in result.stdout.splitlines() if line.strip()}
    expected = {
        # feat(maw): P7 PaneGate + drive_many skeleton — ADR-0005 prereq.
        "src/bst_coffee/maw/concurrency.py",
        "tests/test_maw_concurrency.py",
        "memory/INDEX.md",
    }
    anchor = frozenset({"src/bst_coffee/maw/concurrency.py"})
    if not files & anchor:
        pytest.skip("not on the P7 skeleton branch (anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
