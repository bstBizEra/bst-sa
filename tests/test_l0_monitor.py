"""Tests for L0-G6.B RuntimeMonitor (issue #51).

Covers the 4 tests from the spec acceptance matrix. All tests use ``tick()``
for deterministic control — no background threads are started.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from bst_coffee.l0.lease import _REAP_GRACE_SECS, LeaseTracker
from bst_coffee.l0.monitor import _LEASE_REAP_SECS, RuntimeMonitor

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


class CapturingSink:
    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    def record_event(self, event: dict[str, Any]) -> None:
        self.events.append(event)


class RecordingShim:
    """Minimal shim double that records force_halt_* calls without acting."""

    def __init__(self) -> None:
        self.hard_calls: list[str] = []
        self.soft_calls: list[str] = []

    def force_halt_hard(self, reason: str) -> None:
        self.hard_calls.append(reason)

    def force_halt_soft(self, reason: str) -> None:
        self.soft_calls.append(reason)


# ---------------------------------------------------------------------------
# Spec test matrix (4 tests)
# ---------------------------------------------------------------------------


def test_monitor_reaps_on_schedule() -> None:
    """Advance fake clock past lease_reap_secs cadence: reap_expired called."""
    t = [0.0]
    sink = CapturingSink()
    tracker = LeaseTracker(sink=sink, clock=lambda: t[0])
    shim = RecordingShim()

    # Issue a lease at t=0
    lease = tracker.issue(
        capability="gh_comment",
        target="owner/repo#26",
        manifest_hash="abc",
        nonce="nonce-rm-1",
    )
    assert len(tracker.get_active()) == 1

    rm = RuntimeMonitor(
        shim=shim,
        lease_tracker=tracker,
        clock=lambda: t[0],
        lease_reap_secs=_LEASE_REAP_SECS,
    )

    # Advance past reap cadence AND past valid_until + grace
    t[0] = max(_LEASE_REAP_SECS + 1, lease.valid_until + _REAP_GRACE_SECS + 1)

    rm.tick(t[0])

    # Lease must be gone
    assert len(tracker.get_active()) == 0
    reaped = [e for e in sink.events if e.get("event_type") == "tool_call_lease_reaped"]
    assert len(reaped) >= 1


def test_monitor_sink_unreachable_halts_soft() -> None:
    """Inject failing sink health probe: force_halt_soft called, sink event captured."""
    sink = CapturingSink()
    shim = RecordingShim()
    tracker = LeaseTracker(sink=sink)

    probe_calls: list[int] = []

    def failing_probe() -> bool:
        probe_calls.append(1)
        return False

    rm = RuntimeMonitor(
        shim=shim,
        lease_tracker=tracker,
        sink_health_probe=failing_probe,
        sink=sink,
        clock=lambda: 1000.0,
        sink_health_secs=1.0,  # tight cadence so tick at t=1000 triggers
    )

    rm.tick(1000.0)

    assert len(probe_calls) >= 1
    assert "sink_unreachable" in shim.soft_calls

    halt_events = [
        e
        for e in sink.events
        if e.get("event_type") == "halt_soft" and e.get("reason") == "sink_unreachable"
    ]
    assert len(halt_events) >= 1


def test_monitor_watchdog_heartbeat(tmp_path: Path) -> None:
    """BST_WATCHDOG_FILE set: heartbeat file updated within watchdog cadence."""
    watchdog_path = str(tmp_path / "watchdog.txt")
    shim = RecordingShim()
    tracker = LeaseTracker()

    rm = RuntimeMonitor(
        shim=shim,
        lease_tracker=tracker,
        watchdog_file=watchdog_path,
        clock=lambda: 500.0,
        watchdog_secs=1.0,  # tight cadence
    )

    rm.tick(500.0)

    assert os.path.isfile(watchdog_path)
    content = Path(watchdog_path).read_text(encoding="utf-8").strip()
    assert content == "500.0"


def test_monitor_chain_head_signing() -> None:
    """Advance halt-event counter to 100: signer callback invoked, chain_head_signed logged."""
    sink = CapturingSink()
    shim = RecordingShim()
    tracker = LeaseTracker(sink=sink)

    signed: list[str] = []

    def signer(chain_head: str) -> None:
        signed.append(chain_head)

    rm = RuntimeMonitor(
        shim=shim,
        lease_tracker=tracker,
        chain_signer=signer,
        sink=sink,
        clock=lambda: 2000.0,
        # Set last_chain_sign to non-zero so time_trigger doesn't fire early;
        # we want the events_trigger path.
    )
    # Prime last_chain_sign to prevent the time-trigger path
    rm._last_chain_sign = 1.0

    # Record 100 halt events
    for _ in range(100):
        rm.record_halt_event()

    rm.tick(2000.0)

    # Signer must have been called
    assert len(signed) == 1
    assert "halt_event_count" in signed[0]

    # chain_head_signed event must appear in sink (halt stream)
    chain_events = [
        e for e in sink.events if e.get("event_type") == "chain_head_signed"
    ]
    assert len(chain_events) == 1
