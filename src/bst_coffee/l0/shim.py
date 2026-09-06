"""L0-G1 Mission Validator — tool-shim + manifest validation.

Implements the keystone primitive of L0 enforcement: every mutation tool call
is validated against an operator-signed mission manifest before executing.
Without this gate, every "must deny unless mission grants" clause in the L0
spec is unenforceable.

Spec: G1 v0.2.1 + v0.4.1 consolidation (issue #26 comments).
Issue: #44.

State machine
-------------

The four verdicts (`ALLOW | DENY | HALT_SOFT | HALT_HARD`) form the response
surface a caller must handle:

- ``ALLOW``      — capability granted and target matches; tool may execute.
- ``DENY``       — capability absent / empty / target mismatch; refuse this
                   call but continue accepting others. No fail-closed posture.
- ``HALT_SOFT``  — recoverable validation failure (manifest expired, ambiguous
                   target). Agent should drop to read-only and surface the
                   condition; subsequent mutation calls keep returning
                   ``HALT_SOFT`` until manifest is refreshed.
- ``HALT_HARD``  — non-recoverable failure (no manifest, bad signature,
                   future-dated). Agent must abort the session.

Trigger-clause map
------------------

Each halt verdict carries a ``trigger_clause`` cross-referencing the spec
clause that made the call:

- ``G2-R2-#1``  — manifest absent
- ``G2-R2-#2``  — signature invalid / parse error
- ``G2-R2-#4``  — manifest expired
- ``G2-R2-#5``  — nonce recorded at session init (audit only; replay
                   protection is via expires_at + Ed25519 signature)
- ``G2-R2-#10`` — ambiguous target normalization
- ``G2-R2-#13`` — lease overrun (active lease past 2× window / 5-min cap)
- ``G3-N1``     — future-dated manifest (clock integrity)
- ``G6-N1``     — lease issuance failed (crash boundary 1↔2)

Spec counters
-------------

- Fail-closed conditions: **12**  (G2-R2-#1, #2, #4, #10, #13; G3-N1; G6-N1 + 5 sub-clauses)
  *(#5 demoted from fail-closed → audit-only in PR #75; replay protection rests on*
  *``expires_at`` + Ed25519 signature, not nonce re-recording.)*
"""

from __future__ import annotations

import enum
import fnmatch
import hashlib
import json
import os
import shlex
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from bst_coffee.l0.halt import (
    DEFAULT_DRAIN_SECS,
    HaltControllerProtocol,
    _NullHaltController,
)
from bst_coffee.l0.lease import LeaseIssuanceError, ToolLease

# --- Constants ---

# G3-N1 clock-integrity tolerance: manifests with `issued_at` more than this
# many seconds in the future are rejected. Five minutes covers reasonable
# clock skew between operator and agent hosts without opening the door to
# pre-signed manifests for a future actor.
CLOCK_SKEW_FUTURE_TOLERANCE_SEC: int = 5 * 60


# --- Verdicts ---


class Verdict(enum.Enum):
    """Possible outcomes of a single ``ToolShim.check_call``."""

    ALLOW = "ALLOW"
    DENY = "DENY"
    HALT_SOFT = "HALT_SOFT"
    HALT_HARD = "HALT_HARD"


@dataclass(frozen=True)
class ShimResult:
    """Return value from ``ToolShim.check_call``.

    ``trigger_clause`` is the spec-clause identifier that caused a halt
    (e.g. ``"G2-R2-#1"``). ``None`` for ALLOW / DENY.

    ``lease_id`` is the ULID of the ToolLease issued on ALLOW (G6.A). ``None``
    when no lease tracker is active (``_NullLeaseTracker`` path) or for any
    non-ALLOW verdict. Callers that need to call ``complete()`` / ``consume()``
    on the tracker use this value.
    """

    verdict: Verdict
    reason: str
    trigger_clause: str | None = None
    lease_id: str | None = None


# --- Sink protocol ---


@runtime_checkable
class SinkClient(Protocol):
    """Injectable audit sink. Implementations decide where events land.

    G1 keeps this abstract so tests can capture events without depending on
    G5's actual sink server being built.
    """

    def record_event(self, event: dict[str, Any]) -> None: ...


class _NullSink:
    """Drop-on-floor sink for callers that didn't supply one."""

    def record_event(self, event: dict[str, Any]) -> None:  # pragma: no cover
        return None


# --- Spent nonce log ---


class SpentNonceLog:
    """Per-session in-memory nonce dedup store.

    The session boundary is the instance lifetime: a fresh ``SpentNonceLog``
    means a fresh session. No persistence — restarting the agent process
    clears the log. (Manifest expiry, not nonce-log lifetime, bounds reuse
    risk across sessions.)
    """

    def __init__(self) -> None:
        self._spent: set[str] = set()

    def has_seen(self, nonce: str) -> bool:
        return nonce in self._spent

    def record(self, nonce: str) -> None:
        self._spent.add(nonce)

    def all_nonces(self) -> frozenset[str]:
        return frozenset(self._spent)


# --- Lease tracker protocol and null implementation (G6) ---


@runtime_checkable
class LeaseTrackerProtocol(Protocol):
    """G6 tool-lease lifecycle protocol.

    The shim uses structural typing (Protocol) so tests can pass any object
    that satisfies this shape without inheriting from a base class.
    ``_NullLeaseTracker`` is the default when no tracker is supplied.
    """

    def issue(
        self,
        *,
        capability: str,
        target: str,
        manifest_hash: str,
        nonce: str,
    ) -> ToolLease | None: ...

    def complete(self, lease_id: str) -> None: ...

    def consume(self, lease_id: str) -> None: ...

    def reap_expired(self, now: float) -> list[ToolLease]: ...

    def get_active(self) -> list[ToolLease]: ...

    def get_overrun(
        self, capability: str, target: str, now: float
    ) -> ToolLease | None: ...


class _NullLeaseTracker:
    """No-op lease tracker — used when G6 enforcement is not active.

    ``issue()`` returns ``None`` so the shim sets ``ShimResult.lease_id=None``
    on ALLOW. All other methods are silent no-ops.
    """

    def issue(
        self,
        *,
        capability: str,
        target: str,
        manifest_hash: str,
        nonce: str,
    ) -> None:
        return None

    def complete(self, lease_id: str) -> None:
        return None

    def consume(self, lease_id: str) -> None:
        return None

    def reap_expired(self, now: float) -> list:
        return []

    def get_active(self) -> list:
        return []

    def get_overrun(self, capability: str, target: str, now: float) -> None:
        return None


# --- Mission manifest ---


class ManifestError(Exception):
    """Raised when manifest load/verify fails.

    Carries a ``ShimResult`` payload so callers can surface the spec-clause
    that caused the failure (used by ``ToolShim.from_env`` to keep the load
    verdict around for the first ``check_call``).
    """

    def __init__(self, result: ShimResult) -> None:
        super().__init__(result.reason)
        self.result = result


@dataclass(frozen=True)
class MissionManifest:
    """A loaded + signature-verified mission manifest.

    Construct via ``MissionManifest.load_from_env``: the constructor itself
    is private-by-convention (frozen dataclass; do not bypass `load_from_env`
    in callers — verification happens there).
    """

    actor: str
    issued_at: float  # unix epoch seconds (UTC)
    expires_at: float
    nonce: str
    capabilities: dict[str, list[str]]
    manifest_hash: str
    pubkey_fingerprint: str

    def is_expired(self, now_ts: float) -> bool:
        return now_ts > self.expires_at

    def is_future_dated(self, now_ts: float) -> bool:
        return self.issued_at > now_ts + CLOCK_SKEW_FUTURE_TOLERANCE_SEC

    @classmethod
    def load_from_env(
        cls,
        *,
        env: dict[str, str] | None = None,
    ) -> MissionManifest:
        """Load + verify the active manifest.

        Reads ``$BST_MANIFEST_PATH`` (JSON file) and ``$BST_OPERATOR_PUBKEY_PATH``
        (PEM SubjectPublicKeyInfo for an Ed25519 public key), verifies the
        signature over the canonical payload, and returns a frozen instance.

        Raises ``ManifestError`` on any failure with the correct spec-clause
        attached.
        """
        env_map = env if env is not None else dict(os.environ)
        manifest_path = env_map.get("BST_MANIFEST_PATH")
        pubkey_path = env_map.get("BST_OPERATOR_PUBKEY_PATH")

        if not manifest_path or not Path(manifest_path).is_file():
            raise ManifestError(
                ShimResult(
                    verdict=Verdict.HALT_HARD,
                    reason="manifest_missing",
                    trigger_clause="G2-R2-#1",
                )
            )
        if not pubkey_path or not Path(pubkey_path).is_file():
            raise ManifestError(
                ShimResult(
                    verdict=Verdict.HALT_HARD,
                    reason="pubkey_missing",
                    trigger_clause="G2-R2-#1",
                )
            )

        raw = Path(manifest_path).read_bytes()
        try:
            doc = json.loads(raw)
        except json.JSONDecodeError as e:
            raise ManifestError(
                ShimResult(
                    verdict=Verdict.HALT_HARD,
                    reason=f"manifest_parse_error: {e}",
                    trigger_clause="G2-R2-#2",
                )
            ) from None

        if not isinstance(doc, dict):
            raise ManifestError(
                ShimResult(
                    verdict=Verdict.HALT_HARD,
                    reason="manifest_not_object",
                    trigger_clause="G2-R2-#2",
                )
            )

        sig_hex = doc.pop("signature", None)
        if not isinstance(sig_hex, str):
            raise ManifestError(
                ShimResult(
                    verdict=Verdict.HALT_HARD,
                    reason="signature_missing_or_malformed",
                    trigger_clause="G2-R2-#2",
                )
            )
        try:
            signature = bytes.fromhex(sig_hex)
        except ValueError:
            raise ManifestError(
                ShimResult(
                    verdict=Verdict.HALT_HARD,
                    reason="signature_not_hex",
                    trigger_clause="G2-R2-#2",
                )
            ) from None

        # Canonical payload: deterministic JSON encoding (sorted keys + compact)
        payload_bytes = json.dumps(doc, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )

        pubkey_bytes = Path(pubkey_path).read_bytes()
        try:
            pubkey = serialization.load_pem_public_key(pubkey_bytes)
        except Exception as e:  # noqa: BLE001  # fail-safe contract: any pubkey-load failure must become ManifestError -> HALT_HARD; narrowing risks an unlisted exception crashing the shim instead of halting it
            raise ManifestError(
                ShimResult(
                    verdict=Verdict.HALT_HARD,
                    reason=f"pubkey_load_error: {type(e).__name__}",
                    trigger_clause="G2-R2-#1",
                )
            ) from None
        if not isinstance(pubkey, Ed25519PublicKey):
            raise ManifestError(
                ShimResult(
                    verdict=Verdict.HALT_HARD,
                    reason="pubkey_not_ed25519",
                    trigger_clause="G2-R2-#1",
                )
            )

        try:
            pubkey.verify(signature, payload_bytes)
        except InvalidSignature:
            raise ManifestError(
                ShimResult(
                    verdict=Verdict.HALT_HARD,
                    reason="signature_invalid",
                    trigger_clause="G2-R2-#2",
                )
            ) from None

        try:
            actor = str(doc["actor"])
            issued_at = float(doc["issued_at"])
            expires_at = float(doc["expires_at"])
            nonce = str(doc["nonce"])
            capabilities = doc["capabilities"]
        except KeyError as e:
            raise ManifestError(
                ShimResult(
                    verdict=Verdict.HALT_HARD,
                    reason=f"manifest_missing_field: {e}",
                    trigger_clause="G2-R2-#2",
                )
            ) from None
        except (TypeError, ValueError) as e:
            raise ManifestError(
                ShimResult(
                    verdict=Verdict.HALT_HARD,
                    reason=f"manifest_field_type_error: {e}",
                    trigger_clause="G2-R2-#2",
                )
            ) from None

        if not isinstance(capabilities, dict):
            raise ManifestError(
                ShimResult(
                    verdict=Verdict.HALT_HARD,
                    reason="capabilities_not_dict",
                    trigger_clause="G2-R2-#2",
                )
            )
        # Each value must be a list of strings.
        for key, val in capabilities.items():
            if not isinstance(val, list) or not all(isinstance(t, str) for t in val):
                raise ManifestError(
                    ShimResult(
                        verdict=Verdict.HALT_HARD,
                        reason=f"capability_value_not_string_list: {key}",
                        trigger_clause="G2-R2-#2",
                    )
                )

        manifest_hash = hashlib.sha256(payload_bytes).hexdigest()
        pubkey_raw = pubkey.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        fingerprint = hashlib.sha256(pubkey_raw).hexdigest()[:16]

        return cls(
            actor=actor,
            issued_at=issued_at,
            expires_at=expires_at,
            nonce=nonce,
            capabilities=capabilities,
            manifest_hash=manifest_hash,
            pubkey_fingerprint=fingerprint,
        )


# --- Tool shim (chokepoint) ---


class ToolShim:
    """Single chokepoint for mutation tool-call authorization.

    Every tool call that would mutate shared state (filesystem writes outside
    the agent's scratch, git operations, gh API mutations, subprocess spawns)
    MUST pass through ``check_call`` before executing. The shim returns a
    verdict; the caller is responsible for refusing to execute on anything
    other than ``ALLOW``.

    Construction
    ------------

    For real use, build with ``ToolShim.from_env`` — it reads the manifest
    from ``BST_MANIFEST_PATH``, verifies the signature against
    ``BST_OPERATOR_PUBKEY_PATH``, and records a ``shim_startup`` event with
    manifest hash + pubkey fingerprint.

    For unit tests, the direct constructor accepts an already-loaded
    ``MissionManifest`` or ``None`` (in which case the first ``check_call``
    returns ``HALT_HARD`` with the supplied ``load_error_result``).
    """

    def __init__(
        self,
        *,
        manifest: MissionManifest | None = None,
        nonce_log: SpentNonceLog | None = None,
        sink: SinkClient | None = None,
        lease_tracker: LeaseTrackerProtocol | None = None,
        clock: Callable[[], float] = time.time,
        load_error_result: ShimResult | None = None,
        halt_controller: HaltControllerProtocol | None = None,
        drain_secs: float = DEFAULT_DRAIN_SECS,
        sink_wired: bool = False,
    ) -> None:
        self._manifest = manifest
        self._nonce_log = nonce_log if nonce_log is not None else SpentNonceLog()
        self._sink = sink if sink is not None else _NullSink()
        self._lease_tracker = (
            lease_tracker if lease_tracker is not None else _NullLeaseTracker()
        )
        self._clock = clock
        self._load_error_result = load_error_result
        self._startup_recorded = False
        # G3: halt controller + sticky-soft-halt state.
        # ``halt_controller`` is _NullHaltController() by default → preserves
        # the pre-G3 behaviour (verdicts returned, no process action).
        self._halt_controller = (
            halt_controller if halt_controller is not None else _NullHaltController()
        )
        self._drain_secs = drain_secs
        # ``_soft_halt_result`` is None until a HALT_SOFT verdict latches.
        # Once latched, every subsequent ``check_call`` returns it without
        # consulting the manifest — the only way out is a fresh manifest
        # refresh (which clears the flag) or process restart.
        self._soft_halt_result: ShimResult | None = None
        # G4: tracks whether ``from_env`` auto-wired a real HTTP sink (True)
        # or fell back to ``_NullSink`` (False). Surfaced in the
        # ``shim_startup`` event so operators can audit whether a session's
        # events are reaching the audit log or being dropped on the floor.
        self._sink_wired = sink_wired

    @classmethod
    def from_env(
        cls,
        *,
        env: dict[str, str] | None = None,
        sink: SinkClient | None = None,
        nonce_log: SpentNonceLog | None = None,
        lease_tracker: LeaseTrackerProtocol | None = None,
        clock: Callable[[], float] = time.time,
        halt_controller: HaltControllerProtocol | None = None,
        drain_secs: float = DEFAULT_DRAIN_SECS,
    ) -> ToolShim:
        """Build a shim by loading the manifest from environment variables.

        If manifest load fails, returns a shim with ``manifest=None`` and the
        ``ShimResult`` from the failure stored for the first ``check_call``.
        This keeps the fail-closed posture: the shim is always constructable,
        but any subsequent call will halt-hard.

        Always records a ``shim_startup`` event to the sink — with the
        manifest hash + pubkey fingerprint on success, or with an error tag
        on failure.
        """
        # Resolve nonce_log before manifest load so we can record the manifest
        # nonce at session init. The resolved instance is passed to the
        # constructor so it does not create a second log internally.
        _nonce_log: SpentNonceLog = (
            nonce_log if nonce_log is not None else SpentNonceLog()
        )

        load_error_result: ShimResult | None = None
        manifest: MissionManifest | None = None
        try:
            manifest = MissionManifest.load_from_env(env=env)
            if not _nonce_log.has_seen(manifest.nonce):
                _nonce_log.record(manifest.nonce)
        except ManifestError as exc:
            load_error_result = exc.result

        # G4: auto-wire the real HTTP sink when both BST_SINK_URL and
        # BST_SINK_HMAC_SECRET are set AND no caller-supplied ``sink``
        # already exists (caller-supplied always wins). When auto-wired,
        # ``sink_wired=True`` is recorded; otherwise the shim falls back
        # to ``_NullSink`` and ``sink_fallback=True`` is surfaced in the
        # startup event. Issue #50 spec text says ``BST_SINK_CERT_PATH``
        # for mTLS; Phase 1 of the sink (PR #47) uses an HMAC bearer, so
        # we read ``BST_SINK_HMAC_SECRET`` instead. The mTLS rename is a
        # follow-up when Root C is provisioned (M0).
        _env = env if env is not None else dict(os.environ)
        _sink_url = _env.get("BST_SINK_URL")
        _sink_secret = _env.get("BST_SINK_HMAC_SECRET")
        sink_wired = False
        if _sink_url and _sink_secret and sink is None:
            from bst_coffee.l0.sink_client import SinkClient as _HttpSinkClient

            sink = _HttpSinkClient(
                base_url=_sink_url,
                hmac_secret=_sink_secret,
            )
            sink_wired = True

        shim = cls(
            manifest=manifest,
            nonce_log=_nonce_log,
            sink=sink,
            lease_tracker=lease_tracker,
            clock=clock,
            load_error_result=load_error_result,
            halt_controller=halt_controller,
            drain_secs=drain_secs,
            sink_wired=sink_wired,
        )
        shim._record_startup()
        return shim

    @property
    def manifest(self) -> MissionManifest | None:
        return self._manifest

    def _record_startup(self) -> None:
        if self._startup_recorded:
            return
        event: dict[str, Any] = {
            "event_type": "shim_startup",
            "ts": self._clock(),
            # G4: surface sink-wiring status so operators can tell whether
            # this session's events are landing in the audit log or being
            # silently dropped by _NullSink.
            "sink_wired": self._sink_wired,
            "sink_fallback": not self._sink_wired,
        }
        if self._manifest is not None:
            event["manifest_hash"] = self._manifest.manifest_hash
            event["pubkey_fingerprint"] = self._manifest.pubkey_fingerprint
            event["actor"] = self._manifest.actor
        else:
            event["manifest_hash"] = None
            event["pubkey_fingerprint"] = None
            event["error"] = (
                self._load_error_result.reason
                if self._load_error_result is not None
                else "manifest_load_failed"
            )
            event["trigger_clause"] = (
                self._load_error_result.trigger_clause
                if self._load_error_result is not None
                else None
            )
        self._sink.record_event(event)
        self._startup_recorded = True

    def check_call(self, *, tool: str, target: str) -> ShimResult:
        """Decide ALLOW / DENY / HALT_* for one mutation tool call.

        Logs the corresponding sink event before returning. The sink event
        type maps from verdict:

        - ALLOW     → ``tool_call_authorized``
        - DENY      → ``capability_denied``
        - HALT_SOFT → ``halt_soft``
        - HALT_HARD → ``halt_hard``

        G3 process-level enforcement: HALT_* verdicts invoke the configured
        halt controller before returning. Once a HALT_SOFT verdict latches,
        every subsequent call returns the same sticky result without
        re-consulting the manifest — escape hatch is a fresh manifest +
        explicit caller logic (no public API yet) or process restart.
        """
        # Sticky soft-halt (G3): once latched, every call returns it. Checked
        # BEFORE any manifest-state check so even a fresh manifest cannot
        # un-stick a soft halt within the same shim instance. Also takes
        # precedence over states that would otherwise be HALT_HARD — once
        # you're in soft-halt, the right read is "read-only operating
        # mode", not "escalate to hard halt."
        if self._soft_halt_result is not None:
            self._halt_controller.halt_soft()
            self._log_call(tool=tool, target=target, result=self._soft_halt_result)
            return self._soft_halt_result

        # Manifest load failure stays sticky: keep returning the load error.
        if self._manifest is None:
            result = self._load_error_result or ShimResult(
                verdict=Verdict.HALT_HARD,
                reason="manifest_missing",
                trigger_clause="G2-R2-#1",
            )
            self._log_call(tool=tool, target=target, result=result)
            self._halt_controller.halt_hard(self._drain_secs)
            return result

        m = self._manifest
        now = self._clock()

        # Clock integrity (G3-N1): future-dated manifest → HALT_HARD.
        # Checked before expiry so a clock-skew clamp can't be exploited.
        if m.is_future_dated(now):
            result = ShimResult(
                verdict=Verdict.HALT_HARD,
                reason="manifest_future_dated",
                trigger_clause="G3-N1",
            )
            self._log_call(tool=tool, target=target, result=result)
            self._halt_controller.halt_hard(self._drain_secs)
            return result

        # Expiry → HALT_SOFT (caller drops to read-only).
        if m.is_expired(now):
            result = ShimResult(
                verdict=Verdict.HALT_SOFT,
                reason="manifest_expired",
                trigger_clause="G2-R2-#4",
            )
            self._soft_halt_result = result
            self._log_call(tool=tool, target=target, result=result)
            self._halt_controller.halt_soft()
            return result

        # Ambiguous target → HALT_SOFT (G2-R2-#10).
        # Detected before the capability lookup so a malformed target can't
        # accidentally match a permissive pattern.
        if _is_ambiguous_target(target):
            result = ShimResult(
                verdict=Verdict.HALT_SOFT,
                reason="ambiguous_target",
                trigger_clause="G2-R2-#10",
            )
            self._soft_halt_result = result
            self._log_call(tool=tool, target=target, result=result)
            self._halt_controller.halt_soft()
            return result

        # Shell-escape hazards (#426) — checked BEFORE the capability lookup so
        # that no grant, however broad, can authorize them. A manifest saying
        # "git *" must not be able to buy `git -c alias.x='!sh' x`, and since
        # keys/ is gitignored, no CI job can verify that a manifest is narrow.
        # DENY rather than HALT_*: a refused command is a refused command; a
        # latching halt would take the seat down for a typo.
        if tool == "bash_exec":
            hazard = _bash_exec_hazard(target, _write_roots_of(m.capabilities))
            if hazard is not None:
                result = ShimResult(
                    verdict=Verdict.DENY,
                    reason=f"bash_exec_hazard:{hazard}",
                )
                self._log_call(tool=tool, target=target, result=result)
                return result

        # Deny-by-default invariant (§15 #1):
        # - Capability key absent → DENY with reason "capability_absent"
        # - Capability key present but list empty → DENY with reason
        #   "capability_denied" (and that's how PR #27 simulation reads).
        granted_targets = m.capabilities.get(tool)
        if granted_targets is None:
            result = ShimResult(
                verdict=Verdict.DENY,
                reason="capability_absent",
            )
            self._log_call(tool=tool, target=target, result=result)
            return result

        normalized = _normalize_target(target)
        for pattern in granted_targets:
            if fnmatch.fnmatch(normalized, _normalize_target(pattern)):
                # G2-R2-#13: check for an overrun lease before issuing a new one.
                # An active lease past 2× its window means the prior wrapper
                # crashed — the agent is in an unsafe state.
                overrun = self._lease_tracker.get_overrun(tool, normalized, now)
                if overrun is not None:
                    result = ShimResult(
                        verdict=Verdict.HALT_HARD,
                        reason="lease_overrun",
                        trigger_clause="G2-R2-#13",
                    )
                    self._log_call(tool=tool, target=target, result=result)
                    self._halt_controller.halt_hard(self._drain_secs)
                    return result

                # G6.A: issue a per-call lease (crash boundary 1↔2).
                lease_id: str | None = None
                try:
                    lease = self._lease_tracker.issue(
                        capability=tool,
                        target=normalized,
                        manifest_hash=m.manifest_hash,
                        nonce=m.nonce,
                    )
                    if lease is not None:
                        lease_id = lease.lease_id
                except LeaseIssuanceError:
                    result = ShimResult(
                        verdict=Verdict.HALT_SOFT,
                        reason="lease_issuance_failed",
                        trigger_clause="G6-N1",
                    )
                    self._soft_halt_result = result
                    self._log_call(tool=tool, target=target, result=result)
                    self._halt_controller.halt_soft()
                    return result

                result = ShimResult(
                    verdict=Verdict.ALLOW,
                    reason="capability_match",
                    lease_id=lease_id,
                )
                self._log_call(
                    tool=tool,
                    target=target,
                    result=result,
                    event_type="tool_call_authorized",
                )
                return result

        # Capability granted but target didn't match any pattern (or list empty).
        result = ShimResult(
            verdict=Verdict.DENY,
            reason="capability_denied",
        )
        self._log_call(tool=tool, target=target, result=result)
        return result

    def force_halt_hard(self, reason: str) -> None:
        """Force a hard halt from outside a check_call context (used by RuntimeMonitor).

        Safe to call from a background thread. Logs a ``halt_hard`` sink event
        and delegates to the configured halt controller.
        """
        self._sink.record_event(
            {
                "event_type": "halt_hard",
                "reason": reason,
                "trigger_clause": "G6.B",
                "ts": self._clock(),
            }
        )
        self._halt_controller.halt_hard(self._drain_secs)

    def force_halt_soft(self, reason: str) -> None:
        """Force a soft halt from outside a check_call context (used by RuntimeMonitor).

        Sets the sticky soft-halt flag so subsequent check_call calls return
        HALT_SOFT. The attribute assignment is atomic in CPython (GIL-safe).
        Logs a ``halt_soft`` sink event and calls halt_soft on the controller.
        """
        result = ShimResult(
            verdict=Verdict.HALT_SOFT,
            reason=reason,
            trigger_clause="G6.B",
        )
        self._soft_halt_result = result
        self._sink.record_event(
            {
                "event_type": "halt_soft",
                "reason": reason,
                "trigger_clause": "G6.B",
                "ts": self._clock(),
            }
        )
        self._halt_controller.halt_soft()

    def _log_call(
        self,
        *,
        tool: str,
        target: str,
        result: ShimResult,
        event_type: str | None = None,
    ) -> None:
        if event_type is None:
            event_type = {
                Verdict.ALLOW: "tool_call_authorized",
                Verdict.DENY: "capability_denied",
                Verdict.HALT_SOFT: "halt_soft",
                Verdict.HALT_HARD: "halt_hard",
            }[result.verdict]
        self._sink.record_event(
            {
                "event_type": event_type,
                "tool": tool,
                "target": target,
                "verdict": result.verdict.value,
                "reason": result.reason,
                "trigger_clause": result.trigger_clause,
                "ts": self._clock(),
            }
        )


# --- Internal helpers ---


def _is_ambiguous_target(target: str) -> bool:
    """G2-R2-#10: targets with structurally ambiguous form → HALT_SOFT.

    Current scope: double-slash forms (``//``) that could be parsed as either
    a path separator or an empty path segment, leading to disagreement
    between the call site and the capability matcher about what the target
    means. A conservative match here is safer than letting the call through.
    """
    return "//" in target


def _normalize_target(target: str) -> str:
    """Canonical form of a target string for ``==`` comparison.

    Whitespace stripped + case-folded. Intentionally simple: more complex
    normalization (e.g. URL canonicalization, owner/repo case rules) belongs
    to capability-specific matchers, not the general shim.
    """
    return target.strip().casefold()


# --- bash_exec hazards (#426) ---
#
# `bash_exec` targets are raw shell command strings (hook_gate maps Bash →
# ("bash_exec", tool_input["command"])), and the matcher is fnmatch. A manifest
# granting "git *" therefore admits ANY string beginning with "git " — including
# `git -c alias.x='!sh -c ...' x`, which is arbitrary shell. Verified: every
# other bash_exec entry, and the file_write fence, sit downstream of a shell that
# grant already permits.
#
# The obvious repair is to narrow the manifests. That is necessary and NOT
# sufficient: `keys/` is gitignored, so the live grants are operator-local and CI
# can never see them. Anything that depends on a manifest being narrow is a claim
# nobody checks — the defect class this repo has spent the week clearing. So the
# hazard check runs BEFORE the capability lookup and **no grant can override it**.
#
# The module docstring's "Mapping gap" note predicted this and asked operators to
# grant exact commands. They did not, and could not be made to.

#: Shell operators that make a target more than one command. Detected as TOKENS,
#: never as substrings: `gh pr view --jq '.[] | .name'` carries a pipe inside a
#: quoted argument and is perfectly ordinary. A substring check would deny it and
#: brick routine review work — the #68-B3 shape, where a fix passes unit tests
#: and takes the seats down in deployment.
_SHELL_OPERATORS = frozenset(
    {"|", "||", "&", "&&", ";", ";;", "(", ")", "<", ">", ">>"}
)

#: git GLOBAL options — those BEFORE the subcommand — that execute code or move
#: the operation off the fenced worktree. Position is the whole point:
#: `git -c alias.x='!sh' x` is arbitrary execution, while `git commit -c HEAD`
#: is an ordinary request to reuse a commit message. Matching `-c` as a
#: substring, or anywhere in the token stream, would conflate them.
_GIT_GLOBAL_HAZARDS = frozenset(
    {
        "-c",  # arbitrary config → alias.*, core.hooksPath, core.pager, …
        "--config-env",  # same, sourced from the environment
        "--exec-path",  # relocates the git binary directory
        "-C",  # run as if started elsewhere — leaves the worktree
        "--git-dir",  # retarget the repository
        "--work-tree",  # retarget the working tree
        "--namespace",
        "--super-prefix",
    }
)

#: git global options that consume a separate following token, so the walk does
#: not mistake their VALUE for the subcommand (`git -c k=v commit` → `commit`,
#: not `k=v`).
#:
#: `--shallow-file` was missing here, and that was a universal bypass (#483):
#: because its value was not skipped, the walk read the VALUE as the subcommand
#: and stopped — before every later global hazard, before the exec-flag table,
#: before the config table and before the worktree fence. `git --shallow-file s
#: -c alias.x='!id' x` executed arbitrary shell under the `git *` grant every
#: manifest holds, and survived `uv run` / `env` / `timeout` too.
#:
#: `--exec-path` is retained deliberately though it never consumes a separate
#: token (bare `git --exec-path` prints and exits; the value form is
#: `--exec-path=<p>`). It is also in `_GIT_GLOBAL_HAZARDS`, which fires first,
#: so the membership is unreachable residue rather than a live rule — recorded
#: rather than removed so the next audit does not read it as a measurement.
_GIT_GLOBAL_VALUED = frozenset(
    {
        "-c",
        "-C",
        "--git-dir",
        "--work-tree",
        "--namespace",
        "--super-prefix",
        "--config-env",
        "--exec-path",
        "--shallow-file",
    }
)

#: git global options that take NO value. Together with `_GIT_GLOBAL_VALUED`,
#: `_GIT_GLOBAL_QUERY` and `_GIT_GLOBAL_HAZARDS` this closes the top-level
#: option region: a token in none of the four is refused rather than allowed to
#: end the walk. That inversion is the actual fix for #483 — adding the missing
#: row alone would leave the CLASS open, and `git --attr-source HEAD -c
#: alias.x='!id' x` (an option a later git adds) is the shape that proves it.
#:
#: Derived from git 2.34.1 by harvesting `/usr/bin/git`'s string table and
#: probing each candidate behaviourally with `git <opt> zzz-not-a-git-command`,
#: NOT from `git --help`: git 2.34.1's own usage string omits `--shallow-file`
#: entirely, so a help-derived table could never have caught the bypass. The
#: region is exact-match and does NOT cluster (`-Pp`, `-pP`, `-ccore.x=y`, `-Cx`
#: are all `unknown option`), which is why an exact-match classification is safe
#: here and would not be inside a subcommand's `parse-options` region.
#:
#: CI pins no git version. A newer git's new global is therefore refused LOUDLY,
#: by name, fixable in one tracked line — rather than silently re-opening every
#: rule below it.
_GIT_GLOBAL_BOOLEAN = frozenset(
    {
        "--bare",
        "--glob-pathspecs",
        "--icase-pathspecs",
        "--literal-pathspecs",
        "--no-literal-pathspecs",
        "--no-optional-locks",
        "--no-pager",
        "--no-replace-objects",
        "--noglob-pathspecs",
        "-P",
        "-p",
        "--paginate",
    }
)

#: git global options that answer and exit; they never reach a subcommand.
_GIT_GLOBAL_QUERY = frozenset(
    {
        "--exec-path",
        "--html-path",
        "--info-path",
        "--man-path",
        "--version",
        "--help",
        "--list-cmds",
    }
)

#: Subcommand flags that hand a string to a shell or to a remote's exec path
#: NO MATTER WHICH SUBCOMMAND CARRIES THEM. `git rebase --exec` survives any
#: amount of manifest narrowing, because the command genuinely does begin with
#: `git rebase `. These three spell "run this" everywhere in git, so they need
#: no subcommand key — unlike everything in the table below.
_GIT_SUBCOMMAND_HAZARDS = frozenset({"--exec", "--upload-pack", "--receive-pack"})

# --- the git exec surface, keyed by subcommand (#466) ---
#
# WHY THE TABLE ABOVE COULD NOT JUST GROW. #466 was `git difftool --extcmd=<cmd>`
# — the same capability as `--exec`, one spelling over, reachable with no
# wrapper under the `git *` every live manifest grants. The one-line patch is
# `_GIT_SUBCOMMAND_HAZARDS |= {"--extcmd", "-x"}`, and it is wrong in BOTH
# directions at once, which was measured before this table was written:
#
#   git difftool -x id HEAD        would be closed      ✓
#   git clean -x -d -f             would be FALSE-DENIED — `-x` means "also
#                                  ignored files" to `clean`, and refusing it
#                                  is the #68-B3 shape: green unit tests, a
#                                  seat that cannot clean its worktree
#   git clean -xdf                 escapes the same rule anyway (clustered)
#   git bisect run id              still open — the command is POSITIONAL
#   git filter-branch --tree-filter still open — seven more spellings
#   git clone -c core.hooksPath=…  still open — `-c` AFTER the subcommand is
#                                  `clone`'s own `--config`; the global walk
#                                  has already stopped by then
#
# A flag has no fixed meaning in git; a (subcommand, flag) pair does. So the
# table is keyed by subcommand, and two rule SHAPES that a flat flag list
# cannot express are added beside it: a command passed as a POSITIONAL verb
# (`bisect run`, `submodule foreach`), and CONFIG INJECTION after the
# subcommand (`-c key=value`).
#
# ALL THREE RULES ARE KEYED BY SUBCOMMAND. The first revision of this change
# left rule 3 subcommand-agnostic — any `-c` whose value carried an `=` — and
# review measured what that costs: `git grep -c 'BST_L0_ENFORCE=1'` was
# refused as `git_config_injection:-c`, because `-c` is `--count` to `grep`
# and the PATTERN contains an `=`. That is a read-only grep, allowed on `main`,
# refused here, with a reason naming a rule the seat is not breaking — the
# denied-but-legitimate direction, which is the one that gets fences turned
# off. `git switch -c feat/a=b` broke the same way. The `key=value` shape test
# was doing the work a subcommand key should have been doing, and it could not
# tell a config assignment from a grep pattern because at that point in the
# token stream nothing can.
#
# The derivation says the same thing. `git <sub> -h` was run across all 262
# subcommands this image ships (see the PR body): **exactly one** documents a
# config-setting option after the subcommand — `git clone -c, --config
# <key=value>`. So rule 3 is keyed to `clone`, the false-denies disappear by
# construction rather than by a cleverer predicate, and no rule in this change
# fires on a subcommand it was not derived for.
#
# The same sweep is why `--template` is here and why it is keyed rather than
# flat: `git clone/init --template <dir>` copies that directory's `hooks/` into
# the new repository and fires them, while `git commit --template <file>` is a
# commit-message stub that executes nothing. `--template` means two different
# things to two subcommands, exactly like `-x`.
#
# A FOURTH RULE, AND THE ONLY ONE THAT IS NOT A TABLE: `git bisect--helper
# --bisect-run <cmd>` runs the command in one step, before the bisect-state
# check fails — no session, no setup. `_GIT_EXEC_SUBCOMMAND_VERBS` catches
# `git bisect run`; the plumbing twin is one hyphen pair away and was in no
# table. `git submodule--helper <command>` is the same shape. Both surfaced in
# the wider derivation sweep — every option on every shipped subcommand whose
# help text names a `<command>`, `<cmd>`, `<exec>` or a "path to".
#
# THE PREDICATE IS THE `--` CONVENTION, NOT A LIST OF THE TEN HELPERS, and the
# reason is measured rather than stylistic: **the source every other table here
# was derived from is wrong in BOTH directions for this set.**
#
#   git --exec-path            → 10 names: MISSES `upload-archive--writer`,
#                                which dispatches; INCLUDES `mergetool--lib`,
#                                which does not — it is mode-0644, its first
#                                line reads "a shell library for common merge
#                                tool functions", and `git mergetool--lib`
#                                answers "is not a git command". A phantom.
#   git help -a --no-verbose   → 10 names, and these ARE the dispatchable ten.
#   git help -a                → ZERO dashed names. The default renders
#                                categorised prose, so a reader reproducing
#                                this without `--no-verbose` gets nothing and
#                                concludes the comment is wrong. It is not.
#   git --list-cmds=builtins   → 6 dashed names.
#
# So the set IS enumerable today — from exactly one of four plausible sources,
# and the one this file used everywhere else is defective twice over. Getting
# it right would have meant a maintainer noticing that `--exec-path` lists a
# non-executable shell library and omits a dispatchable builtin. That is not a
# floor anyone should be asked to stand on, and it is before considering the
# eleventh helper a later git adds.
#
# The convention has no such dependency: it is git's own naming rule, so it
# holds for helpers nobody has written yet.
#
# The convention fails CLOSED instead. `git-<a>--<b>` is git's own marker for
# "internal plumbing, not for direct use"; a seat has no business invoking one,
# and none does — `git grep -InE 'git [a-z][a-z0-9-]*--[a-z0-9-]+'` over the
# whole tree, INCLUDING the L0 tests, returns nothing. Measured cost: zero. A
# helper nobody anticipated is refused as `git_internal_helper:<name>`, which
# is a denial the seat can read and unblock with one line in a tracked PR —
# not a hole nobody sees. Matched on the SUBCOMMAND, so `git log --oneline`
# and `git diff --name-only` are untouched: a `--` in an option is not a `--`
# in a command name.
#
# WHAT WAS DELIBERATELY NOT BUILT: a git option grammar. No per-subcommand
# valued-option table, no `git help -a` parsing at runtime. `shim.py`'s
# delegate note already refused that shape for `uv` ("a fourth floor, failing
# open on the next release, to avoid a denial the seat can read"), and it is
# refused here for the same reason.
#
# HOW IT AGES — the same sentence appears in README.md § Status and in
# CHANGELOG.md, so no surface implies more than was measured:
#
#   The git exec table is a floor: it was derived from the documented option
#   surface of git 2.34.1 and does not know about a subcommand, flag or
#   spelling that a later git adds.
#
# Every entry below was read off `git <subcommand> -h` on git 2.34.1
# (Ubuntu 22.04 / WSL2). CI runs `ubuntu-latest` and `windows-latest` — the
# `CI_RUNNER` repository variable is unset, checked 2026-08-08. Neither image
# pins a git version and neither was read from here, so the table SHIPS
# AGAINST A GIT IT WAS NOT DERIVED FROM. That is the unknown edge, named
# rather than papered over: it is not a claim that the CI git is the same, and
# not a claim that it is different.
#
# MEASURED AND EXCLUDED, so nobody re-adds them on plausibility:
#   - `git mergetool --extcmd=…` — `--extcmd` is NOT a `mergetool` option in
#     2.34.1 (`git mergetool -h` lists `--tool`, `--tool-help`, `-y`, `-g`,
#     `-O` and nothing else).
#   - `git for-each-ref --format='%(if)…%(then)…%(end)'` — `%(if)` is a
#     formatting conditional. It prints; it does not execute.
#   - `git commit -t/--template <file>` — a commit-message stub. Not a hook
#     directory, executes nothing, and `commit` is therefore absent from the
#     `--template` rows below.
#   - `git difftool -t <tool>` / `--tool=<tool>` — executes only a tool the
#     CONFIG defines, so it is not a hazard by itself: denying it would refuse
#     `git difftool --tool=vimdiff`, which executes nothing a seat did not
#     already have. **But the two-step route is OPEN and was measured open
#     today**: `git config difftool.x.cmd 'id -un'` returns no hazard —
#     `difftool` and `mergetool` are not in `_GIT_CONFIG_HAZARD_KEYS` — and
#     `git difftool -t x HEAD` then executes it. Only the one-step
#     `git -c difftool.x.cmd=… difftool -t x` form is refused, as
#     `git_global_option:-c` since #430. Closing it means adding keys to
#     `_GIT_CONFIG_HAZARD_KEYS`, a different table from the ones this issue
#     enumerated, so it is deferred to its own issue rather than fixed in
#     passing — stated here so this comment does not imply coverage that was
#     not measured.
#   - `git shell -c` — git-shell answers `fatal: unrecognized command`.
#   - `git send-email`, `git p4`, `git svn`, `git hook` — absent from this
#     image's `git --exec-path`. Absence is not a guarantee on another image;
#     they are recorded as absent-here rather than as covered.
#
# A DEMONSTRATED FLOOR ON THE DERIVATION METHOD ITSELF — not the generic "this
# table is a floor", but a measured failure of the way every row here was
# found. `git remote-ext <remote> <url>` executes its second positional, and
# BOTH independent wider sweeps missed it, for the same reason: they keyed on
# help text naming a `<command>`, `<cmd>`, `<exec>` or "path to", and
# `git remote-ext -h` says `<url>`. The row is in `_GIT_EXEC_SUBCOMMANDS`
# below now, found by review rather than by the method. Re-keying the sweep on
# `<url>`/`<remote>`/`<address>` afterwards returned ten subcommands, of which
# only `remote-ext` executes and `remote-fd` was measured not to — so that
# dimension is closed, and the general lesson stands: an `-h`-derived table is
# bounded by the vocabulary of the help text, and git's help text is not
# written to a schema.
#
# THE `ext::` TRANSPORT IS ALLOWED AT THIS GATE, DELIBERATELY. `git clone
# "ext::/tmp/w.sh" d` gets no hazard here, and git refuses it on its own
# (`transport 'ext' not allowed`, from `protocol.ext.allow`). Modelling that
# would mean tracking `protocol.*.allow` config this stage cannot read, and a
# rule whose correctness depends on state it cannot see is worse than no rule —
# so the gate does not model git's transport policy and should not start.
# What IS worth recording: the control is git's, not ours, and step one of
# removing it is allowed here — `git config protocol.ext.allow always` returns
# no hazard, because `protocol` is not in `_GIT_CONFIG_HAZARD_KEYS`. Same
# two-step shape as `git config difftool.x.cmd`, same table, same issue.
#
# A KNOWN OVER-MATCH, named rather than left to be discovered. The clustered
# short-option scan below cannot know which letters take a value — that is the
# option grammar this change refuses to build — so it reads a token's leading
# ALPHANUMERIC run as option letters and denies if a hazard letter is among
# them. It stops at the first non-alphanumeric character, because once a value
# begins the rest of the token is value (`-u/tmp/p`, `-ccore.x=y`). What
# survives is an attached value whose head is alphanumeric and contains a
# hazard letter:
#
#   git rebase -Sabcxdef HEAD~1     -S<keyid>       → git_exec_flag:-x
#   git difftool -Sextcmd HEAD      -S<pickaxe>     → git_exec_flag:-x
#   git difftool -Ofix HEAD         -O<orderfile>   → git_exec_flag:-x
#
# `clone: {-u}` extends it by the same mechanism, and this is the honest place
# to say so: `git clone -oupstream <url> <dir>` (`-o<name>`, the remote name)
# and `git clone -bunstable <url> <dir>` (`-b<branch>`) carry a `u` in their
# attached value and are refused as `git_exec_flag:-u`. Same shape, same
# fail-closed direction, same one-space workaround (`git clone -o upstream`),
# and the same reason for accepting it: the alternative is knowing that `-o`
# and `-b` take values, which is the grammar.
#
# RULING: reachable, accepted, and not "impossible". Review suggested a GPG
# key ID is hex so `x` cannot occur; that holds for the hex spelling only —
# `-S` also takes a user ID or e-mail (`-Salex@example.com`), `-S<string>` on
# the diff side is arbitrary text, and `-O` takes a path. The cost is a DENIAL
# the seat can read, naming `-x`, with a working spelling one space away
# (`git rebase -S abcxdef`, `git difftool -O fix`) — the fail-closed direction.
# The alternative is a per-subcommand valued-option table: a fourth floor that
# fails open on the next git release, bought to avoid a denial the seat can
# already read. Not worth it. Filed as a note rather than fixed.
#
# OPEN AND MEASURED OPEN — not "unverified". `git for-each-repo
# --config=<key> <args>` runs `git <args>` in every repository that config key
# lists, and review WATCHED it execute:
#
#   git config --add maintenance.repo <path>              → allowed (step 1)
#   git for-each-repo --config=maintenance.repo rebase -x id  → ran `id`
#
# The second line is the important one and it is worse than a missing table
# row: it RE-ENTERS THE WHOLE RULE SET FROM OUTSIDE. `rebase -x` is refused by
# the table above when a seat types it, and is executed anyway when
# `for-each-repo` types it, because nothing here follows a nested `git`. That
# is a different mechanism from every rule in this file — the fix is to
# recurse, not to add a row — so it is deferred to its own issue and recorded
# here in the words the measurement supports. This entry was on the
# "unverified" list one revision ago; that was the same mistake as `clone -u`,
# and it is corrected rather than quietly reworded.
#
# OPEN, AND UNVERIFIED RATHER THAN SAFE — these were NOT confirmed executing
# on this image and are NOT in the tables below: `git daemon --access-hook`,
# `git instaweb --httpd`, `git maintenance run`, and `git help --web`. They are
# deferred rather than closed here, per AGENTS.md § "Review notes become
# issues, not fixes"; a rule with no test is worse than a hole with a name.
# `git submodule foreach` IS in the verb table below on the strength of its
# documented shape, but this repository has no submodule, so it was never
# watched executing here.
#
# `git clone -u <path>` WAS on this list, on the stated ground that it was not
# measured. Review measured it: it executes on a plain local path, with no
# `--no-local`. The claim was false and is retracted — `-u` is in the table
# below. Recorded because the failure was mine and the surfaces shipped it.

#: (subcommand → flags whose VALUE git runs). Read off `git <sub> -h`, 2.34.1.
_GIT_EXEC_FLAGS_BY_SUBCOMMAND: dict[str, frozenset[str]] = {
    # `-x, --extcmd <command>  specify a custom command for viewing diffs` —
    # run once per differing file. This is #466.
    "difftool": frozenset({"--extcmd", "-x"}),
    # `-x, --exec <exec>  add exec lines after each commit`. `--exec` is
    # already subcommand-independent above; `-x` is the spelling that escaped.
    "rebase": frozenset({"-x"}),
    # `-u, --upload-pack <path>` runs that path — measured executing for a
    # plain LOCAL clone, no `--no-local` needed. `-u` is `--set-upstream` to
    # `push` and `--update-head-ok` to `fetch`, both live seat commands, so
    # this row is the clearest case for keying the table by subcommand rather
    # than the argument against including it. `--template <dir>` copies that
    # directory's `hooks/` into the new repo and fires them at clone time.
    "clone": frozenset({"-u", "--template"}),
    # Same `--template`, same hooks, no working tree required.
    "init": frozenset({"--template"}),
    "init-db": frozenset({"--template"}),  # the alias `git --exec-path` ships
    # `git filter-branch -h`: every `--*-filter` that takes a <command>, plus
    # `--setup <command>`. `--subdirectory-filter <directory>` is deliberately
    # ABSENT — it takes a directory and executes nothing.
    "filter-branch": frozenset(
        {
            "--setup",
            "--env-filter",
            "--tree-filter",
            "--index-filter",
            "--parent-filter",
            "--msg-filter",
            "--commit-filter",
            "--tag-name-filter",
        }
    ),
}

#: Short-option LETTERS derived from the table above, so `git difftool -yx id`
#: and `git rebase -ix id` — git's parse-options accepts clustered shorts — do
#: not walk past a rule that catches the unclustered spelling. Derived, never
#: hand-maintained: a new short flag above appears here for free. Case matters:
#: `-X` is `--strategy-option` to `rebase` and is not this.
_GIT_EXEC_SHORT_LETTERS: dict[str, frozenset[str]] = {
    subcommand: frozenset(
        flag[1] for flag in flags if len(flag) == 2 and not flag.startswith("--")
    )
    for subcommand, flags in _GIT_EXEC_FLAGS_BY_SUBCOMMAND.items()
}

#: Subcommands that take the command to run as a POSITIONAL verb. No flag list
#: can express this shape, which is why `bisect run` and `submodule foreach`
#: survived every round of adding flags. Only the FIRST bare token after the
#: subcommand is the verb, so `git bisect start`, `git bisect reset` and
#: `git submodule status|update|init` are untouched.
_GIT_EXEC_SUBCOMMAND_VERBS: dict[str, frozenset[str]] = {
    "bisect": frozenset({"run"}),  # `git bisect run <cmd>…`
    "submodule": frozenset({"foreach"}),  # `git submodule foreach [--recursive] <cmd>`
}

#: Subcommands that ARE the executor — no verb, no flag, the argument is run.
#: `git remote-ext <remote> <url>` executes its second positional. Two things
#: make it a row rather than floor residue: it is the same shape as the verb
#: table above, and it defeats a control git itself enforces. `git clone
#: "ext::<cmd>"` is refused by git (`transport 'ext' not allowed`) because
#: `protocol.ext.allow` is consulted in the transport dispatch; invoking
#: `remote-ext` directly skips that check entirely.
#:
#: `git remote-fd <remote> <url>` is the sibling and was measured NOT to
#: execute, so it is deliberately absent — this table holds what was watched
#: running, not what looks similar.
_GIT_EXEC_SUBCOMMANDS = frozenset({"remote-ext"})

#: Subcommands that document a config-setting option of their own, AFTER the
#: point where the global-option walk stops. `git <sub> -h` across all 262
#: subcommands this image ships returns exactly one: `clone`. Keeping this
#: keyed — rather than firing on any `-c` with a `key=value`-shaped value — is
#: what keeps `git grep -c 'A=B'` and `git switch -c feat/a=b` working.
_GIT_CONFIG_INJECTION_SUBCOMMANDS = frozenset({"clone"})

#: The spellings of that option. `--config-env` is NOT a `clone` option in
#: 2.34.1 — it is global-only, and `_GIT_GLOBAL_HAZARDS` already refuses it
#: there. It is carried anyway: it is git's other config-setting spelling, the
#: cost is refusing a command git itself rejects, and it means the rule does
#: not have to be revisited if `clone` ever gains it.
_GIT_CONFIG_INJECTION_FLAGS = frozenset({"-c", "--config", "--config-env"})

# --- non-`git` first tokens: wrappers and interpreters (#452) ---
#
# THE DESIGN PROBLEM, and how it is resolved.
#
# Until #452 this stage returned None for any first token other than `git`, so
# the whole instrument was `git`-shaped. Every manifest grants `uv run *`, and
# `uv run bash -c '<anything>'` is arbitrary shell — the exact shape #426/#430
# was written to stop, one binary to the left.
#
# The `git` case had a clean answer because its hazardous forms (`-c`, `-C`,
# `--exec-path`, alias invocation) are NEVER legitimate: the hazard is visible
# in the command's SHAPE. `uv run` has no such line. `uv run pytest` and
# `uv run bash -c x` differ by their ARGUMENT, not their shape, so no predicate
# over `uv run`'s arguments can be written without deciding what `uv` is being
# asked to launch. That asymmetry is why #430's instrument did not already
# cover this, and it is what had to be resolved rather than papered over.
#
# The resolution: **`uv run` is not a hazard, it is a wrapper.** Its entire job
# is to delegate to another command. So the stage does not learn anything about
# `uv` at all — it learns that a wrapper is TRANSPARENT, strips it, and
# re-evaluates the delegate as a command in its own right. The question
# "which arguments to `uv run` are dangerous?" (unanswerable) becomes
# "is the delegated command dangerous?" — the question this stage already
# answers. Consequences:
#
#   uv run bash -c x                 → evaluate `bash -c x`      → refused
#   uv run pytest -k foo             → evaluate `pytest -k foo`  → allowed
#   uv run git -c alias.x='!sh' x    → evaluate `git -c …`       → refused
#
# The third line is the load-bearing one. Before #452 that command escaped the
# `git` walk **entirely** (verified: `_bash_exec_hazard` returned None for it),
# so ~30 structural git rules built over #426/#430 were bypassable by typing
# four characters. The recursion inherits all of them for free, and every
# future rule added here is inherited too. That is the majority of the value
# and it required no list of dangerous names.
#
# WHAT MAKES A LEAF HAZARDOUS — and why a name list is unavoidable but is not
# the mechanism. "This binary is dangerous" is the wrong predicate: `python3`
# is how the seats run `scripts/*.py`. The predicate is narrower — **the
# command takes its program as inline TEXT rather than as a path or a module**.
# So the check keys on the FLAG (`-c`, `-e`, `--eval`), and the names below only
# say which flag spelling means "inline text" for which binary. It must be a
# (binary, flag) pair and not a bare flag: `pytest -c pytest.ini` names a config
# file, and denying every `-c` would brick the seats — the #68-B3 shape, where a
# fix passes its unit tests and takes the team down in deployment.
#
# HOW IT AGES. The name list is a FLOOR, not a ceiling: an interpreter nobody
# listed is not caught, and it fails OPEN there. That is stated rather than
# hidden, because the alternative — claiming completeness — is the unfalsifiable
# kind of claim this repo has spent the month deleting. What bounds the residue
# is the manifest (operator-side, gitignored, unverifiable — see #452's ARCHI
# note) and per-work-package authority (ADR-0009). This stage's durable
# contribution is the *shape* — recursing into the delegate rather than pattern-
# matching the wrapper. Both lists are floors and both need review when a new
# wrapper or interpreter enters the image; neither is self-maintaining.
#
# THE FLOOR IS NOT ENOUGH — WHY A DELEGATE ALLOWLIST WAS ADDED (#455).
#
# Everything above is a denylist wearing an allowlist's clothes. Both tables are
# floors that fail OPEN, and #455 measured what walked through:
#
#   R1  `uv run cp|mv|tee|dd|install|rm|chmod|curl -o` — a child process writes
#       wherever it likes with NO interpreter and NO shell. Verified on the
#       enforcement path: `_bash_exec_hazard` returned None AND
#       `fnmatch('uv run cp /etc/passwd /opt/x', 'uv run *')` was True. Both
#       halves were needed to prove it; either alone proves nothing.
#   R2  Unlisted wrappers whose delegate IS a listed shell — `uv run flock … sh -c`,
#       `script -c`, `su -c`, `ssh host …`, `docker run img sh -c`, `make`, and
#       `find … -exec sh -c {} +`. Note the terminator: `find -exec … \;` was
#       ALREADY denied, because `\;` tokenizes to `;` and trips
#       `_SHELL_OPERATORS`; only the `+` form survived. A test written against
#       `\;` passes while measuring nothing.
#   R3  `uv run $SHELL -c id` — the gate reads pre-expansion text.
#
# Extending the two tables was measured and rejected: two rounds of additions
# still left `find -exec`, `ssh <host> <cmd>` and `docker run` open, because each
# needs its own argument grammar. The space of spellings is not enumerable and
# the residue is invisible from inside a denylist — nothing reports what it did
# not recognise.
#
# So the leaf is INVERTED. Where a command is reached THROUGH a wrapper, the
# resolved delegate must be on `_ALLOWED_DELEGATES` below; anything else is
# `unlisted_delegate:<name>`. One predicate closes R1, R2 and R3 at once —
# `cp`, `find`, `flock`, `su`, `ssh`, `docker`, `make` and `$SHELL` are simply
# not delegates — and it does so by failing CLOSED, without touching
# `_DELEGATING_WRAPPERS` or `_INTERPRETER_FLAGS` at all. Those two tables keep
# their job: they decide what is TRANSPARENT and what is INLINE PROGRAM TEXT.
# They no longer have to be complete, because what they miss now lands on a list
# that refuses by default instead of allowing by default.
#
# WHAT THIS STILL DOES NOT CLOSE — stated here, in README.md § Status and in
# CHANGELOG.md in the same words, so no surface implies more than is true:
#
#   - **`file_write` does not and cannot constrain a child process.** It is a
#     matcher over the shim's OWN `Write`/`Edit` calls, so any program a seat
#     launches writes wherever the OS lets it. #452 and #455 both describe R1 as
#     "defeating the `file_write` fence"; there was never a fence there to
#     defeat. An ALLOWLISTED delegate that executes code reaches everything the
#     OS allows — `uv run pytest` runs the seat's own test files (which
#     `file_write: ["/opt/bst-sa/agents/N/*"]` explicitly grants it permission to
#     write), `uv run python3 <script>` runs whatever the seat just wrote, and
#     agents 2 and 3 are granted `python3 *` directly. **What bounds a seat is
#     the `bst-agent` user and POSIX modes, not this stage and not `file_write`.**
#     This list makes the surface legible and narrow; it does not make it empty.
#   - A FIRST-token command is not governed by this list — only delegates reached
#     through a wrapper are. `git *`, `gh *`, `tmux *` and `python3 *` are bounded
#     by the manifest and by the `git` rules above, exactly as before.
#   - The delegate is resolved as the LAST candidate `_delegate_starts` returns.
#     `uv run --with pytest cp /tmp/a /opt/x` and `uv run --frozen ruff check src`
#     are the SAME token shape — `--<option> <bare> <bare> …` — and differ only
#     in whether the option consumes a value, which this stage does not know.
#     Last-candidate is the fail-CLOSED reading of that ambiguity: it denies the
#     first (`cp` runs) at the cost of denying the second (`ruff` runs, and
#     `check` is refused as if it were the delegate). No documented command in
#     this repo has the second shape — every `uv run --<opt>` form here is
#     followed by the delegate and then by option-like tokens only — and a false
#     DENY names itself in the refusal. Resolving exactly would need a table of
#     `uv`'s own valued options: a fourth floor, failing open on the next `uv`
#     release, to avoid a denial the seat can read.
#
# KNOWN AND DELIBERATELY NOT CLOSED HERE: `python -` (program text on stdin,
# via heredoc). `uv run --project /opt/bst-sa python - <<'PY'` is a LIVE,
# documented seat procedure — emitted by `maw/templates.py` and asserted by
# `tests/test_maw_templates.py`, documented in
# `knowledge/playbooks/self-driving-loop-operations.md` and ADR-0005. It is the
# same hole as `-c`, and closing it means changing those templates first. Per
# AGENTS.md § "Review notes become issues, not fixes" it is deferred to #454
# rather than fixed in passing — and the walk below breaks on a bare `-` so the
# exclusion is explicit in the code, not an oversight. `python` is on the
# delegate allowlist for exactly that reason, so #455 neither closes #454 nor
# worsens it.

#: Commands whose job is to run ANOTHER command. Transparent to this stage: the
#: delegate is evaluated in their place. `uv` qualifies only for `uv run` —
#: `uv lock`, `uv sync` and `uv pip` delegate to nothing.
_DELEGATING_WRAPPERS = frozenset(
    {
        "uvx",  # `uvx --from <pkg> <cmd>`
        "env",  # `env FOO=1 bash -c x`
        "nohup",
        "nice",
        "stdbuf",
        "setsid",
        "timeout",
        "time",
        "xargs",
        "sudo",
        "doas",
        "command",  # shell builtins, reachable because bash_exec IS a shell
        "exec",
    }
)

#: Wrappers that take positional arguments of their own before the delegate.
#: `timeout 5 bash -c x` — the duration is a bare token, so the delegate walk
#: must be told to step over it or it stops on the duration and finds nothing.
_WRAPPER_POSITIONALS = {"timeout": 1}

#: Per-interpreter: (flags carrying INLINE PROGRAM TEXT, flags consuming a
#: separate VALUE). The second half exists for the same reason
#: ``_GIT_GLOBAL_VALUED`` does — `python -W ignore -c 'code'` must not read
#: `ignore` as the script name and stop walking before it reaches `-c`.
#: Valued flags are per-interpreter, never global: `-r` takes a value for
#: `node` and takes none for `bash`, and a global set would skip past `bash`'s
#: `-c` in `bash -r -c x`.
_INTERPRETER_FLAGS: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    "sh": (frozenset({"-c"}), frozenset({"-o", "--rcfile", "--init-file"})),
    "bash": (frozenset({"-c"}), frozenset({"-o", "--rcfile", "--init-file"})),
    "dash": (frozenset({"-c"}), frozenset({"-o"})),
    "ash": (frozenset({"-c"}), frozenset({"-o"})),
    "zsh": (frozenset({"-c"}), frozenset({"-o", "--rcs"})),
    "ksh": (frozenset({"-c"}), frozenset({"-o"})),
    "mksh": (frozenset({"-c"}), frozenset({"-o"})),
    "busybox": (frozenset({"-c"}), frozenset()),
    "fish": (frozenset({"-c"}), frozenset()),
    "csh": (frozenset({"-c"}), frozenset()),
    "tcsh": (frozenset({"-c"}), frozenset()),
    "python": (frozenset({"-c"}), frozenset({"-X", "-W", "-Q"})),
    "perl": (frozenset({"-e", "-E"}), frozenset({"-I", "-M", "-m"})),
    "ruby": (frozenset({"-e"}), frozenset({"-I", "-r"})),
    "node": (
        frozenset({"-e", "--eval", "-p", "--print"}),
        frozenset({"-r", "--require"}),
    ),
    "nodejs": (
        frozenset({"-e", "--eval", "-p", "--print"}),
        frozenset({"-r", "--require"}),
    ),
}

#: Programs a WRAPPER may launch (#455). Unlike every other table in this file
#: this one fails **CLOSED**: a delegate reached through a wrapper and not named
#: here is refused with `unlisted_delegate:<name>`, and — like every hazard — no
#: grant can buy past it, because this stage runs before the capability lookup.
#:
#: WHAT HAPPENS THE FIRST TIME A SEAT NEEDS A DELEGATE NOBODY LISTED. It is
#: denied. The refusal names the delegate and the rule, e.g.
#:
#:      bst-hook: DENY — bash_exec on 'uv run shellcheck x.sh'
#:                       [bash_exec_hazard:unlisted_delegate:shellcheck]
#:
#: and the unblock is one line added to this set: a tracked, reviewed,
#: CI-visible pull request. That is slower than an operator re-minting a
#: manifest, and it is the whole point. `keys/` is gitignored, so a manifest
#: change is an invisible operator action that the next re-mint can silently
#: undo; a line here is in the diff. The floors above fail OPEN, so what they
#: miss is a hole nobody sees; this list fails CLOSED, so what it misses is a
#: denial somebody reads. A list that is wrong LOUDLY beats a list that is wrong
#: SILENTLY.
#:
#: Every entry is derived from the tree, not invented — the survey ran over
#: `keys/manifest-agent*.json`, `knowledge/playbooks/`, `.claude/`,
#: `con_agents/`, `scripts/`, `docs/`, `.github/workflows/` and
#: `src/bst_coffee/maw/templates.py`. Two prefix rules extend it: any `python`
#: spelling (`_is_python_name`) and any `bst-*` console script.
_ALLOWED_DELEGATES = frozenset(
    {
        "pytest",  # ci.yml, release.yml, pre-push-gate.sh, every role playbook
        "ruff",  # ci.yml lint + format gates
        "mypy",  # ci.yml type gate
        "uv",  # `uv run uv lock` — the in-grant lockfile refresh
        "uvx",  # `uvx --from <wheel> <cmd>`; a wrapper today, listed for the
        #        # case where it is ever reached as a leaf
        "git",  # reached through a wrapper it is still fully governed by the
        #        # ~30 `_git_hazard` rules above, so it buys nothing the
        #        # `git *` grant on every manifest does not already sell
    }
)

#: Recursion bound for wrapper unwrapping. Each level strips at least one token
#: and may branch, so this caps the work; nothing legitimate nests six wrappers,
#: and exceeding it is refused rather than allowed (fail-closed). The delegate
#: allowlist consumes no depth — it is a basename test on tokens the walk has
#: already reached — so #455 did not move this bound.
_MAX_DELEGATE_DEPTH = 6


def _is_python_name(name: str) -> bool:
    """`python`, `python3`, `python3.12` and `python3.13t` are one interpreter."""
    if not name.startswith("python"):
        return False
    suffix = name[len("python") :]
    return all(char.isdigit() or char in "." for char in suffix.rstrip("t"))


def _is_allowed_delegate(name: str) -> bool:
    """May a wrapper launch this basename? See ``_ALLOWED_DELEGATES``."""
    return (
        name in _ALLOWED_DELEGATES or _is_python_name(name) or name.startswith("bst-")
    )


def _interpreter_flags(name: str) -> tuple[frozenset[str], frozenset[str]] | None:
    """Flag sets for an interpreter basename, or None if it is not one."""
    if _is_python_name(name):
        return _INTERPRETER_FLAGS["python"]
    return _INTERPRETER_FLAGS.get(name)


def _interpreter_hazard(tokens: list[str], name: str) -> str | None:
    """A command handing INLINE PROGRAM TEXT to an interpreter.

    Position matters exactly as it does for git's global options: the flag must
    appear in the interpreter's OWN option region, before the script path or
    ``-m`` module that ends it. `python3 -m pytest -c setup.cfg` passes `-c` to
    pytest, and `bash script.sh -c x` passes it to the script — neither is
    inline program text, and denying them would take the seats down.
    """
    entry = _interpreter_flags(name)
    if entry is None:
        return None
    text_flags, valued_flags = entry
    #: Clustered short options are the same flag: `bash -lc 'x'` and
    #: `python3 -Bc 'x'` are `-c`. Only single-dash tokens cluster — `--config`
    #: contains a "c" and must never match.
    #:
    #: Known over-matches, both erring CLOSED and neither a seat command
    #: (found in review, left alone rather than chased): `ruby -Itest` and
    #: `python -Xpycache_prefix=…` carry a hazard letter inside an unrelated
    #: cluster and are refused. The alternative — per-interpreter short-option
    #: grammars — is more machinery than a false DENY on a command nobody runs.
    text_letters = {flag[1] for flag in text_flags if len(flag) == 2}

    index = 1
    while index < len(tokens):
        token = tokens[index]
        if not token.startswith("-"):
            break  # the script path / first operand — options end here
        if token in ("-", "--"):
            # `-` is "read the program from stdin" and `--` ends the options.
            # The stdin form is a real hazard and a live seat procedure; see the
            # "DELIBERATELY NOT CLOSED HERE" note above.
            break
        flag = token.split("=", 1)[0]
        if flag in text_flags:
            return f"inline_program_text:{name}:{flag}"
        if not token.startswith("--") and text_letters & set(token[1:]):
            return f"inline_program_text:{name}:{token}"
        if flag in valued_flags and "=" not in token:
            index += 1  # step over the value so it is not read as the operand
        index += 1
    return None


def _delegate_starts(tail: list[str], positionals: int = 0) -> list[int]:
    """Indices in a wrapper's tail at which the delegated command may begin.

    The wrapper's own option grammar is unknown (uv alone has dozens), so this
    does not try to parse it. It walks forward over option-like tokens and
    collects every bare token that could still be the delegate, stopping at the
    first bare token that CANNOT be an option value — because from there on the
    tokens are the delegate's own arguments, not the wrapper's.

    Stopping matters as much as scanning. `uv run pytest -k git` must not have
    `git` treated as a delegate: the suffix `git` alone is harmless, but
    `uv run pytest -k git -c cfg` would then read as `git -c cfg` and be denied
    — a false positive on an ordinary test invocation.
    """
    starts: list[int] = []
    skipped = 0
    for index, token in enumerate(tail):
        if token.startswith("-"):
            continue
        starts.append(index)
        if index > 0 and tail[index - 1].startswith("-"):
            continue  # could be the previous option's value — keep looking
        if "=" in token:
            continue  # `env FOO=1 bash -c x` — an assignment, not the command
        if skipped < positionals:
            skipped += 1  # `timeout 5 bash -c x` — the wrapper's own operand
            continue
        break
    return starts


def _wrapper_tail(name: str, tokens: list[str]) -> list[str] | None:
    """Tokens of the delegated command, or None if this is not a wrapper."""
    if name == "uv":
        # Only `uv run` delegates. `uv --directory x run pytest` is legal, so
        # the subcommand is located with the same option-tolerant walk.
        rest = tokens[1:]
        for start in _delegate_starts(rest):
            if rest[start] == "run":
                return rest[start + 1 :]
        return None
    if name in _DELEGATING_WRAPPERS:
        return tokens[1:]
    return None


def _command_hazard(
    tokens: list[str],
    write_roots: tuple[str, ...],
    depth: int,
    via_wrapper: bool = False,
) -> str | None:
    """Evaluate ONE command. Wrappers are transparent; recurse into the delegate.

    ``via_wrapper`` says these tokens are what a wrapper actually hands to the
    OS, which is the only case the delegate allowlist governs — a first-token
    command is bounded by the manifest, not by ``_ALLOWED_DELEGATES``.
    """
    if not tokens:
        return None
    if depth > _MAX_DELEGATE_DEPTH:
        return "wrapper_nesting_too_deep"

    name = os.path.basename(tokens[0])

    tail = _wrapper_tail(name, tokens)
    if tail is not None:
        starts = _delegate_starts(tail, _WRAPPER_POSITIONALS.get(name, 0))
        for position, start in enumerate(starts):
            hazard = _command_hazard(
                tail[start:],
                write_roots,
                depth + 1,
                # Every candidate is scanned for hazards — that over-approximation
                # is deliberate and fail-closed. But only ONE of them is the
                # program that runs, and it is the LAST: the walk stops at the
                # first bare token that cannot be an option's value, so earlier
                # candidates are the ones that still might be. Marking them all
                # would let `uv run --with pytest cp /tmp/a /opt/x` pass on the
                # strength of `pytest`, while `cp` is what executes.
                via_wrapper=position == len(starts) - 1,
            )
            if hazard is not None:
                return hazard
        return None  # a wrapper is not itself a leaf

    hazard = (
        _git_hazard(tokens, write_roots)
        if name == "git"
        else _interpreter_hazard(tokens, name)
    )
    if hazard is not None:
        return hazard
    if via_wrapper and not _is_allowed_delegate(name):
        # `name or tokens[0]`: a trailing-slash token (`uv run -- pytest tests/`)
        # has an empty basename, and `unlisted_delegate:` with nothing after it
        # tells a blocked seat nothing. The refusal has to name something.
        return f"unlisted_delegate:{name or tokens[0]}"
    return None


#: Config keys whose VALUE is executed, or which govern the fence itself.
#: `git config` is an ordinary subcommand, so no amount of narrowing a
#: `git config *` grant distinguishes `git config user.name` from
#: `git config core.hooksPath /tmp/evil`. Matched on the key's dotted prefix so
#: `alias.anything` and `credential.helper` are covered.
_GIT_CONFIG_HAZARD_KEYS = frozenset(
    {
        "alias",  # alias.<x> = !shell
        "core.hookspath",  # relocates hooks → arbitrary code on the next op
        "core.pager",  # executed
        "core.editor",  # executed
        "core.sshcommand",  # executed
        "core.sharedrepository",  # #413: the property every fenced seat needs
        "credential.helper",  # executed, and sees credentials
        "safe.directory",  # #429: the fence itself
        "include.path",  # pulls in another config file wholesale
        "includeif",
    }
)

#: `git config` forms that only READ. Everything else is treated as a write.
_GIT_CONFIG_READ_ONLY = frozenset(
    {
        "--get",
        "--get-all",
        "--get-regexp",
        "--get-urlmatch",
        "--list",
        "-l",
        "--show-origin",
    }
)


def _git_config_hazard(tokens: list[str]) -> str | None:
    """A `git config` call that WRITES a fence-governing or executable key."""
    if any(token in _GIT_CONFIG_READ_ONLY for token in tokens):
        return None
    for token in tokens:
        if token.startswith("-"):
            continue
        key = token.split("=", 1)[0].casefold()
        if (
            key in _GIT_CONFIG_HAZARD_KEYS
            or key.split(".", 1)[0] in _GIT_CONFIG_HAZARD_KEYS
        ):
            return f"git_config_write:{key}"
    return None


#: `git worktree add` options that consume a following token (#482). Derived
#: from git 2.34.1 by behavioural probe — 692 candidates harvested from git's
#: own string table plus all 52 letters, each run against `git worktree add` —
#: NOT from `-h`. Here the probe AGREES with `-h`, which is only knowable by
#: probing: #483's `--shallow-file` was absent from git's own usage string.
#:
#: The probe also found the two properties `-h` is silent about, and they are
#: why a flat exact-match list is not enough. This is a `parse-options` region,
#: so unlike git's top-level region (#483) it **abbreviates** and **clusters**:
#:
#:     git worktree add --r              -> option `reason' requires a value
#:     git worktree add -fb              -> switch `b' requires a value
#:     git worktree add -bXBRANCH P HEAD -> exit 0, worktree created
#:
#: So a prefix of a valued long option is treated as that option, and short
#: options are read through `_short_option_letters` / `_short_flag_value`
#: rather than by a third hand-rolled parser — walking the cluster
#: left-to-right and stopping at the FIRST valued letter, because git takes
#: the rest of the token as that letter's value. Testing the letters
#: independently made `-bB` skip a token it must not.
#:
#: RESIDUE: **CI pins no git version** (`ci.yml` installs only `uv`), so this
#: table ships against a git it was not derived from. That drift is detected
#: at BUILD time by `test_the_worktree_valued_option_table_matches_the_shipped_git`,
#: which re-probes every option this git ADVERTISES — not at gate time, because
#: refusing at CI beats refusing a seat over a version nobody could probe.
#:
#: That guard is **not** this derivation re-run, and the difference matters. Its
#: domain is git's own help output — 8 long options on 2.34.1, 10 on 2.54,
#: against the 6 a hand-listed set carried — so it widens as git grows and it
#: catches an advertised option changing arity in either direction. But an
#: option git does NOT advertise is invisible to it: the `--shallow-file` shape
#: that let #483 through. Closing that needs the string-table sweep above, whose
#: 692 candidates cost thousands of process spawns, so it stays a derivation-time
#: method and the unadvertised residue is **not covered by any test**.
_WORKTREE_ADD_VALUED_LONG = frozenset({"--reason"})
_WORKTREE_ADD_VALUED_SHORT = frozenset({"b", "B"})

#: `--` and `--end-of-options` end the option region: the next token is the path
#: whatever it starts with. Real git honours both. Before this, they were walked
#: past as ordinary dash-tokens, so `git worktree add -- /tmp/evil` resolved the
#: COMMIT-ISH as the candidate — a DENY that was correct by accident and named
#: the wrong path, which is why the test asserts the reason string.
_WORKTREE_END_OF_OPTIONS = frozenset({"--", "--end-of-options"})


def _git_worktree_hazard(tokens: list[str], write_roots: tuple[str, ...]) -> str | None:
    """A `git worktree add` whose path escapes every ``file_write`` grant.

    `git worktree add` places a complete working copy of the repository at an
    arbitrary path, and every later git write into it is git's write — never a
    ``file_write`` call. So the fence never sees it. This is how
    `.git/worktrees/wt-engin2` came to live in `/tmp`, outside the repo and
    owned by the wrong user (see the Stage-0 research).

    With no ``file_write`` grant at all there is no fence to escape, so nothing
    is asserted — deny-by-default on ``bash_exec`` already governs that case.
    """
    if len(tokens) < 3 or tokens[1] != "worktree" or tokens[2] != "add":
        return None
    if not write_roots:
        return None
    index = _worktree_add_path_index(tokens)
    if index is None:
        return None
    candidate = os.path.abspath(tokens[index])
    if any(
        candidate == root or candidate.startswith(root.rstrip("/") + os.sep)
        for root in write_roots
    ):
        return None
    return f"worktree_outside_fence:{candidate}"


def _worktree_add_path_index(tokens: list[str]) -> int | None:
    """Index of the worktree PATH in `git worktree add …`, or None.

    The previous walk took the first token not starting with `-`, skipping
    option NAMES but never their VALUES (#482). Both directions were live:

    * **fail-open** — `worktree add -b agents/1 /tmp/evil main` read `agents/1`
      as the path, resolved it inside the fence, and never examined `/tmp/evil`.
      `-b` needs no `--lock` precondition and `agents/1` is a real branch here,
      so this was the everyday spelling of the escape.
    * **false-deny** — `worktree add --lock --reason "bst-sa seat 1 (fenced)"
      <root> main` refused, naming `/opt/bst-sa/bst-sa seat 1 (fenced)`, a path
      that does not exist. That is the repo's own documented invocation, and a
      denied-but-legitimate command is how fences get switched off.

    Deliberately NOT #484's table-free boundary rule: that walk hunts a *flag*,
    so over-skipping is fail-closed and free. This one hunts a *positional*, so
    over-skipping shifts the candidate onto the commit-ish — which in this repo
    is routinely a branch named `agents/1`, resolving INSIDE the fence. Measured
    on a 30-case table it scored worse than no fix at all.
    """
    index = 3
    while index < len(tokens):
        token = tokens[index]
        if token in _WORKTREE_END_OF_OPTIONS:
            index += 1
            break  # the next token is the path, whatever it starts with
        if token.startswith("--"):
            name = token.split("=", 1)[0]
            if "=" not in token and any(
                option.startswith(name) for option in _WORKTREE_ADD_VALUED_LONG
            ):
                index += 1  # the value is a separate token; skip it
            index += 1
            continue
        if token.startswith("-"):
            letters = _short_option_letters(token)
            for letter in letters:
                if letter not in _WORKTREE_ADD_VALUED_SHORT:
                    continue
                # git's parse-options: the FIRST valued letter in a cluster
                # consumes the REST of the token as its value, or the next token
                # when it is the last character. Everything after it is that
                # value, not more option letters.
                #
                # Testing the valued letters independently was a fail-open in a
                # spelling `main` refuses: for `-bB`, `b` correctly reported the
                # attached value "B", but the loop went on to test `B`, whose
                # value is "", and skipped a token — landing the walk on the
                # commit-ish, which for a seat resolves inside its own fence.
                # `-Bweb`, `-Blib`, `-bSUB` are the same shape, and they are
                # ordinary branch names.
                if _short_flag_value(token, letter) == "":
                    index += 1  # value is the NEXT token; attached needs no skip
                break
            index += 1
            continue
        break
    return index if index < len(tokens) else None


def _short_option_letters(token: str) -> str:
    """The option LETTERS of a `-abc<value>` token, or "" if it is not one.

    git's parse-options accepts clustered shorts, and lets a value-taking short
    option carry its value attached: `-x id`, `-xid` and `-yxid` are the same
    request. The letters are the token's leading ALPHANUMERIC run — an option
    letter is always alphanumeric, so the first character that is not one is
    where the value began (`-u/tmp/p`, `-ccore.x=y`, `-Salice@example.com`).

    Cutting there is what closes the fail-open the first revision shipped: it
    skipped any token containing `=`, so `git difftool -xid=1 HEAD` walked past
    a rule that catches `git difftool -xid HEAD`.
    """
    if not token.startswith("-") or token.startswith("--") or len(token) < 2:
        return ""
    body = token[1:]
    for index, character in enumerate(body):
        if not character.isalnum():
            return body[:index]
    return body


def _short_flag_value(token: str, letter: str) -> str | None:
    """Value attached to `-<letter>` inside a short-option token, or None.

    `-c v`, `-cv` and `-ncv` are the same request to git; in every attached
    spelling the value is the rest of the token after the letter. Returns ""
    when the token ends at the letter, meaning the value is the NEXT token.
    """
    if not token.startswith("-") or token.startswith("--") or len(token) < 2:
        return None
    body = token[1:]
    index = body.find(letter)
    if index < 0:
        return None
    return body[index + 1 :]


def _git_subcommand_hazard(subcommand: str, args: list[str]) -> str | None:
    """The git exec surface that only means "run this" for SOME subcommand (#466).

    ``args`` are the tokens after the subcommand, with global options already
    stripped by the caller. Three rules, in order:

    1. a flag from ``_GIT_EXEC_FLAGS_BY_SUBCOMMAND`` — including its clustered
       short spelling — → ``git_exec_flag:<flag>``;
    2. the first bare token being a command-taking verb →
       ``git_exec_subcommand:<sub>:<verb>``;
    3. a ``-c``/``--config``/``--config-env`` whose value has the shape
       ``key=value`` → ``git_config_injection:<flag>``.

    Reason 1 keeps the ``git_exec_flag:`` prefix the subcommand-independent
    table already emits: to a blocked seat the two are the same refusal, and
    splitting the reason code would say something about this file's internals
    rather than about the command.
    """
    flags = _GIT_EXEC_FLAGS_BY_SUBCOMMAND.get(subcommand, frozenset())
    letters = _GIT_EXEC_SHORT_LETTERS.get(subcommand, frozenset())
    for token in args:
        if token.split("=", 1)[0] in flags:
            return f"git_exec_flag:{token.split('=', 1)[0]}"
        for character in _short_option_letters(token) if letters else "":
            if character in letters:
                return f"git_exec_flag:-{character}"

    if subcommand in _GIT_EXEC_SUBCOMMANDS:
        return f"git_exec_subcommand:{subcommand}"

    verbs = _GIT_EXEC_SUBCOMMAND_VERBS.get(subcommand, frozenset())
    for token in args:
        if token.startswith("-"):
            continue
        if token in verbs:
            return f"git_exec_subcommand:{subcommand}:{token}"
        break  # only the FIRST bare token is the verb

    if subcommand not in _GIT_CONFIG_INJECTION_SUBCOMMANDS:
        return None
    for position, token in enumerate(args):
        name = token.split("=", 1)[0]
        if name in _GIT_CONFIG_INJECTION_FLAGS and name.startswith("--"):
            value = token.split("=", 1)[1] if "=" in token else ""
        elif "c" in _short_option_letters(token):
            # `-c core.x=y`, `-ccore.x=y` and the clustered `-nccore.x=y` are
            # one request to git. Reading only the bare `-c` token is the hole
            # review found: `-ccore.hooksPath=<dir>` split to `-ccore.hooksPath`,
            # which is in no table, and cloned with an attacker's hooks.
            value = _short_flag_value(token, "c") or ""
        else:
            continue
        if not value and position + 1 < len(args):
            following = args[position + 1]
            # A following OPTION is not this flag's value.
            value = "" if following.startswith("-") else following
        if "=" in value:
            return f"git_config_injection:{'-c' if not name.startswith('--') else name}"
    return None


def _git_hazard(tokens: list[str], write_roots: tuple[str, ...]) -> str | None:
    """The `git` rules (#426/#430), unchanged.

    Extracted from ``_bash_exec_hazard`` by #452 so that the recursion can reach
    it through a wrapper. Before that, `uv run git -c alias.x='!sh' x` escaped
    every rule below — the first token was not `git`, so the stage returned None
    and the command went to the capability lookup, where `uv run *` allowed it.
    """
    index = 1
    while index < len(tokens):
        token = tokens[index]
        if not token.startswith("-"):
            break  # the subcommand — global options end here
        name = token.split("=", 1)[0]
        if name in _GIT_GLOBAL_HAZARDS:
            return f"git_global_option:{name}"
        if (
            name not in _GIT_GLOBAL_VALUED
            and name not in _GIT_GLOBAL_BOOLEAN
            and name not in _GIT_GLOBAL_QUERY
        ):
            # #483: an unrecognised global must not be able to END this walk.
            # It cannot be classified, so its arity is unknown; if it in fact
            # takes a value, the value is read as the subcommand and every rule
            # below is skipped. Refusing here is loud and costs one tracked line
            # to correct; admitting it is silent and re-opens the whole table.
            return f"git_global_option:{name}"
        if name in _GIT_GLOBAL_VALUED and "=" not in token:
            index += 1  # skip the value so it is not read as the subcommand
        index += 1

    for token in tokens[index:]:
        if token.split("=", 1)[0] in _GIT_SUBCOMMAND_HAZARDS:
            return f"git_exec_flag:{token.split('=', 1)[0]}"

    # Re-root the token list at the subcommand so the per-subcommand checks see
    # a canonical ["git", <subcommand>, …] regardless of any global options.
    canonical = ["git", *tokens[index:]]
    subcommand = canonical[1] if len(canonical) > 1 else ""
    if "--" in subcommand:
        # git's own naming convention for internal plumbing — see the comment
        # block above the tables. Matched on the SUBCOMMAND only: `git log
        # --oneline` has a `--` in an OPTION and is untouched.
        return f"git_internal_helper:{subcommand}"
    hazard = _git_subcommand_hazard(subcommand, canonical[2:])
    if hazard is not None:
        return hazard
    if subcommand == "config":
        return _git_config_hazard(canonical[2:])
    if subcommand == "worktree":
        return _git_worktree_hazard(canonical, write_roots)
    return None


def _write_roots_of(capabilities: dict[str, list[str]]) -> tuple[str, ...]:
    """Directory prefixes implied by the ``file_write`` grants."""
    roots: list[str] = []
    for pattern in capabilities.get("file_write", ()):
        head = pattern.split("*", 1)[0]
        if head:
            roots.append(os.path.abspath(head))
    return tuple(roots)


def _bash_exec_hazard(target: str, write_roots: tuple[str, ...] = ()) -> str | None:
    """Reason this shell command may not run, or None.

    Applied to every ``bash_exec`` target before any capability is consulted.
    Returns a short machine-readable reason so the sink event says WHICH hazard
    fired rather than a generic denial.
    """
    try:
        lexer = shlex.shlex(target, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        # Unbalanced quotes: the string cannot be parsed, so it cannot be
        # reasoned about. "I could not read it" is not "it is safe."
        return "unparseable_command"

    if not tokens:
        return None

    for token in tokens:
        if token in _SHELL_OPERATORS:
            return "shell_operator"

    # #452: the first token is no longer required to be `git`. Wrappers are
    # transparent and the delegate is evaluated in their place, so `uv run` —
    # granted by every manifest — cannot buy an interpreter or a hazardous git.
    return _command_hazard(tokens, write_roots, 0)
