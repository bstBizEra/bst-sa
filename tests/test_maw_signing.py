"""Tests for HMAC-SHA256 dispatch signing (bst_coffee.maw.signing)."""

from __future__ import annotations

from dataclasses import replace

from bst_coffee.maw.mission import MissionEnvelope
from bst_coffee.maw.signing import sign_dispatch, verify_dispatch

_SECRET = b"test-secret-key-for-bst-dispatch"


def _env() -> MissionEnvelope:
    return MissionEnvelope(
        issue=346,
        agent=1,
        steps="step 1. implement\nstep 2. test",
        ts="2026-06-26T00:00:00Z",
        nonce="nonce-abc123",
        sig="",
    )


def test_sign_verify_roundtrip() -> None:
    """sign_dispatch then verify_dispatch with the same secret returns ok=True."""
    env = _env()
    sig = sign_dispatch(env, _SECRET)
    verdict = verify_dispatch(replace(env, sig=sig), _SECRET)
    assert verdict.ok
    assert verdict.reason == "ok"


def test_wrong_secret_rejected() -> None:
    """verify_dispatch with the wrong secret returns ok=False."""
    env = _env()
    sig = sign_dispatch(env, _SECRET)
    verdict = verify_dispatch(replace(env, sig=sig), b"wrong-secret")
    assert not verdict.ok


def test_tampered_steps_rejected() -> None:
    """Tampering with a signed field invalidates the HMAC and returns ok=False."""
    env = _env()
    sig = sign_dispatch(env, _SECRET)
    tampered = replace(env, steps="injected step", sig=sig)
    verdict = verify_dispatch(tampered, _SECRET)
    assert not verdict.ok
