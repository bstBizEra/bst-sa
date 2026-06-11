"""Pure verify/sign core for signed MAW missions — the security spine.

The pane command channel (``send-keys``) is unauthenticated: anything that can
write to an agent's pane can impersonate the operator. This module lets an agent
**verify a mission's authorship before acting**, reusing the L0 Ed25519 operator
key (the same trust root that signs capability manifests in
``scripts/mint-manifest.py``) — no new crypto.

It is PURE: no IO, no shelling out, no network, no clock. ``verify_mission`` is a
total function from ``(envelope, pubkey)`` to a :class:`MissionVerdict`, and is
**fail-closed** — any error (bad signature, malformed envelope, wrong key,
decode failure) collapses to ``ok=False`` with a reason; it never raises into a
pass. The thin IO shell that reads panes and dispatches (and tracks nonce replay
across sessions) is a separate layer (separate issue); it is deliberately absent
here so the verify core stays pure and deterministic.

``sign_mission`` is the single operator-side touch of the private key, kept
minimal and clearly operator-only.

The signed bytes mirror ``mint-manifest.py``'s canonical serialization
(``json.dumps(payload, sort_keys=True, separators=(",", ":"))``), keeping the
mission trust root byte-consistent with the manifest trust root.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)


@dataclass(frozen=True)
class MissionEnvelope:
    """A dispatched mission plus its operator signature.

    The signed fields (``issue``, ``agent``, ``steps``, ``ts``, ``nonce``) are
    everything an agent acts on; ``sig`` is the operator's Ed25519 signature over
    :func:`canonical_bytes` of those fields, hex-encoded.
    """

    issue: int
    agent: int
    steps: str
    ts: str
    nonce: str
    sig: str


@dataclass(frozen=True)
class MissionVerdict:
    """The result of :func:`verify_mission`. ``ok`` is True only on a valid sig."""

    ok: bool
    reason: str


# Signed fields, in a fixed order — everything in the envelope except ``sig``.
_SIGNED_FIELDS = ("issue", "agent", "steps", "ts", "nonce")


def canonical_bytes(env: MissionEnvelope) -> bytes:
    """Deterministic serialization of the signed fields only (excludes ``sig``).

    Stable key order via ``sort_keys`` and tight separators — identical signed
    fields always yield identical bytes, mirroring ``mint-manifest.py``.
    """
    payload = {field: getattr(env, field) for field in _SIGNED_FIELDS}
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def verify_mission(env: MissionEnvelope, pubkey_pem: bytes) -> MissionVerdict:
    """Verify ``env``'s signature against ``pubkey_pem`` — pure and fail-closed.

    Returns ``MissionVerdict(ok=True, ...)`` **only** when the Ed25519 signature
    in ``env.sig`` validates over :func:`canonical_bytes` against the public key.
    Any error — malformed PEM, non-hex sig, wrong key, bad signature — collapses
    to ``ok=False`` with a reason. This function never raises into a pass.
    """
    try:
        public_key = serialization.load_pem_public_key(pubkey_pem)
    except Exception as exc:  # noqa: BLE001 — fail-closed on any key-load error
        return MissionVerdict(ok=False, reason=f"bad public key: {exc!r}")

    if not isinstance(public_key, Ed25519PublicKey):
        return MissionVerdict(ok=False, reason="public key is not Ed25519")

    try:
        signature = bytes.fromhex(env.sig)
    except Exception as exc:  # noqa: BLE001 — non-hex / missing signature
        return MissionVerdict(ok=False, reason=f"malformed signature: {exc!r}")

    try:
        public_key.verify(signature, canonical_bytes(env))
    except Exception as exc:  # noqa: BLE001 — InvalidSignature or anything else
        return MissionVerdict(ok=False, reason=f"signature does not verify: {exc!r}")

    return MissionVerdict(ok=True, reason="ok")


def sign_mission(env_unsigned: MissionEnvelope, privkey_pem: bytes) -> MissionEnvelope:
    """Operator-side: sign ``env_unsigned`` and return a fully-signed envelope.

    The single place that touches the private key. ``env_unsigned.sig`` is
    ignored (signed bytes exclude ``sig``); the returned envelope carries the
    fresh hex signature. Uses ``cryptography`` Ed25519, same as
    ``mint-manifest.py``.
    """
    private_key = serialization.load_pem_private_key(privkey_pem, password=None)
    if not isinstance(private_key, Ed25519PrivateKey):
        raise TypeError("private key is not Ed25519")
    signature = private_key.sign(canonical_bytes(env_unsigned))
    return replace(env_unsigned, sig=signature.hex())
