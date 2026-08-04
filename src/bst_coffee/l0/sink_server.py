"""L0-G5 Audit Sink — operator-side append-only log service.

Implements the evidence sink that every L0 gate (G1 shim, G3 halt mechanics,
G6 leases) writes to. Synchronous-confirmable: a POST returns 200 only after
``os.fsync()`` has succeeded on the underlying log file descriptor. If fsync
fails, the entry is not durable, and the server returns 503 so the caller
can fail-closed.

Spec: G4 v0.3 + v0.3.1 (spec-internal label "G4"; roadmap label "G5").
Issue: #45.

Phase 1 scope
-------------

- HTTP server (stdlib ``http.server``), bound to ``127.0.0.1`` only.
- HMAC bearer auth via ``Authorization: HMAC <token>``. mTLS Root C is a
  follow-up when M0 Root C is provisioned.
- HMAC-SHA256 chain: ``entry_hmac = HMAC(secret, prev_hmac || entry_json)``.
  First entry chains from ``HMAC(secret, b"")`` (the seed).
- Two streams behind separate routes: ``POST /log/halt`` and
  ``POST /log/audit``. Both share the same log file + chain (a single
  monotonic chain is simpler and matches G4 §1).
- Read-only ``GET /audit`` on a **separate port of its own**, reported as
  ``SinkServerHandles.read_port``. It is not derived from the write port —
  see ``start_servers`` for why the old ``write_port + 1`` rule was removed.
  The write token is NOT accepted on the read port; a separate read token (or
  no token in Phase 1 since the read port is localhost only) gates reads.
- No ``DELETE``, no ``PATCH``, no overwrite routes.

Out of scope (documented separately in the issue)
- G1 shim integration (shim uses an injectable SinkClient; integration is
  the consumer's job)
- mTLS client cert auth (Root C not yet provisioned)
- Remote/production deployment (Phase 1 localhost only)
- Log retention / rotation
"""

from __future__ import annotations

import hashlib
import hmac
import http.server
import json
import os
import socketserver
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# --- Constants ---

SCHEMA_VERSION: str = "1"
DEFAULT_LOG_PATH: str = "/opt/bst-sa-agent/audit.log"

# --- HMAC chain primitives ---


def hmac_seed(secret: bytes) -> bytes:
    """First entry's ``prev_hmac``: HMAC over the empty string.

    Using the empty-string HMAC (not a fixed sentinel) couples the seed to
    the secret, so two operators with different secrets cannot accidentally
    interleave chains.
    """
    return hmac.new(secret, b"", hashlib.sha256).digest()


def compute_entry_hmac(
    secret: bytes, prev_hmac: bytes, entry_canonical: bytes
) -> bytes:
    """``entry_hmac = HMAC(secret, prev_hmac || entry_json)`` (raw bytes)."""
    return hmac.new(secret, prev_hmac + entry_canonical, hashlib.sha256).digest()


def canonical_entry_json(entry_without_hmac: dict[str, Any]) -> bytes:
    """Deterministic JSON encoding for chain input: sorted keys, no whitespace."""
    return json.dumps(entry_without_hmac, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )


def verify_chain(
    *,
    log_path: Path,
    secret: bytes,
) -> tuple[bool, int | None]:
    """Verify the HMAC chain in ``log_path`` from the seed forward.

    Returns ``(True, None)`` if every entry's ``entry_hmac`` matches the
    forward-computed HMAC; ``(False, idx)`` with the zero-based index of the
    first broken entry otherwise. An empty log verifies vacuously as
    ``(True, None)``.
    """
    if not log_path.is_file():
        return (True, None)
    prev = hmac_seed(secret)
    for idx, line in enumerate(log_path.read_text(encoding="utf-8").splitlines()):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
            stored_hex = entry.pop("entry_hmac")
        except (json.JSONDecodeError, KeyError):
            return (False, idx)
        canonical = canonical_entry_json(entry)
        expected = compute_entry_hmac(secret, prev, canonical)
        try:
            stored = bytes.fromhex(stored_hex.removeprefix("sha256:"))
        except ValueError:
            return (False, idx)
        if not hmac.compare_digest(stored, expected):
            return (False, idx)
        prev = expected
    return (True, None)


# --- Server state ---


@dataclass
class LogState:
    """Per-server state: log file path, secret, prev_hmac, write lock."""

    log_path: Path
    secret: bytes
    _prev_hmac: bytes = field(init=False)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _fsync: Callable[[int], None] = field(default=os.fsync)
    _clock: Callable[[], float] = field(default=time.time)

    def __post_init__(self) -> None:
        # On startup, re-derive prev_hmac by walking the existing log so a
        # restart resumes the chain cleanly. If the log has been tampered
        # with, the chain advances from the corrupted state — verify_chain
        # is the truth surface for integrity checks.
        self._prev_hmac = hmac_seed(self.secret)
        if self.log_path.is_file():
            for line in self.log_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    stored_hex = json.loads(line)["entry_hmac"]
                    self._prev_hmac = bytes.fromhex(stored_hex.removeprefix("sha256:"))
                except (json.JSONDecodeError, KeyError, ValueError):
                    # Skip malformed lines for prev_hmac purposes; chain
                    # verification will surface the break.
                    continue

    def append_entry(
        self,
        *,
        client_event: dict[str, Any],
        stream: str,
    ) -> dict[str, Any]:
        """Append one entry under the write lock; return the stored entry.

        Raises ``OSError`` if ``os.fsync()`` fails; the handler converts that
        into a 503 response.
        """
        with self._lock:
            received_at = datetime.fromtimestamp(self._clock(), tz=UTC).isoformat()
            entry_without_hmac: dict[str, Any] = {
                "schema_version": SCHEMA_VERSION,
                "stream": stream,
                "received_at": received_at,
                **client_event,
            }
            canonical = canonical_entry_json(entry_without_hmac)
            entry_hmac_bytes = compute_entry_hmac(
                self.secret, self._prev_hmac, canonical
            )
            entry = {
                **entry_without_hmac,
                "entry_hmac": "sha256:" + entry_hmac_bytes.hex(),
            }
            # Write + fsync, then advance prev_hmac. If fsync fails, the
            # entry is not durable; do not advance prev_hmac so the next
            # successful write resumes from the last durable point.
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.log_path, "ab") as fh:
                fh.write(json.dumps(entry).encode("utf-8") + b"\n")
                fh.flush()
                self._fsync(fh.fileno())  # may raise OSError → 503
            self._prev_hmac = entry_hmac_bytes
            return entry


# --- Auth helpers ---


def _extract_bearer(headers: Any) -> str | None:
    """Return the bearer token from an ``Authorization: HMAC <token>`` header."""
    auth = headers.get("Authorization", "")
    if not auth.startswith("HMAC "):
        return None
    token = auth[len("HMAC ") :].strip()
    return token or None


def _tokens_match(presented: str | None, expected: str) -> bool:
    if presented is None:
        return False
    return hmac.compare_digest(presented.encode("utf-8"), expected.encode("utf-8"))


# --- Write port handler ---


def make_write_handler(
    *,
    state: LogState,
    write_token: str,
) -> type[http.server.BaseHTTPRequestHandler]:
    """Construct a handler bound to a specific LogState + write token."""

    class WriteHandler(http.server.BaseHTTPRequestHandler):
        # Silence default stderr noise during tests.
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return None

        def do_DELETE(self) -> None:  # noqa: N802
            # Append-only: no DELETE route exists.
            self._send_status(405, {"error": "method_not_allowed"})

        def do_PATCH(self) -> None:  # noqa: N802
            self._send_status(405, {"error": "method_not_allowed"})

        def do_GET(self) -> None:  # noqa: N802
            # /health is the only GET allowed on the write port — used by
            # RuntimeMonitor (G6.B responsibility 3) to probe sink liveness.
            # All other GETs are rejected; reads go to the read port.
            if self.path.rstrip("/") == "/health":
                self._send_status(200, {"status": "ok"})
                return
            self._send_status(405, {"error": "method_not_allowed"})

        def do_POST(self) -> None:  # noqa: N802
            if not _tokens_match(_extract_bearer(self.headers), write_token):
                self._send_status(401, {"error": "unauthorized"})
                return
            stream_path = self.path.rstrip("/")
            if stream_path == "/log/halt":
                stream = "halt"
            elif stream_path == "/log/audit":
                stream = "audit"
            else:
                self._send_status(404, {"error": "not_found"})
                return
            length = int(self.headers.get("Content-Length", "0") or "0")
            raw = self.rfile.read(length) if length > 0 else b""
            try:
                client_event = json.loads(raw or b"{}")
            except json.JSONDecodeError:
                self._send_status(400, {"error": "invalid_json"})
                return
            if not isinstance(client_event, dict):
                self._send_status(400, {"error": "event_not_object"})
                return
            try:
                stored = state.append_entry(client_event=client_event, stream=stream)
            except OSError as e:
                self._send_status(503, {"error": "fsync_failed", "detail": str(e)})
                return
            self._send_status(200, {"entry_hmac": stored["entry_hmac"]})

        def _send_status(self, code: int, body: dict[str, Any]) -> None:
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            payload = json.dumps(body).encode("utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    return WriteHandler


# --- Read port handler ---


def make_read_handler(
    *,
    state: LogState,
    read_token: str | None,
    write_token: str,
) -> type[http.server.BaseHTTPRequestHandler]:
    """Construct a read-only handler.

    The write token is *explicitly rejected* on the read port (criterion 7):
    any caller presenting the write token here gets 401. The read port
    accepts the separate ``read_token`` (or no token in Phase 1 if
    ``read_token`` is None and the surface is localhost-only — but for
    parity with criterion 7 we always require either a read token or no
    auth, never the write token).
    """

    class ReadHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return None

        def do_POST(self) -> None:  # noqa: N802
            self._send_status(405, {"error": "method_not_allowed"})

        def do_DELETE(self) -> None:  # noqa: N802
            self._send_status(405, {"error": "method_not_allowed"})

        def do_GET(self) -> None:  # noqa: N802
            presented = _extract_bearer(self.headers)
            # The write token is explicitly forbidden here, regardless of
            # whether a read token is configured.
            if presented is not None and _tokens_match(presented, write_token):
                self._send_status(401, {"error": "write_token_on_read_port"})
                return
            if read_token is not None and not _tokens_match(presented, read_token):
                self._send_status(401, {"error": "unauthorized"})
                return
            if self.path.rstrip("/") not in {"/audit", "/log/audit"}:
                self._send_status(404, {"error": "not_found"})
                return
            try:
                content = (
                    state.log_path.read_bytes() if state.log_path.is_file() else b""
                )
            except OSError as e:
                self._send_status(503, {"error": "log_read_failed", "detail": str(e)})
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def _send_status(self, code: int, body: dict[str, Any]) -> None:
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            payload = json.dumps(body).encode("utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    return ReadHandler


# --- Server bring-up ---


class _ThreadingServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    """One thread per request — keeps the test harness from blocking."""

    daemon_threads = True


@dataclass
class SinkServerHandles:
    """Return value from ``start_servers``; exposes the running threads + ports."""

    write_server: _ThreadingServer
    read_server: _ThreadingServer
    write_thread: threading.Thread
    read_thread: threading.Thread
    state: LogState

    @property
    def write_port(self) -> int:
        return self.write_server.server_address[1]

    @property
    def read_port(self) -> int:
        return self.read_server.server_address[1]

    def shutdown(self) -> None:
        self.write_server.shutdown()
        self.read_server.shutdown()
        self.write_server.server_close()
        self.read_server.server_close()
        self.write_thread.join(timeout=2)
        self.read_thread.join(timeout=2)


def start_servers(
    *,
    log_path: Path,
    secret: bytes,
    write_token: str,
    read_token: str | None = None,
    write_port: int = 0,
    read_port: int | None = None,
    fsync: Callable[[int], None] | None = None,
    clock: Callable[[], float] | None = None,
) -> SinkServerHandles:
    """Start write + read servers on ``127.0.0.1``; return handles.

    Port 0 means "ask the OS for a free port", and the OS guarantees the answer.
    Both ports default to 0, so both are *allocated*.

    They did not always be. ``read_port`` used to default to ``bound_write_port
    + 1`` — a specific port nobody had reserved, chosen on the assumption that
    the neighbour of a free port is also free. It usually is, which is why the
    guess survived. On Windows it periodically is not: WinNAT reserves *blocks*
    of the ephemeral range, and binding into an excluded block raises
    ``PermissionError: [WinError 10013]`` rather than ``EADDRINUSE``. Landing on
    an ``N`` whose ``N+1`` sits in a reserved block was a coin flip on every CI
    run, and it came up on a docs-only PR (#424).

    The adjacency bought nothing: no caller derives one port from the other —
    they read :attr:`SinkServerHandles.read_port`. **Do not reintroduce it.**

    Both parameters remain for a caller that needs fixed numbers; neither is
    used anywhere in this repo today, so no adjacency compatibility is preserved
    for the explicit case either — protecting a caller that does not exist is
    the speculative generality the Lean gate exists to cut.
    """
    state = LogState(log_path=log_path, secret=secret)
    if fsync is not None:
        state._fsync = fsync
    if clock is not None:
        state._clock = clock

    write_handler = make_write_handler(state=state, write_token=write_token)
    write_server = _ThreadingServer(("127.0.0.1", write_port), write_handler)

    if read_port is None:
        read_port = 0  # allocate, never derive — see the docstring
    read_handler = make_read_handler(
        state=state, read_token=read_token, write_token=write_token
    )
    read_server = _ThreadingServer(("127.0.0.1", read_port), read_handler)

    write_thread = threading.Thread(target=write_server.serve_forever, daemon=True)
    read_thread = threading.Thread(target=read_server.serve_forever, daemon=True)
    write_thread.start()
    read_thread.start()

    return SinkServerHandles(
        write_server=write_server,
        read_server=read_server,
        write_thread=write_thread,
        read_thread=read_thread,
        state=state,
    )
