"""Tests for scripts/refresh-manifests.py — the L0 manifest renewer (#273).

The renewer re-signs the fenced agents' mission manifests like-for-like. The crux is
**byte-compatibility with the live fence**: a re-signed manifest must verify under the
real ``bst_coffee.l0.shim`` verifier (test #6) — otherwise renewal would silently lock
the loop. All tests use an **ephemeral** Ed25519 keypair; the real operator key is never
touched.

The script has a hyphenated filename (not an importable module name), so it is loaded
from its path via importlib.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from bst_coffee.l0.shim import ManifestError, MissionManifest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "refresh-manifests.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("refresh_manifests", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


rm = _load_module()


def _ephemeral() -> Ed25519PrivateKey:
    return Ed25519PrivateKey.generate()


def _pub_pem(key: Ed25519PrivateKey) -> bytes:
    return key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )


def _sample_manifest() -> dict:
    return {
        "actor": "operator",
        "issued_at": 1000.0,
        "expires_at": 1000.0 + 3600.0,
        "nonce": "old-nonce-abcdef",
        "capabilities": {
            "file_write": ["/opt/bst-sa/agents/1/src/x.py"],
            "bash_exec": ["git status", "uv run pytest -q"],
        },
        "signature": "00deadbeef",  # the old signature — irrelevant, _resign re-signs
    }


def test_resign_keeps_actor_and_caps_verbatim() -> None:
    """actor + capabilities are copied byte-for-byte — never broadened."""
    m = _sample_manifest()
    new = rm._resign(m, _ephemeral(), ttl=604800.0, now=2000.0)
    assert new["actor"] == m["actor"]
    assert new["capabilities"] == m["capabilities"]  # deep-equal, unchanged


def test_resign_bumps_times_by_ttl() -> None:
    new = rm._resign(_sample_manifest(), _ephemeral(), ttl=604800.0, now=2000.0)
    assert new["issued_at"] == 2000.0
    assert new["expires_at"] == 2000.0 + 604800.0


def test_resign_fresh_nonce() -> None:
    m = _sample_manifest()
    new = rm._resign(m, _ephemeral(), ttl=3600.0, now=2000.0)
    assert new["nonce"] != m["nonce"]
    assert len(new["nonce"]) == 32  # os.urandom(16).hex()


def test_resign_signature_verifies_and_tamper_fails() -> None:
    key = _ephemeral()
    new = rm._resign(_sample_manifest(), key, ttl=3600.0, now=2000.0)
    # the new signature verifies over the canonical payload
    key.public_key().verify(bytes.fromhex(new["signature"]), rm._signed_payload(new))
    # tampering a signed field invalidates it
    tampered = {**new, "expires_at": new["expires_at"] + 1.0}
    from cryptography.exceptions import InvalidSignature

    with pytest.raises(InvalidSignature):
        key.public_key().verify(
            bytes.fromhex(tampered["signature"]), rm._signed_payload(tampered)
        )


def test_resigned_manifest_passes_live_shim(tmp_path: Path) -> None:
    """THE crux: a re-signed manifest verifies under the real bst_coffee.l0.shim fence."""
    import time

    key = _ephemeral()
    new = rm._resign(_sample_manifest(), key, ttl=604800.0, now=time.time())

    manifest_path = tmp_path / "manifest-agent1.json"
    manifest_path.write_text(json.dumps(new, indent=2))
    pub_path = tmp_path / "operator.pub.pem"
    pub_path.write_bytes(_pub_pem(key))

    loaded = MissionManifest.load_from_env(
        env={
            "BST_MANIFEST_PATH": str(manifest_path),
            "BST_OPERATOR_PUBKEY_PATH": str(pub_path),
        }
    )
    assert loaded.actor == "operator"
    assert loaded.capabilities == _sample_manifest()["capabilities"]


def test_dry_run_writes_nothing(tmp_path: Path) -> None:
    key = _ephemeral()
    path = tmp_path / "manifest-agent1.json"
    original = json.dumps(_sample_manifest(), indent=2)
    path.write_text(original)
    archive_dir = tmp_path / "archive"

    ok = rm.refresh_one(
        path,
        key,
        key.public_key(),
        ttl=604800.0,
        now=2000.0,
        dry_run=True,
        archive_dir=archive_dir,
    )
    assert ok is True
    assert path.read_text() == original  # untouched
    assert not archive_dir.exists()  # nothing archived


def test_missing_operator_key_exits_nonzero(tmp_path: Path) -> None:
    """No operator.key.pem in the keys dir → exit non-zero (fail-closed)."""
    with pytest.raises(SystemExit) as exc:
        rm._load_operator_keys(tmp_path)
    assert exc.value.code != 0


def test_verify_failure_aborts_without_write(tmp_path: Path) -> None:
    """A pub/priv mismatch → verify fails → the manifest is NOT written (fail-closed)."""
    signer = _ephemeral()
    wrong_pub = _ephemeral().public_key()  # does not match `signer`
    path = tmp_path / "manifest-agent1.json"
    original = json.dumps(_sample_manifest(), indent=2)
    path.write_text(original)
    archive_dir = tmp_path / "archive"

    ok = rm.refresh_one(
        path,
        signer,
        wrong_pub,
        ttl=604800.0,
        now=2000.0,
        dry_run=False,
        archive_dir=archive_dir,
    )
    assert ok is False
    assert path.read_text() == original  # not overwritten
    assert not archive_dir.exists()  # not archived


def test_resigned_manifest_rejected_when_tampered_via_shim(tmp_path: Path) -> None:
    """Sanity: a manifest whose body is edited after signing fails the live shim."""
    key = _ephemeral()
    new = rm._resign(_sample_manifest(), key, ttl=604800.0, now=2000.0)
    new["capabilities"] = {"bash_exec": ["rm -rf /"]}  # broaden after signing → bad sig

    manifest_path = tmp_path / "manifest-agent1.json"
    manifest_path.write_text(json.dumps(new, indent=2))
    pub_path = tmp_path / "operator.pub.pem"
    pub_path.write_bytes(_pub_pem(key))

    with pytest.raises(ManifestError):
        MissionManifest.load_from_env(
            env={
                "BST_MANIFEST_PATH": str(manifest_path),
                "BST_OPERATOR_PUBKEY_PATH": str(pub_path),
            }
        )
