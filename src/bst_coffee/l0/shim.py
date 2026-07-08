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
