"""L0-G5 Audit Sink — agent-side client.

The client every L0 gate uses to write into the operator-side sink server.
Built on stdlib ``urllib.request``; no third-party dependencies.

Phase 1: HMAC bearer auth, no mTLS.

Failure contract
----------------

``log_halt`` / ``log_audit`` return ``True`` only on HTTP 200. They return
``False`` on any non-200 response. They raise ``SinkUnavailableError`` on
connection-level failures (server unreachable, timeout). The caller is
expected to fail-closed on either signal: a return of False OR an
exception means the entry is NOT durable and the call site must abort.

``record_event`` satisfies the ``SinkClient`` Protocol declared in
``bst_coffee.l0.shim`` (used by the G1 ToolShim). It dispatches by
``event_type`` to the appropriate stream (halt vs audit). It does NOT
return failure information to the caller — the G1 shim integration that
fail-closes on sink unavailability is tracked separately (issue #44 +
follow-up).
"""

from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request
from typing import Any

# Event types that route to the halt stream rather than the general audit
# stream. The shim's ``_log_call`` emits these for HALT_SOFT / HALT_HARD
# verdicts.
_HALT_EVENT_TYPES: set[str] = {"halt_soft", "halt_hard", "halt_event", "chain_head_signed"}


class SinkUnavailableError(Exception):
    """Raised when the sink server is unreachable (connection-level failure).

    Distinct from the False return of ``log_halt`` / ``log_audit``, which
    signals an application-level rejection (401, 503, etc.). Both signals
    mean the entry is NOT durable; callers must fail-closed on either.
    """


class SinkClient:
    """Agent-side HTTP client for the L0 evidence sink.

    Parameters
    ----------
    base_url
        Write-port base URL, e.g. ``http://127.0.0.1:38001``.
    hmac_secret
        Shared secret for HMAC bearer auth. Used as the bearer token
        string directly in Phase 1; mTLS upgrade is a follow-up.
    agent_host_id
        Identity-bound field stamped on every entry (G4 §3, criterion 6).
    agent_process_pid
        Identity-bound field stamped on every entry.
    timeout
        Per-request timeout in seconds. Default 5.
    """

    def __init__(
        self,
        *,
        base_url: str,
        hmac_secret: str,
        agent_host_id: str = "unknown-host",
        agent_process_pid: int | None = None,
        timeout: float = 5.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = hmac_secret
        self._agent_host_id = agent_host_id
        self._agent_process_pid = (
            agent_process_pid if agent_process_pid is not None else 0
        )
        self._timeout = timeout

    def log_halt(self, event: dict[str, Any]) -> bool:
        """Append to the halt stream. Returns True iff server returned 200.

        Raises ``SinkUnavailableError`` on connection failure / timeout.
        """
        return self._post("/log/halt", event)

    def log_audit(self, event: dict[str, Any]) -> bool:
        """Append to the audit stream. Returns True iff server returned 200.

        Raises ``SinkUnavailableError`` on connection failure / timeout.
        """
        return self._post("/log/audit", event)

    def record_event(self, event: dict[str, Any]) -> None:
        """Satisfies the ``SinkClient`` Protocol from ``shim.py``.

        Dispatches halt events to ``/log/halt`` and everything else to
        ``/log/audit``. Swallows the bool return; G1 shim integration that
        fail-closes on this is tracked separately. Re-raises
        ``SinkUnavailableError`` so connection-level failures propagate.
        """
        event_type = event.get("event_type", "")
        if event_type in _HALT_EVENT_TYPES:
            self.log_halt(event)
        else:
            self.log_audit(event)

    def probe_health(self) -> bool:
        """Probe ``GET /health`` on the write port.

        Returns ``True`` iff the server responds with HTTP 200. Returns
        ``False`` on any non-200 or connection-level failure (does not raise).
        Used by RuntimeMonitor for responsibility 3 (sink health probe).
        """
        req = urllib.request.Request(
            url=self._base_url + "/health",
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                return resp.status == 200
        except (
            urllib.error.HTTPError,
            urllib.error.URLError,
            socket.timeout,
            ConnectionError,
            TimeoutError,
        ):
            return False

    def _post(self, route: str, event: dict[str, Any]) -> bool:
        payload = dict(event)
        # Identity-bound fields per G4 §3 / criterion 6.
        payload.setdefault("agent_host_id", self._agent_host_id)
        payload.setdefault("agent_process_pid", self._agent_process_pid)
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url=self._base_url + route,
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": "HMAC " + self._token,
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                return resp.status == 200
        except urllib.error.HTTPError as e:
            # Non-200 HTTP responses: 401, 503, etc. Application-level
            # rejection — return False, do not raise.
            return False
        except (urllib.error.URLError, socket.timeout, ConnectionError, TimeoutError) as e:
            # Connection-level failure — server unreachable. Fail-closed
            # signal.
            raise SinkUnavailableError(
                f"sink unreachable at {self._base_url}: {type(e).__name__}: {e}"
            ) from None
