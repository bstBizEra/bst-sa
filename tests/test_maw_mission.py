"""Tests for the pure MAW mission verify/sign core (#146).

Covers the sign→verify roundtrip, tamper/wrong-key/malformed rejection, the
fail-closed contract (no raise on bad input), canonical-bytes determinism, and a
static purity guard on the module source.

Key generation here lives in the tests (operator-side), not in the pure module.
"""

from __future__ import annotations

import dataclasses
import inspect

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from bst_coffee.maw import (
    MissionEnvelope,
    MissionVerdict,
    canonical_bytes,
    sign_mission,
    verify_mission,
)
from bst_coffee.maw import mission as mission_mod


def _keypair() -> tuple[bytes, bytes]:
    """Generate an Ed25519 keypair, returned as (private_pem, public_pem)."""
    key = Ed25519PrivateKey.generate()
    priv = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    pub = key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return priv, pub


def _unsigned() -> MissionEnvelope:
    """A representative unsigned envelope (sig empty until signed)."""
    return MissionEnvelope(
        issue=146,
        agent=2,
        steps="implement mission.py; add tests; bump version",
        ts="2026-06-12T00:00:00Z",
        nonce="0123456789abcdef",
        sig="",
    )


def test_sign_then_verify_roundtrip() -> None:
    """Sign with the private key, verify with the matching public key → ok."""
    priv, pub = _keypair()
    signed = sign_mission(_unsigned(), priv)
    assert signed.sig  # signature populated
    verdict = verify_mission(signed, pub)
    assert isinstance(verdict, MissionVerdict)
    assert verdict.ok is True


def test_tampered_steps_fails() -> None:
    """Flipping one byte of ``steps`` after signing → signature no longer valid."""
    priv, pub = _keypair()
    signed = sign_mission(_unsigned(), priv)
    tampered = dataclasses.replace(signed, steps=signed.steps + "!")
    verdict = verify_mission(tampered, pub)
    assert verdict.ok is False
    assert verdict.reason


def test_wrong_key_fails() -> None:
    """A valid signature verified against a different pubkey → ok=False."""
    priv, _pub = _keypair()
    _other_priv, other_pub = _keypair()
    signed = sign_mission(_unsigned(), priv)
    verdict = verify_mission(signed, other_pub)
    assert verdict.ok is False
    assert verdict.reason


def test_malformed_envelope_fails_closed() -> None:
    """Garbage/missing signature returns ok=False and never raises."""
    _priv, pub = _keypair()
    base = _unsigned()

    # Non-hex signature.
    garbage = dataclasses.replace(base, sig="not-a-hex-signature")
    verdict = verify_mission(garbage, pub)
    assert verdict.ok is False
    assert verdict.reason

    # Empty signature.
    empty = dataclasses.replace(base, sig="")
    assert verify_mission(empty, pub).ok is False

    # Valid-hex but wrong-length / bogus signature.
    bogus = dataclasses.replace(base, sig="deadbeef")
    assert verify_mission(bogus, pub).ok is False

    # Malformed public key also fails closed (no raise).
    signed = sign_mission(base, _keypair()[0])
    assert verify_mission(signed, b"-----not a key-----").ok is False


def test_canonical_bytes_deterministic() -> None:
    """Identical signed fields → byte-identical canonical serialization.

    The differing ``sig`` field must not affect canonical bytes (it is excluded),
    and key order must be stable regardless of construction.
    """
    base = _unsigned()
    same_fields_diff_sig = dataclasses.replace(base, sig="ffff")
    assert canonical_bytes(base) == canonical_bytes(same_fields_diff_sig)

    # Stable across repeated calls.
    assert canonical_bytes(base) == canonical_bytes(base)

    # A changed signed field DOES change the bytes.
    changed = dataclasses.replace(base, nonce="fedcba9876543210")
    assert canonical_bytes(base) != canonical_bytes(changed)

    # sig is genuinely excluded from the signed payload.
    assert b"sig" not in canonical_bytes(base)


def test_verify_is_pure() -> None:
    """Static guard: the mission source contains no IO/subprocess/network."""
    source = inspect.getsource(mission_mod)
    forbidden = [
        "subprocess",
        "os.system",
        "exec",
        "requests",
        "urllib",
        "socket",
        "open(",
        "gh ",
        "tmux",
    ]
    present = [tok for tok in forbidden if tok in source]
    assert not present, f"mission.py must stay pure; found: {present}"
