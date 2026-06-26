"""PaneGate serialization primitive and drive_many stub — P7/ADR-0005 skeleton.

PaneGate serializes concurrent dispatches to the tmux pane channel via a
threading.Lock context manager. drive_many is a stub pending ADR-0005 sign-off.
"""

from __future__ import annotations

import threading
from collections.abc import Sequence

from bst_coffee.maw.orchestrator import Dispatcher, DriveResult, Reader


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


def drive_many(
    issues: Sequence[int],
    *,
    reader: Reader,
    dispatcher: Dispatcher,
    max_iterations: int,
    dry_run: bool = True,
) -> list[DriveResult]:
    """Fan out drive() across multiple issues concurrently — ADR-0005 skeleton.

    Implementation pending ADR-0005 approval and architecture sign-off.
    """
    raise NotImplementedError("drive_many: pending ADR-0005 approval")
