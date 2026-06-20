#!/usr/bin/env python3
"""Human-invoked L0 manifest renewal — re-sign the fenced agents' mission manifests.

The L0 manifests (``keys/manifest-agent{1,2,3}.json``) carry a 7-day TTL; when they
expire the fence is (correctly) fail-closed and the agents can't write until renewed.
This productizes the manual re-sign the coach did on 2026-06-19 (#273), closing OS-1's
manifest gap (OS-1's cron refreshes tokens, not manifests).

**Human-invoked, NOT a cron.** A manifest is the operator's *signed re-authorization*;
renewing it is a deliberate checkpoint (the scheduled reminder prompts it), not an
unattended job.

Each manifest is re-signed **like-for-like**: ``actor`` and ``capabilities`` are copied
**verbatim** (never broadened — that would be a security regression); only
``issued_at`` / ``expires_at`` / ``nonce`` are refreshed. The new signature is
**verified before the file is written** (fail-closed: a bad signature never lands a
manifest that would lock the fence), the old file is archived, and permissions are
preserved.

The canonical signed payload is **byte-identical** to ``scripts/mint-manifest.py`` and to
``src/bst_coffee/l0/shim.py``'s verify reconstruction (it signs over every field except
``signature``), so a renewed manifest verifies under the live fence. The test suite pins
this with a round-trip through the real ``bst_coffee.l0.shim`` verifier.

Usage
-----
    uv run python scripts/refresh-manifests.py [--ttl SECS] [--dry-run] [--keys-dir DIR]

Reads the operator Ed25519 key from ``<keys-dir>/operator.key.pem`` (+ ``operator.pub.pem``
for verify-before-write); exits non-zero if the key is missing or any verify fails.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

DEFAULT_TTL = 604800.0  # 7 days, in seconds
MANIFEST_NAMES = (
    "manifest-agent1.json",
    "manifest-agent2.json",
    "manifest-agent3.json",
)


def _signed_payload(doc: dict) -> bytes:
    """The canonical signed payload — BYTE-IDENTICAL to mint-manifest.py + the shim.

    Exactly the five signed fields (everything the manifest carries except
    ``signature``), JSON-encoded with sorted keys + compact separators. The shim
    reconstructs the same bytes by popping ``signature`` and re-dumping, so a manifest
    signed here verifies under the live fence.
    """
    return json.dumps(
        {
            "actor": doc["actor"],
            "issued_at": doc["issued_at"],
            "expires_at": doc["expires_at"],
            "nonce": doc["nonce"],
            "capabilities": doc["capabilities"],
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def _resign(manifest: dict, key: Ed25519PrivateKey, *, ttl: float, now: float) -> dict:
    """Re-sign a manifest LIKE-FOR-LIKE — pure, the testable core.

    Keeps ``actor`` and ``capabilities`` verbatim (no broadening), refreshes
    ``issued_at`` (= ``now``) / ``expires_at`` (= ``now + ttl``) / ``nonce``, signs the
    canonical payload, and returns the new doc (with ``signature``).
    """
    doc: dict = {
        "actor": manifest["actor"],
        "issued_at": now,
        "expires_at": now + ttl,
        "nonce": os.urandom(16).hex(),
        "capabilities": manifest["capabilities"],
    }
    doc["signature"] = key.sign(_signed_payload(doc)).hex()
    return doc


def _utc(ts: float) -> str:
    """Human-readable UTC timestamp for printouts."""
    return datetime.fromtimestamp(ts, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _utc_stamp(ts: float) -> str:
    """Filesystem-safe UTC stamp (no colons) for archive filenames."""
    return datetime.fromtimestamp(ts, tz=UTC).strftime("%Y%m%dT%H%M%SZ")


def _load_operator_keys(keys_dir: Path) -> tuple[Ed25519PrivateKey, Ed25519PublicKey]:
    """Load the operator private + public Ed25519 keys; exit non-zero if missing/bad."""
    key_path = keys_dir / "operator.key.pem"
    pub_path = keys_dir / "operator.pub.pem"
    if not key_path.is_file():
        print(f"error: operator private key not found: {key_path}", file=sys.stderr)
        sys.exit(1)
    if not pub_path.is_file():
        print(f"error: operator public key not found: {pub_path}", file=sys.stderr)
        sys.exit(1)
    key = serialization.load_pem_private_key(key_path.read_bytes(), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        print(f"error: {key_path} is not an Ed25519 private key", file=sys.stderr)
        sys.exit(1)
    pub = serialization.load_pem_public_key(pub_path.read_bytes())
    if not isinstance(pub, Ed25519PublicKey):
        print(f"error: {pub_path} is not an Ed25519 public key", file=sys.stderr)
        sys.exit(1)
    return key, pub


def refresh_one(
    path: Path,
    key: Ed25519PrivateKey,
    pub: Ed25519PublicKey,
    *,
    ttl: float,
    now: float,
    dry_run: bool,
    archive_dir: Path,
) -> bool:
    """Re-sign one manifest with verify-before-write. Returns True on success.

    On a verify failure the file is **not** touched (fail-closed); the caller turns a
    False into a non-zero exit.
    """
    manifest = json.loads(path.read_text())
    old_expiry = float(manifest.get("expires_at", 0.0))
    new = _resign(manifest, key, ttl=ttl, now=now)

    # Verify-before-write (fail-closed): never land a manifest that won't verify.
    try:
        pub.verify(bytes.fromhex(new["signature"]), _signed_payload(new))
    except InvalidSignature:
        print(
            f"error: {path.name}: re-signed manifest failed verification — "
            "aborting this manifest, NOT writing",
            file=sys.stderr,
        )
        return False

    if dry_run:
        print(
            f"[dry-run] {path.name}: expires {_utc(old_expiry)} → {_utc(new['expires_at'])}"
            f"  nonce={new['nonce'][:8]}…  (no write)"
        )
        return True

    # Archive the old file (keys/archive/ is gitignored), then write the new one.
    archive_dir.mkdir(parents=True, exist_ok=True)
    archive_path = archive_dir / f"{path.stem}.{_utc_stamp(now)}.json"
    archive_path.write_text(path.read_text())

    mode = path.stat().st_mode & 0o777  # preserve the old file's permissions
    path.write_text(json.dumps(new, indent=2))
    os.chmod(path, mode)

    print(
        f"{path.name}: re-signed → expires {_utc(new['expires_at'])}"
        f"  (archived old → archive/{archive_path.name})"
    )
    return True


def refresh_all(
    keys_dir: Path,
    key: Ed25519PrivateKey,
    pub: Ed25519PublicKey,
    *,
    ttl: float,
    now: float,
    dry_run: bool,
) -> int:
    """Re-sign every manifest under ``keys_dir``; return the failure count."""
    archive_dir = keys_dir / "archive"
    failures = 0
    for name in MANIFEST_NAMES:
        path = keys_dir / name
        if not path.is_file():
            print(f"error: manifest not found: {path}", file=sys.stderr)
            failures += 1
            continue
        if not refresh_one(
            path, key, pub, ttl=ttl, now=now, dry_run=dry_run, archive_dir=archive_dir
        ):
            failures += 1
    return failures


def main() -> None:
    p = argparse.ArgumentParser(
        description="Re-sign the L0 mission manifests like-for-like (human-invoked)."
    )
    p.add_argument(
        "--ttl",
        type=float,
        default=DEFAULT_TTL,
        metavar="SECS",
        help="new manifest TTL in seconds (default 604800 = 7 days)",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="print the old→new expiry + new nonce per manifest, write nothing",
    )
    p.add_argument(
        "--keys-dir",
        type=Path,
        default=Path("keys"),
        metavar="DIR",
        help="directory holding operator.key.pem + manifest-agent*.json (default ./keys)",
    )
    args = p.parse_args()

    key, pub = _load_operator_keys(args.keys_dir)
    failures = refresh_all(
        args.keys_dir, key, pub, ttl=args.ttl, now=time.time(), dry_run=args.dry_run
    )
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
