"""L0-G6.A Tool Lease — per-call authorization token and lifecycle tracker.

Implements the per-call lifecycle described in G6.A + crash-boundary
semantics from G6-N1 (issue #51).

Lifecycle states (per spec)
---------------------------
1. Validated      — shim check_call returned ALLOW (pre-issue)
2. Issued         — LeaseTracker.issue() stored ToolLease; logged lease_issued
3. Started        — wrapper begins tool execution; logged tool_call_started
4. Completed      — wrapper returns; logged tool_call_completed
5. Consumed       — final state; removed from _active

Crash boundaries
----------------
1↔2  issuance failed mid-flight → log lease_issuance_failed, raise LeaseIssuanceError
3↔4  wrapper crash → RM reaps after valid_until + 30 s grace
4↔5  completed-not-consumed → tracked in _completed set; consume() deduplicates
post-restart → treat-as-abandoned (empty tracker; prior run leases are unknown)

Thread safety
-------------
All public methods acquire ``_lock`` (threading.Lock). The RuntimeMonitor
background thread calls ``reap_expired()`` concurrently with the main thread
calling ``issue()`` / ``complete()`` / ``consume()``.
"""

from __future__ import annotations

import os
import socket
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

# ---------------------------------------------------------------------------
# ULID helper
# ---------------------------------------------------------------------------


def _mint_ulid() -> str:
    """Pure-stdlib ULID: 48-bit ms timestamp + 80-bit random = 32 hex chars.

    Sortable by time within a millisecond; unique enough for per-call lease
    IDs. No external dependencies required (AC #8).
    Choice flagged here per spec: time+random hex rather than a third-party
    ULID library.
    """
    ts = int(time.time() * 1000)
    return f"{ts:012x}{os.urandom(10).hex()}"


# ---------------------------------------------------------------------------
# Sink protocol (local copy — avoids circular import with shim.py)
# ---------------------------------------------------------------------------


@runtime_checkable
class _SinkLike(Protocol):
    """Structural match for SinkClient.record_event. No shim.py import needed."""

    def record_event(self, event: dict[str, Any]) -> None: ...


class _NullSink:
    def record_event(self, event: dict[str, Any]) -> None:
        return None


# ---------------------------------------------------------------------------
# ToolLease dataclass
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ToolLease:
    """Immutable per-call authorization token minted by LeaseTracker.issue().

    All timestamp fields use wall-clock (time.time()) so they are meaningful
    in sink audit events and can be compared against manifests' expires_at.

    ``nonce_consumed`` stores the manifest nonce consumed for this call — a
    forensic cross-reference linking a lease in the audit log back to the
    manifest that authorized it without requiring a join on manifest_hash.
    """

    lease_id: str  # shim-minted ULID (not PID — avoids reuse)
    manifest_hash: str  # from MissionManifest.manifest_hash
    capability: str  # tool key (e.g. "gh_comment")
    target: str  # normalized target string
    issued_at: float  # wall-clock at issuance (time.time())
    valid_until: float  # issued_at + window_secs
    tool_call_id: str  # separate shim-minted ULID for the wrapper call
    agent_host_id: str  # socket.gethostname() at issuance
    agent_process_pid: int  # os.getpid() at issuance
    nonce_consumed: str  # manifest nonce (already recorded by SpentNonceLog)


# ---------------------------------------------------------------------------
# LeaseWindow config value object
# ---------------------------------------------------------------------------


@dataclass
class LeaseWindow:
    """Per-capability lease duration configuration.

    ``default_secs`` applies when a capability has no specific override.
    Pass ``overrides={"long_running_tool": 30.0}`` for tools that are known
    to take longer than the default 5-second window.
    """

    default_secs: float = 5.0
    overrides: dict[str, float] = field(default_factory=dict)

    def for_capability(self, cap: str) -> float:
        return self.overrides.get(cap, self.default_secs)


# ---------------------------------------------------------------------------
# Exception for crash boundary 1↔2
# ---------------------------------------------------------------------------


class LeaseIssuanceError(Exception):
    """Raised by LeaseTracker.issue() when issuance fails (crash boundary 1↔2).

    The shim catches this and converts it to a HALT_SOFT result with trigger
    clause G6-N1. The ``lease_issuance_failed`` sink event is logged by
    issue() before raising.
    """


# ---------------------------------------------------------------------------
# Overrun constants (G2-R2-#13)
# ---------------------------------------------------------------------------

# A lease older than 2× its window (capped at 5 min) while still in _active
# indicates the wrapper crashed without completing — the agent is in an unsafe
# state and the shim must HALT_HARD on the next check_call for that tool.
_OVERRUN_MULTIPLIER: float = 2.0
_OVERRUN_CAP_SECS: float = 5 * 60.0

# Grace window before the RM reaps an expired lease (crash boundary 3↔4).
_REAP_GRACE_SECS: float = 30.0


def _overrun_bound(window_secs: float) -> float:
    """Upper bound for G2-R2-#13: 2× window, capped at 5 min."""
    return min(_OVERRUN_MULTIPLIER * window_secs, _OVERRUN_CAP_SECS)


# ---------------------------------------------------------------------------
# LeaseTracker
# ---------------------------------------------------------------------------


class LeaseTracker:
    """Per-call lease lifecycle manager.

    ``_active`` holds all issued leases that have not yet been consumed or
    reaped. ``_completed`` is a subset of those lease IDs that have been
    ``complete()``d but not yet ``consume()``d (crash boundary 4↔5).

    Post-restart semantics: ``_active`` is empty on construction. Leases
    from a prior process run are treated as abandoned — the RM's first
    ``reap_expired()`` call finds nothing to reap. The operator runbook may
    override this by read-tailing the sink log and pre-populating the tracker
    before starting, but that is outside the scope of this module.
    """

    def __init__(
        self,
        *,
        lease_window: LeaseWindow | None = None,
        sink: _SinkLike | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._window = lease_window if lease_window is not None else LeaseWindow()
        self._sink = sink if sink is not None else _NullSink()
        self._clock = clock
        self._lock = threading.Lock()
        self._active: dict[str, ToolLease] = {}
        self._completed: set[str] = set()

    # --- Lifecycle methods ---

    def issue(
        self,
        *,
        capability: str,
        target: str,
        manifest_hash: str,
        nonce: str,
    ) -> ToolLease:
        """Mint a new ToolLease and store it in _active.

        Logs ``lease_issued`` to the sink on success.

        Crash boundary 1↔2: if lease construction or sink write fails, logs
        ``lease_issuance_failed`` and raises ``LeaseIssuanceError`` so the
        shim can return HALT_SOFT (G6-N1). The lease is never left in _active
        in a partial state.
        """
        now = self._clock()
        window = self._window.for_capability(capability)
        try:
            lease = ToolLease(
                lease_id=_mint_ulid(),
                manifest_hash=manifest_hash,
                capability=capability,
                target=target,
                issued_at=now,
                valid_until=now + window,
                tool_call_id=_mint_ulid(),
                agent_host_id=socket.gethostname(),
                agent_process_pid=os.getpid(),
                nonce_consumed=nonce,
            )
        except Exception as exc:
            self._sink.record_event(
                {
                    "event_type": "lease_issuance_failed",
                    "capability": capability,
                    "target": target,
                    "error": str(exc),
                    "ts": now,
                }
            )
            raise LeaseIssuanceError(f"lease construction failed: {exc}") from exc

        with self._lock:
            self._active[lease.lease_id] = lease

        try:
            self._sink.record_event(
                {
                    "event_type": "lease_issued",
                    "lease_id": lease.lease_id,
                    "tool_call_id": lease.tool_call_id,
                    "capability": capability,
                    "target": target,
                    "manifest_hash": manifest_hash,
                    "valid_until": lease.valid_until,
                    "ts": now,
                }
            )
        except Exception as exc:
            # Sink failure AFTER the lease is stored: remove and best-effort log.
            # The record_event call itself may also fail if the sink is dead —
            # wrap it so the LeaseIssuanceError is always what propagates.
            with self._lock:
                self._active.pop(lease.lease_id, None)
            try:
                self._sink.record_event(
                    {
                        "event_type": "lease_issuance_failed",
                        "capability": capability,
                        "target": target,
                        "error": f"sink unavailable: {exc}",
                        "ts": now,
                    }
                )
            except Exception:
                pass
            raise LeaseIssuanceError(
                f"sink unavailable during issuance: {exc}"
            ) from exc

        return lease

    def complete(self, lease_id: str) -> None:
        """Transition lease to completed-not-consumed state (crash boundary 4↔5).

        Logs ``tool_call_completed``. No-op if the lease is unknown (already
        reaped, already consumed, or never issued — all safe to ignore).
        """
        with self._lock:
            if lease_id not in self._active:
                return
            self._completed.add(lease_id)

        self._sink.record_event(
            {
                "event_type": "tool_call_completed",
                "lease_id": lease_id,
                "ts": self._clock(),
            }
        )

    def consume(self, lease_id: str) -> None:
        """Final lifecycle state: remove lease from _active.

        Logs ``tool_call_completed`` only if ``complete()`` was not already
        called — deduplication for crash boundary 4↔5 (completed-not-consumed).
        No-op for unknown lease IDs.
        """
        with self._lock:
            if lease_id not in self._active:
                return
            already_completed = lease_id in self._completed
            self._active.pop(lease_id)
            self._completed.discard(lease_id)

        if not already_completed:
            self._sink.record_event(
                {
                    "event_type": "tool_call_completed",
                    "lease_id": lease_id,
                    "ts": self._clock(),
                }
            )

    def reap_expired(self, now: float) -> list[ToolLease]:
        """Remove leases past valid_until + grace_secs and log lease_reaped.

        Called by RuntimeMonitor at regular intervals (crash boundary 3↔4).
        Returns the list of reaped leases for observability.
        """
        to_reap: list[ToolLease] = []
        with self._lock:
            for lease_id, lease in list(self._active.items()):
                if now > lease.valid_until + _REAP_GRACE_SECS:
                    to_reap.append(lease)
                    self._active.pop(lease_id)
                    self._completed.discard(lease_id)

        for lease in to_reap:
            self._sink.record_event(
                {
                    "event_type": "tool_call_lease_reaped",
                    "lease_id": lease.lease_id,
                    "capability": lease.capability,
                    "target": lease.target,
                    "issued_at": lease.issued_at,
                    "valid_until": lease.valid_until,
                    "reaped_at": now,
                    "ts": now,
                }
            )

        return to_reap

    def get_active(self) -> list[ToolLease]:
        """Snapshot of all currently active leases (for RM observability)."""
        with self._lock:
            return list(self._active.values())

    def get_overrun(self, capability: str, target: str, now: float) -> ToolLease | None:
        """Return an overrun lease for (capability, target) if one exists.

        A lease is overrun when ``now > lease.issued_at + overrun_bound``.
        Called by the shim before issuing a new lease to detect G2-R2-#13:
        a tool call that is still "active" beyond 2× its window indicates
        the agent wrapper crashed without consuming or completing the lease.
        """
        with self._lock:
            for lease in self._active.values():
                if lease.capability != capability or lease.target != target:
                    continue
                bound = _overrun_bound(lease.valid_until - lease.issued_at)
                if now > lease.issued_at + bound:
                    return lease
        return None
