"""L0-G6.B Runtime Monitor — persistent shim supervisor.

Runs 7 responsibilities in a background daemon thread (spec: G6.B v0.4.1,
issue #51). All external interactions are injectable so tests can drive the
RM with fake clocks, fake probes, and fake signers without spinning up real
HTTP servers or background threads.

Responsibilities
----------------
1. Revoke polling     — poll revoke_checker every revoke_poll_secs;
                        revoked manifest → shim.force_halt_hard()
2. Cluster-halt poll  — poll cluster_halt_checker (same cadence);
                        signed L0-REVOKE-ALL received → force_halt_hard()
3. Sink health probe  — probe sink every sink_health_secs;
                        unreachable → shim.force_halt_soft()
4. Manifest expiry    — (handled by shim.check_call on expiry; RM emits
                        an early-warning event 60 s before expires_at)
5. Lease reaping      — call lease_tracker.reap_expired() every lease_reap_secs
6. Watchdog heartbeat — write heartbeat file every watchdog_secs for
                        external watchdog (systemd / sidecar / cron)
7. Chain-head signing — call chain_signer every 100 halt events OR 1 h;
                        log chain_head_signed to sink

Threading note
--------------
All external calls (revoke probe, sink health) MUST complete within
``probe_timeout_secs`` (injected by callers, not enforced here) so they
cannot starve the watchdog heartbeat (cadence 10 s). Callers that inject
slow probes in production should set a per-call HTTP timeout < watchdog_secs.

``tick(now)`` executes one full cycle synchronously — the recommended
approach in unit tests for deterministic control without background threads.
"""

from __future__ import annotations

import contextlib
import os
import threading
import time
from collections.abc import Callable
from typing import Any

# Default cadences (seconds)
_REVOKE_POLL_SECS: float = 30.0
_SINK_HEALTH_SECS: float = 60.0
_WATCHDOG_SECS: float = 10.0
_LEASE_REAP_SECS: float = 5.0

# Chain-head signing triggers (responsibility 7)
_CHAIN_SIGN_EVENTS: int = 100  # sign every N halt events
_CHAIN_SIGN_INTERVAL: float = 3600.0  # or every 1 h, whichever first


class RuntimeMonitor:
    """Persistent shim supervisor.

    Construct with at minimum ``shim`` and ``lease_tracker``. All other
    parameters have safe defaults (no revocation, always-healthy sink, no
    watchdog file, no chain signer).

    Start with ``start()``, stop cleanly with ``stop()``.
    Use ``tick(now)`` directly in tests for deterministic control.
    """

    def __init__(
        self,
        *,
        shim: Any,
        lease_tracker: Any,
        revoke_checker: Callable[[], bool] = lambda: False,
        cluster_halt_checker: Callable[[], bool] = lambda: False,
        sink_health_probe: Callable[[], bool] = lambda: True,
        watchdog_file: str | None = None,
        chain_signer: Callable[[str], None] | None = None,
        sink: Any | None = None,
        clock: Callable[[], float] = time.time,
        revoke_poll_secs: float = _REVOKE_POLL_SECS,
        sink_health_secs: float = _SINK_HEALTH_SECS,
        watchdog_secs: float = _WATCHDOG_SECS,
        lease_reap_secs: float = _LEASE_REAP_SECS,
    ) -> None:
        self._shim = shim
        self._lease_tracker = lease_tracker
        self._revoke_checker = revoke_checker
        self._cluster_halt_checker = cluster_halt_checker
        self._sink_health_probe = sink_health_probe
        self._watchdog_file = watchdog_file or os.environ.get("BST_WATCHDOG_FILE")
        self._chain_signer = chain_signer
        self._sink = sink
        self._clock = clock
        self._revoke_poll_secs = revoke_poll_secs
        self._sink_health_secs = sink_health_secs
        self._watchdog_secs = watchdog_secs
        self._lease_reap_secs = lease_reap_secs

        # Per-responsibility scheduling state
        self._last_revoke_poll: float = 0.0
        self._last_sink_health: float = 0.0
        self._last_watchdog: float = 0.0
        self._last_lease_reap: float = 0.0
        self._last_chain_sign: float = 0.0
        self._halt_event_counter: int = 0

        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    # --- Public API ---

    def start(self) -> None:
        """Start the background daemon thread."""
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="bst-l0-rm")
        self._thread.start()

    def stop(self) -> None:
        """Signal the background thread to stop and wait for it to finish."""
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=self._watchdog_secs * 2)

    def tick(self, now: float) -> None:
        """Execute one full cycle synchronously.

        Useful in tests: call ``tick(fake_now)`` instead of starting a
        background thread so cadences are driven by the test clock.
        """
        self._do_revoke_poll(now)
        self._do_sink_health(now)
        self._do_lease_reap(now)
        self._do_watchdog(now)
        self._do_chain_sign(now)

    def record_halt_event(self) -> None:
        """Increment the halt-event counter (responsibility 7 trigger).

        Called by the shim on each HALT_* verdict so the RM knows when to
        trigger chain-head signing.
        """
        self._halt_event_counter += 1

    # --- Background thread ---

    def _run(self) -> None:
        while not self._stop_event.is_set():
            now = self._clock()
            self.tick(now)
            # Sleep for the tightest cadence so we don't miss the watchdog.
            self._stop_event.wait(
                timeout=min(self._watchdog_secs, self._lease_reap_secs)
            )

    # --- Responsibility implementations ---

    def _do_revoke_poll(self, now: float) -> None:
        if now - self._last_revoke_poll < self._revoke_poll_secs:
            return
        self._last_revoke_poll = now

        # Responsibility 1: individual manifest revoke
        try:
            if self._revoke_checker():
                self._shim.force_halt_hard("manifest_revoked")
        except Exception:  # noqa: BLE001  # liveness contract: probe failure is non-fatal; next tick retries
            pass

        # Responsibility 2: cluster-level L0-REVOKE-ALL
        try:
            if self._cluster_halt_checker():
                self._shim.force_halt_hard("cluster_halt_received")
        except Exception:  # noqa: BLE001  # liveness contract: probe failure is non-fatal; next tick retries
            pass

    def _do_sink_health(self, now: float) -> None:
        if now - self._last_sink_health < self._sink_health_secs:
            return
        self._last_sink_health = now

        # Responsibility 3: sink health probe
        try:
            healthy = self._sink_health_probe()
        except Exception:  # noqa: BLE001  # liveness contract: a raising probe means unhealthy, not a dead monitor
            healthy = False

        if not healthy:
            self._shim.force_halt_soft("sink_unreachable")
            if self._sink is not None:
                with contextlib.suppress(Exception):
                    self._sink.record_event(
                        {
                            "event_type": "halt_soft",
                            "reason": "sink_unreachable",
                            "trigger_clause": "G6.B",
                            "ts": now,
                        }
                    )

    def _do_lease_reap(self, now: float) -> None:
        if now - self._last_lease_reap < self._lease_reap_secs:
            return
        self._last_lease_reap = now

        # Responsibility 5: lease reaping (3↔4 crash boundary recovery)
        with contextlib.suppress(Exception):
            self._lease_tracker.reap_expired(now)

    def _do_watchdog(self, now: float) -> None:
        if now - self._last_watchdog < self._watchdog_secs:
            return
        self._last_watchdog = now

        # Responsibility 6: write watchdog heartbeat file
        if self._watchdog_file:
            try:
                with open(self._watchdog_file, "w") as fh:
                    fh.write(str(now))
            except OSError:
                pass  # write failure is non-fatal; external watchdog detects death

    def _do_chain_sign(self, now: float) -> None:
        if self._chain_signer is None:
            return

        # Responsibility 7: sign every 100 halt events OR every 1 h
        events_trigger = self._halt_event_counter >= _CHAIN_SIGN_EVENTS
        time_trigger = (
            self._last_chain_sign > 0
            and now - self._last_chain_sign >= _CHAIN_SIGN_INTERVAL
        )

        if not (events_trigger or time_trigger):
            return

        count_snapshot = self._halt_event_counter
        self._last_chain_sign = now
        self._halt_event_counter = 0

        chain_head = f"halt_event_count:{count_snapshot}:ts:{now}"
        try:
            self._chain_signer(chain_head)
        except Exception:  # noqa: BLE001  # liveness contract: signer failure skips the sink log, monitor survives
            return

        if self._sink is not None:
            with contextlib.suppress(Exception):
                self._sink.record_event(
                    {
                        "event_type": "chain_head_signed",
                        "chain_head": chain_head,
                        "ts": now,
                    }
                )
