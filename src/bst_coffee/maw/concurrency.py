"""PaneGate serialization primitive and drive_many — P7/ADR-0006 implementation.

PaneGate serializes concurrent dispatches to the tmux pane channel via a
threading.Lock context manager. drive_many fans out drive() across multiple
issues with a ThreadPoolExecutor (max 3 workers); one failure never aborts
the others.
"""

from __future__ import annotations

import threading
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed

from bst_coffee.maw.orchestrator import Dispatcher, DriveResult, Reader, drive


class PaneGate:
    """Serializes concurrent dispatches to the tmux pane channel.

    A thin threading.Lock wrapper. Acquire with ``with gate:`` or the explicit
    ``acquire()`` / ``release()`` pair. Concurrent threads block on
    ``acquire()`` until the current holder calls ``release()`` — preventing
    interleaved ``tmux send-keys`` sequences across parallel drive() threads.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()

    def acquire(self) -> None:
        """Acquire the gate; blocks until the current holder releases."""
        self._lock.acquire()

    def release(self) -> None:
        """Release the gate."""
        self._lock.release()

    def __enter__(self) -> PaneGate:
        self.acquire()
        return self

    def __exit__(self, *_: object) -> None:
        self.release()


class GatedDispatcher:
    """Wraps an inner :class:`Dispatcher`; acquires the per-pane :class:`PaneGate`.

    Callers pass a ``pane_gates`` dict pre-allocated for panes 1–3.  Before each
    :meth:`dispatch` call the gate for that pane is acquired (blocking any other
    thread that holds it), so concurrent ``drive()`` threads never send interleaved
    ``tmux send-keys`` sequences to the same pane.
    """

    def __init__(self, inner: Dispatcher, pane_gates: dict[int, PaneGate]) -> None:
        self._inner = inner
        self._gates = pane_gates

    def dispatch(self, pane: int, text: str, *, issue: int) -> None:
        with self._gates[pane]:
            self._inner.dispatch(pane, text, issue=issue)


def drive_many(
    issues: Sequence[int],
    *,
    reader: Reader,
    dispatcher: Dispatcher,
    max_iterations: int,
    dry_run: bool = True,
) -> list[DriveResult]:
    """Fan out drive() across multiple issues with a ThreadPoolExecutor.

    Spawns at most ``min(len(issues), 3)`` worker threads, one per issue.
    Each thread gets a :class:`GatedDispatcher` backed by pre-allocated
    per-pane :class:`PaneGate` objects so dispatches to the same pane are
    serialized. A failing ``drive()`` (any exception) is caught and returns
    ``DriveResult(actions=[], halt='error', pr=None)`` — one failure never
    aborts sibling issues. Results are in the same order as the input sequence.
    """
    if not issues:
        return []

    pane_gates: dict[int, PaneGate] = {1: PaneGate(), 2: PaneGate(), 3: PaneGate()}
    gated = GatedDispatcher(dispatcher, pane_gates)
    max_workers = min(len(issues), 3)

    def _run_one(issue: int) -> DriveResult:
        try:
            return drive(
                issue,
                reader=reader,
                dispatcher=gated,
                max_iterations=max_iterations,
                dry_run=dry_run,
            )
        except Exception:  # noqa: BLE001
            return DriveResult(actions=[], halt="error", pr=None)

    results: dict[int, DriveResult] = {}
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        future_to_issue = {pool.submit(_run_one, issue): issue for issue in issues}
        for future in as_completed(future_to_issue):
            results[future_to_issue[future]] = future.result()

    return [results[issue] for issue in issues]
