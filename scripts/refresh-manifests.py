#!/usr/bin/env python3
"""Operator CLI to renew (re-sign) the BST-SA L0 mission manifests in place.

Productizes the manual renewal the coach performed by hand on 2026-06-19 after
the 7-day-TTL manifests expired on Jun-18 and stalled the fenced loop
mid-mission (#269) — the L0 fence is correctly fail-closed, so the agents
could not write until the manifests were re-signed. OS-1's cron auto-refreshes
per-role *tokens* but not *manifests*; this makes manifest renewal one command
(#273) and the scheduled Jun-24 reminder turnkey.

Renewal preserves ``actor`` + ``capabilities`` VERBATIM (no broadening) and only
refreshes ``issued_at`` / ``expires_at`` / ``nonce`` / ``signature``. Each
re-signed manifest is verified against the operator PUBLIC key BEFORE the file
is written (fail-closed: a priv/pub mismatch would otherwise write a manifest
the L0 shim cannot verify, re-creating the very outage this closes). The old
file is archived to ``keys/archive/<stem>.<UTC-stamp>.json`` first.

This is a deliberate human re-authorization checkpoint -- NOT a cron. The
operator runs it; the scheduled Jun-24 reminder prompts it. Mirrors the
signing canonicalization in ``scripts/mint-manifest.py`` and the verifier in
``src/bst_coffee/l0/shim.py`` byte-for-byte.

Usage
-----
    python scripts/refresh-manifests.py             # renew all, 7-day TTL
    python scripts/refresh-manifests.py --ttl 86400 # 1-day TTL
    python scripts/refresh-manifests.py --dry-run   # show changes, write nothing
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone

UTC = timezone.utc  # datetime.UTC added in Python 3.11; alias for 3.10 compat
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_KEYS_DIR = REPO_ROOT / "keys"
DEFAULT_TTL = 604800.0  # 7 days, matching the L0 manifest convention
# Fields the renewal refreshes; everything else (actor, capabilities, and any
# future field) is carried over verbatim.
_VOLATILE = frozenset({"issued_at", "expires_at", "nonce", "signature"})


def _canonical(doc: dict) -> bytes:
    """Canonical signing payload: *doc* without its signature, sorted + compact.

    Byte-for-byte identical to the L0 shim verifier (``shim.py`` line ~345) and
    ``mint-manifest.py`` -- the signature MUST be computed over this exact form
    or the shim rejects the manifest.
    """
    body = {k: v for k, v in doc.items() if k != "signature"}
    return json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _resign(manifest: dict, key: Ed25519PrivateKey, *, ttl: float, now: float) -> dict:
    """Return a renewed copy of *manifest*.

    Pure (no I/O). ``actor`` + ``capabilities`` (and any non-volatile field) are
    kept verbatim; ``issued_at`` / ``expires_at`` / ``nonce`` are refreshed and a
    fresh ``signature`` is computed over the canonical body.
    """
    doc = {k: v for k, v in manifest.items() if k not in _VOLATILE}
    doc["issued_at"] = now
    doc["expires_at"] = now + ttl
    doc["nonce"] = os.urandom(16).hex()
    doc["signature"] = key.sign(_canonical(doc)).hex()
    return doc


def _load_private_key(path: Path) -> Ed25519PrivateKey:
    key = serialization.load_pem_private_key(path.read_bytes(), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise TypeError(f"{path} is not an Ed25519 private key")
    return key


def _load_public_key(path: Path) -> Ed25519PublicKey:
    key = serialization.load_pem_public_key(path.read_bytes())
    if not isinstance(key, Ed25519PublicKey):
        raise TypeError(f"{path} is not an Ed25519 public key")
    return key


def _verify(doc: dict, pubkey: Ed25519PublicKey) -> None:
    """Raise ``InvalidSignature`` if ``doc['signature']`` does not verify."""
    pubkey.verify(bytes.fromhex(doc["signature"]), _canonical(doc))


def _fmt(ts: object) -> str:
    if not isinstance(ts, (int, float)):
        return str(ts)
    return datetime.fromtimestamp(ts, UTC).strftime("%Y-%m-%d %H:%M UTC")


def renew(
    keys_dir: Path,
    *,
    ttl: float = DEFAULT_TTL,
    now: float | None = None,
    dry_run: bool = False,
) -> int:
    """Renew every ``keys_dir/manifest-agent*.json`` in place.

    Returns a process exit code: 0 on success, 1 if the operator key is missing,
    no manifests are found, or any manifest fails to read / verify.
    """
    now = time.time() if now is None else now
    priv_path = keys_dir / "operator.key.pem"
    pub_path = keys_dir / "operator.pub.pem"
    if not priv_path.exists():
        print(f"error: operator private key not found: {priv_path}", file=sys.stderr)
        return 1
    if not pub_path.exists():
        print(f"error: operator public key not found: {pub_path}", file=sys.stderr)
        return 1
    key = _load_private_key(priv_path)
    pubkey = _load_public_key(pub_path)

    manifests = sorted(keys_dir.glob("manifest-agent*.json"))
    if not manifests:
        print(f"error: no manifest-agent*.json found in {keys_dir}", file=sys.stderr)
        return 1

    stamp = datetime.fromtimestamp(now, UTC).strftime("%Y%m%d_%H%M%S")
    archive_dir = keys_dir / "archive"
    failed = False
    for path in manifests:
        try:
            manifest = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError) as exc:
            print(f"error: cannot read {path.name}: {exc}", file=sys.stderr)
            failed = True
            continue
        old_exp = manifest.get("expires_at")
        new_doc = _resign(manifest, key, ttl=ttl, now=now)
        # Fail-closed: verify the new signature against the operator public key
        # BEFORE touching the file. A priv/pub mismatch is caught here instead of
        # silently writing a manifest the L0 shim would later reject.
        try:
            _verify(new_doc, pubkey)
        except InvalidSignature:
            print(
                f"error: re-signed {path.name} failed verification "
                f"(operator.pub.pem does not match operator.key.pem?) -- NOT written",
                file=sys.stderr,
            )
            failed = True
            continue
        verb = "would renew" if dry_run else "renewed"
        print(
            f"{verb} {path.name}: {_fmt(old_exp)} -> {_fmt(new_doc['expires_at'])}"
            f"  (nonce {new_doc['nonce'][:8]}...)"
        )
        if dry_run:
            continue
        archive_dir.mkdir(parents=True, exist_ok=True)
        (archive_dir / f"{path.stem}.{stamp}.json").write_text(path.read_text())
        mode = path.stat().st_mode & 0o777
        path.write_text(json.dumps(new_doc, indent=2))
        os.chmod(path, mode)

    if failed:
        return 1
    if dry_run:
        print("dry-run: no files written.")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Renew (re-sign) the BST-SA L0 mission manifests in place."
    )
    p.add_argument(
        "--keys-dir",
        type=Path,
        default=DEFAULT_KEYS_DIR,
        metavar="DIR",
        help=f"Dir with manifest-agent*.json + operator keys (default: {DEFAULT_KEYS_DIR})",
    )
    p.add_argument(
        "--ttl",
        type=float,
        default=DEFAULT_TTL,
        metavar="SECS",
        help=f"New TTL in seconds (default {int(DEFAULT_TTL)} = 7 days)",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would change and the new expiry; write nothing",
    )
    args = p.parse_args(argv)
    return renew(args.keys_dir, ttl=args.ttl, dry_run=args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
