"""HMAC-SHA256 dispatch signing — lightweight symmetric mission authentication.

Complements the Ed25519 operator-key signing in :mod:`bst_coffee.maw.mission`.
Ed25519 is asymmetric (private key signs; any public-key holder verifies);
HMAC-SHA256 is symmetric — sign and verify share the same secret, making it
suitable for automated or bootstrapped contexts (CI pipelines, sandboxed
testing) where provisioning a full Ed25519 key pair is impractical.

Decision rationale: ADR-0004 (``docs/adr/0004-mission-dispatch-signing.md``).

Pure: no IO, no shelling out, no network, no clock. :func:`verify_dispatch`
is fail-closed — any error (bad secret type, malformed hex, etc.) collapses to
``ok=False``; it never raises into a pass. Uses :func:`hmac.compare_digest`
for constant-time comparison to prevent timing attacks.

Both functions reuse :func:`~bst_coffee.maw.mission.canonical_bytes` from the
Ed25519 module — the signed payload bytes are identical regardless of
algorithm, so the same deterministic serialization backs both primitives.
"""

from __future__ import annotations

import hashlib
import hmac

from bst_coffee.maw.mission import MissionEnvelope, MissionVerdict, canonical_bytes


def sign_dispatch(env: MissionEnvelope, secret: bytes) -> str:
    """Return the HMAC-SHA256 hex digest of ``env``'s canonical signed bytes.

    The caller stores the returned hex string as ``env.sig`` (via
    ``dataclasses.replace``) before dispatching. ``env.sig`` is excluded from
    the signed bytes (``canonical_bytes`` only covers the five payload fields),
    so the value of ``env.sig`` at call time is irrelevant.
    """
    return hmac.new(secret, canonical_bytes(env), hashlib.sha256).hexdigest()


def verify_dispatch(env: MissionEnvelope, secret: bytes) -> MissionVerdict:
    """Verify ``env.sig`` (HMAC-SHA256 hex) against ``secret`` — fail-closed.

    Returns ``MissionVerdict(ok=True, reason="ok")`` only when the HMAC
    matches. Uses :func:`hmac.compare_digest` for constant-time comparison.
    Any error collapses to ``ok=False`` with a reason string; this function
    never raises into a pass.
    """
    try:
        expected = sign_dispatch(env, secret)
        if hmac.compare_digest(expected, env.sig):
            return MissionVerdict(ok=True, reason="ok")
        return MissionVerdict(ok=False, reason="signature does not match")
    except Exception as exc:  # noqa: BLE001
        return MissionVerdict(ok=False, reason=f"hmac error: {exc!r}")
