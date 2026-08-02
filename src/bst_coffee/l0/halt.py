"""L0-G3 Halt mechanics — process-level enforcement of shim verdicts.

When ``ToolShim.check_call`` returns ``HALT_HARD`` or ``HALT_SOFT`` it has
only *named* the disposition. Actually carrying it out — terminating the
process, dropping into read-only mode — is the halt-controller's job.

Issue: #49.
Spec: L0 v0.4.1 G3 § halt mechanics (issue #26 comments).

Why a controller seam
---------------------

A direct ``os.kill(os.getpid(), signal.SIGTERM)`` call in the shim would
make ``ToolShim`` un-unit-testable: any test that exercised a HALT_HARD
path would attempt to terminate the test process itself. The controller
seam lets production use the real ``HaltController`` while tests inject
``RecordingHaltController`` and assert on the calls instead.

``_NullHaltController`` is the default when the shim is constructed
without an explicit controller — it preserves the pre-G3 behaviour where
HALT verdicts were returned but never enacted.
"""

from __future__ import annotations

import contextlib
import os
import signal
import sys
import time
from typing import Protocol, runtime_checkable

# --- Default drain window ---

# Five seconds matches the spec default for the SIGTERM → SIGKILL drain.
# Callers can override per-call via the ``drain_secs`` argument to
# ``halt_hard``, or per-instance via the ``HaltController(drain_secs=...)``
# constructor.
DEFAULT_DRAIN_SECS: float = 5.0

# Spec-defined exit code for a hard halt. 64 is also ``EX_USAGE`` in the
# BSD sysexits(3) table — chosen for the spec because it's outside the
# normal CI failure codes (1, 2) and distinguishable from typical
# process-killed-by-signal codes (128 + signum).
HALT_HARD_EXIT_CODE: int = 64


# --- Protocol ---


@runtime_checkable
class HaltControllerProtocol(Protocol):
    """Shape the shim talks to. Real and recording variants both satisfy it."""

    def halt_hard(self, drain_secs: float | None = None) -> None: ...

    def halt_soft(self) -> None: ...


# --- Real controller ---


class HaltController:
    """Real process-halt enforcement.

    ``halt_hard``: SIGTERM → drain → SIGKILL → ``os._exit(64)`` fallback.
    The supervisor MUST NOT auto-restart a process that exited via this
    path; that policy lives in the operator runbook, not in the controller.

    ``halt_soft``: no-op on its own — the sticky soft-halt flag lives on
    the shim. This method exists as an observability hook (subclasses can
    log, page, or update health endpoints) without changing the shim's
    sticky-flag behaviour.
    """

    def __init__(self, drain_secs: float = DEFAULT_DRAIN_SECS) -> None:
        if drain_secs < 0:
            raise ValueError(f"drain_secs must be >= 0, got {drain_secs!r}")
        self._drain_secs = drain_secs

    def halt_hard(self, drain_secs: float | None = None) -> None:
        """Carry out a hard halt: SIGTERM → drain → SIGKILL → exit 64.

        ``drain_secs`` (if provided) overrides the instance default for
        this one call. Used by the shim to honour an explicit
        per-construction drain window.
        """
        effective_drain = drain_secs if drain_secs is not None else self._drain_secs
        pid = os.getpid()

        if sys.platform == "win32":
            # Windows has no SIGKILL, and ``os.kill`` there forwards any signal
            # to TerminateProcess — so the POSIX sequence below would both raise
            # AttributeError on SIGKILL and kill us *before* the drain window
            # elapsed. Neither is acceptable on a fail-closed path.
            #
            # Drain first, then exit unconditionally. ``os._exit`` cannot fail
            # and cannot be trapped, so the guarantee that matters — this process
            # does not continue, and it ends with HALT_HARD_EXIT_CODE — holds
            # identically to POSIX. What Windows cannot offer is the SIGTERM
            # handler round-trip; the wall-clock drain window is preserved so
            # in-flight work gets the same grace period either way.
            time.sleep(effective_drain)
            os._exit(HALT_HARD_EXIT_CODE)

        os.kill(pid, signal.SIGTERM)
        time.sleep(effective_drain)
        # Process already gone — SIGTERM took. Fall through to the
        # explicit exit so we always end here.
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, signal.SIGKILL)
        # If we somehow reach this line, the kill signals didn't deliver
        # (highly unusual). Fall back to a hard ``os._exit`` so we don't
        # leak the process into the caller's logic.
        os._exit(HALT_HARD_EXIT_CODE)

    def halt_soft(self) -> None:
        # Observability hook for subclasses; the shim manages stickiness.
        return None


# --- Recording test double ---


class RecordingHaltController:
    """Test-time controller that records calls instead of acting on them.

    Tests inject this in place of ``HaltController`` so a HALT_HARD path
    in the shim won't terminate the pytest process. Inspect ``hard_calls``
    (a list of drain_secs values, one per call) and ``soft_calls`` (an
    integer count) to assert on the shim's behaviour.
    """

    def __init__(self) -> None:
        self.hard_calls: list[float] = []
        self.soft_calls: int = 0

    def halt_hard(self, drain_secs: float | None = None) -> None:
        self.hard_calls.append(
            drain_secs if drain_secs is not None else DEFAULT_DRAIN_SECS
        )

    def halt_soft(self) -> None:
        self.soft_calls += 1


# --- Null controller (the shim's default) ---


class _NullHaltController:
    """No-op controller — the shim's default when none is supplied.

    Preserves the pre-G3 behaviour of returning HALT verdicts without
    actually enacting them. Keeps existing callers of ``ToolShim()`` and
    ``ToolShim.from_env()`` working unchanged after G3 lands.
    """

    def halt_hard(self, drain_secs: float | None = None) -> None:
        return None

    def halt_soft(self) -> None:
        return None
