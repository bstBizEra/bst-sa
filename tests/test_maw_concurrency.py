"""Tests for PaneGate serialization and drive_many (P7/ADR-0006 implementation)."""

from __future__ import annotations

import subprocess
import threading
import time
from pathlib import Path
from unittest.mock import patch

import pytest

from bst_coffee.maw.concurrency import PaneGate, drive_many
from bst_coffee.maw.orchestrator import DriveResult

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


def test_drive_many_concurrent_execution() -> None:
    """drive_many calls drive() once per issue and collects all results."""
    seen: list[int] = []
    seen_lock = threading.Lock()

    def fake_drive(issue, *, reader, dispatcher, max_iterations, dry_run):
        with seen_lock:
            seen.append(issue)
        return DriveResult(actions=[], halt="done", pr=None)

    with patch("bst_coffee.maw.concurrency.drive", side_effect=fake_drive):
        results = drive_many(
            [1, 2],
            reader=object(),
            dispatcher=object(),
            max_iterations=5,
        )

    assert sorted(seen) == [1, 2]
    assert len(results) == 2
    assert all(r.halt == "done" for r in results)


def test_drive_many_failure_isolation() -> None:
    """A drive() exception returns halt='error'; sibling issues complete normally."""

    def fake_drive(issue, *, reader, dispatcher, max_iterations, dry_run):
        if issue == 99:
            raise RuntimeError("injected failure")
        return DriveResult(actions=[], halt="done", pr=None)

    with patch("bst_coffee.maw.concurrency.drive", side_effect=fake_drive):
        results = drive_many(
            [1, 99],
            reader=object(),
            dispatcher=object(),
            max_iterations=5,
        )

    assert len(results) == 2
    assert results[0].halt == "done"          # issue 1 succeeded
    assert results[1].halt == "error"         # issue 99 failed
    assert results[1].actions == []
    assert results[1].pr is None


def test_drive_many_dry_run_propagation() -> None:
    """dry_run kwarg is forwarded verbatim to every drive() call."""
    seen_dry: list[bool] = []

    def fake_drive(issue, *, reader, dispatcher, max_iterations, dry_run):
        seen_dry.append(dry_run)
        return DriveResult(actions=[], halt="done", pr=None)

    with patch("bst_coffee.maw.concurrency.drive", side_effect=fake_drive):
        drive_many(
            [7],
            reader=object(),
            dispatcher=object(),
            max_iterations=3,
            dry_run=False,
        )

    assert seen_dry == [False]


def test_drive_many_order_preserved() -> None:
    """Results are in the same order as input issues regardless of completion order."""
    # Issue 1 is slow, 3 and 2 are fast — results must still be [3, 1, 2].
    delays = {3: 0.0, 1: 0.06, 2: 0.0}
    _real_sleep = time.sleep

    def fake_drive(issue, *, reader, dispatcher, max_iterations, dry_run):
        _real_sleep(delays[issue])
        return DriveResult(actions=[], halt=f"done-{issue}", pr=None)

    with patch("bst_coffee.maw.concurrency.drive", side_effect=fake_drive):
        results = drive_many(
            [3, 1, 2],
            reader=object(),
            dispatcher=object(),
            max_iterations=5,
        )

    assert [r.halt for r in results] == ["done-3", "done-1", "done-2"]


def test_drive_many_empty_issues() -> None:
    """Empty issues list returns [] without calling drive()."""
    with patch("bst_coffee.maw.concurrency.drive") as mock_drive:
        results = drive_many(
            [],
            reader=object(),
            dispatcher=object(),
            max_iterations=5,
        )

    assert results == []
    mock_drive.assert_not_called()


def test_drive_many_returns_results_in_issue_order() -> None:
    """drive_many results are in input order; GatedDispatcher is passed to drive()."""
    from bst_coffee.maw.concurrency import GatedDispatcher

    def fake_drive(issue, *, reader, dispatcher, max_iterations, dry_run):
        assert isinstance(dispatcher, GatedDispatcher), (
            f"expected GatedDispatcher, got {type(dispatcher)}"
        )
        return DriveResult(actions=[], halt=f"done-{issue}", pr=None)

    with patch("bst_coffee.maw.concurrency.drive", side_effect=fake_drive):
        results = drive_many(
            [3, 1, 2],
            reader=object(),
            dispatcher=object(),
            max_iterations=5,
        )

    assert [r.halt for r in results] == ["done-3", "done-1", "done-2"]


def test_drive_many_isolates_per_issue_failure() -> None:
    """A drive() exception yields halt='error'; sibling issues still complete."""

    def fake_drive(issue, *, reader, dispatcher, max_iterations, dry_run):
        if issue == 42:
            raise ValueError("injected")
        return DriveResult(actions=[], halt="done", pr=None)

    with patch("bst_coffee.maw.concurrency.drive", side_effect=fake_drive):
        results = drive_many(
            [10, 42],
            reader=object(),
            dispatcher=object(),
            max_iterations=5,
        )

    assert results[0].halt == "done"
    assert results[1].halt == "error"
    assert results[1].pr is None


def test_drive_many_propagates_dry_run() -> None:
    """dry_run=False is forwarded verbatim to every drive() call."""
    captured: list[bool] = []

    def fake_drive(issue, *, reader, dispatcher, max_iterations, dry_run):
        captured.append(dry_run)
        return DriveResult(actions=[], halt="done", pr=None)

    with patch("bst_coffee.maw.concurrency.drive", side_effect=fake_drive):
        drive_many(
            [5],
            reader=object(),
            dispatcher=object(),
            max_iterations=3,
            dry_run=False,
        )

    assert captured == [False]


def test_gated_dispatcher_acquires_per_pane_gate() -> None:
    """GatedDispatcher acquires the per-pane gate before delegating to inner."""
    from bst_coffee.maw.concurrency import GatedDispatcher, PaneGate

    log: list[str] = []

    class _TrackingGate(PaneGate):
        def __init__(self, name: str) -> None:
            super().__init__()
            self._name = name

        def acquire(self) -> None:
            log.append(f"acquire:{self._name}")
            super().acquire()

        def release(self) -> None:
            super().release()
            log.append(f"release:{self._name}")

    class _RecordingInner:
        def dispatch(self, pane: int, text: str, *, issue: int) -> None:
            log.append(f"dispatch:{pane}")

    gates = {1: _TrackingGate("p1"), 2: _TrackingGate("p2"), 3: _TrackingGate("p3")}
    gd = GatedDispatcher(_RecordingInner(), gates)
    gd.dispatch(2, "mission-body", issue=99)

    assert log == ["acquire:p2", "dispatch:2", "release:p2"], (
        f"unexpected gate/dispatch sequence: {log}"
    )


def test_no_unrelated_modifications() -> None:
    """Branch diff vs origin/main only touches the drive_many implementation surface."""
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
        # feat(maw): P7 drive_many — ThreadPoolExecutor impl (ADR-0006 prereq).
        "src/bst_coffee/maw/concurrency.py",
        "tests/test_maw_concurrency.py",
        "CHANGELOG.md",
        "pyproject.toml",
        "tests/test_contributors.py",
        "memory/INDEX.md",
        # feat(maw): ADR-0006 GatedDispatcher wired into drive_many (v0.39.0).
        "src/bst_coffee/maw/orchestrator.py",
    }
    anchor = frozenset({"src/bst_coffee/maw/concurrency.py"})
    if not files & anchor:
        pytest.skip("not on the drive-many-impl branch (anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
