"""Tests for scripts/refresh-manifests.py — the L0 manifest renewal utility (#273).

Productizes the manual Jun-19 re-sign after the Jun-18 TTL-expiry loop stall.
The pure ``_resign`` core is tested directly; the file orchestration (``renew``)
is tested against an ephemeral keys dir. NONE of these tests touch the real
operator key or the live ``keys/manifest-agent*.json`` — they mint a throwaway
Ed25519 keypair per test, exactly as the issue requires.

The script lives under ``scripts/`` with a hyphenated filename (not an importable
module name), so it is loaded from its path via importlib.
"""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import pytest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "refresh-manifests.py"


def _load_module():
    """Load the hyphen-named script from its file path (no __main__ run)."""
    spec = importlib.util.spec_from_file_location("refresh_manifests", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


rm = _load_module()


def _manifest(actor: str = "archi-agent-1") -> dict:
    """A representative manifest with a (stale) signature placeholder."""
    return {
        "actor": actor,
        "issued_at": 1.0,
        "expires_at": 2.0,
        "nonce": "deadbeef" * 4,
        "capabilities": {
            "bash_exec": ["git *", "gh issue *", "uv run *"],
            "file_write": ["/opt/bst-sa/agents/1/*"],
        },
        "signature": "00" * 64,
    }


def _write_keypair(keys_dir: Path) -> Ed25519PrivateKey:
    """Write a fresh ephemeral operator keypair into *keys_dir*; return the key."""
    keys_dir.mkdir(parents=True, exist_ok=True)
    key = Ed25519PrivateKey.generate()
    (keys_dir / "operator.key.pem").write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    (keys_dir / "operator.pub.pem").write_bytes(
        key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    return key


# --------------------------------------------------------------------------- #
# _resign — the pure re-sign core
# --------------------------------------------------------------------------- #


def test_resign_keeps_actor_and_capabilities_verbatim() -> None:
    key = Ed25519PrivateKey.generate()
    src = _manifest()
    out = rm._resign(src, key, ttl=604800.0, now=1000.0)
    assert out["actor"] == src["actor"]
    # byte-identical capabilities — no broadening, no reordering of contents
    assert json.dumps(out["capabilities"], sort_keys=True) == json.dumps(
        src["capabilities"], sort_keys=True
    )
    # the source dict is not mutated
    assert src["issued_at"] == 1.0
    assert src["nonce"] == "deadbeef" * 4


def test_resign_bumps_issued_and_expires_by_ttl() -> None:
    key = Ed25519PrivateKey.generate()
    out = rm._resign(_manifest(), key, ttl=86400.0, now=1000.0)
    assert out["issued_at"] == 1000.0
    assert out["expires_at"] == 1000.0 + 86400.0


def test_resign_mints_a_fresh_nonce() -> None:
    key = Ed25519PrivateKey.generate()
    src = _manifest()
    out = rm._resign(src, key, ttl=604800.0, now=1000.0)
    assert out["nonce"] != src["nonce"]
    assert len(out["nonce"]) == 32  # 16 random bytes, hex-encoded


def test_resign_signature_verifies_against_matching_pubkey() -> None:
    key = Ed25519PrivateKey.generate()
    out = rm._resign(_manifest(), key, ttl=604800.0, now=1000.0)
    # verifies over the canonical body (signature stripped) — must NOT raise
    rm._verify(out, key.public_key())


def test_resign_signature_rejected_by_a_different_key() -> None:
    out = rm._resign(_manifest(), Ed25519PrivateKey.generate(), ttl=604800.0, now=1.0)
    with pytest.raises(InvalidSignature):
        rm._verify(out, Ed25519PrivateKey.generate().public_key())


def test_resign_preserves_unknown_fields() -> None:
    """Forward-compat: a field the tool does not know about is carried over."""
    key = Ed25519PrivateKey.generate()
    src = _manifest()
    src["scope"] = "phase-17"
    out = rm._resign(src, key, ttl=604800.0, now=1000.0)
    assert out["scope"] == "phase-17"


# --------------------------------------------------------------------------- #
# renew — file orchestration
# --------------------------------------------------------------------------- #


def test_dry_run_writes_nothing(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    keys = tmp_path / "keys"
    _write_keypair(keys)
    mpath = keys / "manifest-agent1.json"
    before = json.dumps(_manifest(), indent=2)
    mpath.write_text(before, encoding="utf-8")

    rc = rm.renew(keys, ttl=604800.0, now=1000.0, dry_run=True)

    assert rc == 0
    assert mpath.read_text(encoding="utf-8") == before  # untouched
    assert not (keys / "archive").exists()  # no archive on dry-run
    assert "would renew" in capsys.readouterr().out


def test_renew_writes_archives_and_verifies(tmp_path: Path) -> None:
    keys = tmp_path / "keys"
    key = _write_keypair(keys)
    mpath = keys / "manifest-agent1.json"
    src = _manifest()
    mpath.write_text(json.dumps(src, indent=2), encoding="utf-8")

    rc = rm.renew(keys, ttl=604800.0, now=1000.0, dry_run=False)

    assert rc == 0
    new_doc = json.loads(mpath.read_text(encoding="utf-8"))
    assert new_doc["issued_at"] == 1000.0
    assert new_doc["expires_at"] == 1000.0 + 604800.0
    assert new_doc["actor"] == src["actor"]
    assert new_doc["capabilities"] == src["capabilities"]
    # the written manifest verifies against the operator public key
    rm._verify(new_doc, key.public_key())
    # the pre-renewal file was archived verbatim
    archived = list((keys / "archive").glob("manifest-agent1.*.json"))
    assert len(archived) == 1
    assert json.loads(archived[0].read_text(encoding="utf-8"))["nonce"] == src["nonce"]


@pytest.mark.skipif(
    os.name != "posix",
    reason=(
        "POSIX file modes: Windows chmod only toggles the read-only bit, so "
        "0o600 is unrepresentable. keys/ protection there is an ACL concern — "
        "see README's Platform support table."
    ),
)
def test_renew_preserves_file_permissions(tmp_path: Path) -> None:
    keys = tmp_path / "keys"
    _write_keypair(keys)
    mpath = keys / "manifest-agent1.json"
    mpath.write_text(json.dumps(_manifest(), indent=2))
    mpath.chmod(0o600)

    rm.renew(keys, ttl=604800.0, now=1000.0, dry_run=False)

    assert (mpath.stat().st_mode & 0o777) == 0o600


def test_renew_all_manifests(tmp_path: Path) -> None:
    keys = tmp_path / "keys"
    _write_keypair(keys)
    for i in (1, 2, 3):
        (keys / f"manifest-agent{i}.json").write_text(
            json.dumps(_manifest(actor=f"agent-{i}"), indent=2)
        )

    rc = rm.renew(keys, ttl=604800.0, now=1000.0, dry_run=False)

    assert rc == 0
    for i in (1, 2, 3):
        doc = json.loads((keys / f"manifest-agent{i}.json").read_text(encoding="utf-8"))
        assert doc["expires_at"] == 1000.0 + 604800.0
        assert doc["actor"] == f"agent-{i}"


def test_renew_missing_private_key_fails(tmp_path: Path) -> None:
    keys = tmp_path / "keys"
    keys.mkdir()
    (keys / "manifest-agent1.json").write_text(json.dumps(_manifest(), indent=2))
    # no operator.key.pem written
    assert rm.renew(keys, ttl=604800.0, now=1000.0) == 1


def test_renew_no_manifests_fails(tmp_path: Path) -> None:
    keys = tmp_path / "keys"
    _write_keypair(keys)
    assert rm.renew(keys, ttl=604800.0, now=1000.0) == 1


def test_renew_fails_closed_on_pubkey_mismatch(tmp_path: Path) -> None:
    """A pub key that does not match the signing key => verify fails => NOT written."""
    keys = tmp_path / "keys"
    _write_keypair(keys)
    # Overwrite the public key with one from a DIFFERENT keypair.
    other = Ed25519PrivateKey.generate()
    (keys / "operator.pub.pem").write_bytes(
        other.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    mpath = keys / "manifest-agent1.json"
    before = json.dumps(_manifest(), indent=2)
    mpath.write_text(before, encoding="utf-8")

    rc = rm.renew(keys, ttl=604800.0, now=1000.0, dry_run=False)

    assert rc == 1
    assert (
        mpath.read_text(encoding="utf-8") == before
    )  # fail-closed: original untouched
    assert not (keys / "archive").exists()


def test_main_dry_run_smoke(tmp_path: Path) -> None:
    """main() wires argparse -> renew; exercise the --keys-dir + --dry-run path."""
    keys = tmp_path / "keys"
    _write_keypair(keys)
    (keys / "manifest-agent1.json").write_text(json.dumps(_manifest(), indent=2))
    rc = rm.main(["--keys-dir", str(keys), "--dry-run"])
    assert rc == 0
