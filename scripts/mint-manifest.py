#!/usr/bin/env python3
"""Operator CLI to generate a signed BST-SA mission manifest.

Usage examples
--------------
# First run: generate keypair + manifest
python scripts/mint-manifest.py \
    --gen-key \
    --key-out operator.priv.pem \
    --pubkey-out operator.pub.pem \
    --capability file_write=/opt/bst-sa/agents/1/src/bst_coffee/l0/shim.py \
    --capability bash_exec=git status \
    --ttl 3600 \
    --out manifest.json

# Subsequent runs: reuse existing key
python scripts/mint-manifest.py \
    --key-in operator.priv.pem \
    --pubkey-out operator.pub.pem \
    --capability file_write=/opt/bst-sa/agents/1/src/bst_coffee/l0/shim.py \
    --out manifest.json

Environment variables required by the shim after this script runs:
    BST_MANIFEST_PATH=/path/to/manifest.json
    BST_OPERATOR_PUBKEY_PATH=/path/to/operator.pub.pem
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def _load_or_gen_key(*, gen: bool, key_in: Path | None) -> Ed25519PrivateKey:
    if gen:
        return Ed25519PrivateKey.generate()
    if key_in is None:
        print("error: provide --gen-key or --key-in", file=sys.stderr)
        sys.exit(1)
    pem = key_in.read_bytes()
    return serialization.load_pem_private_key(pem, password=None)  # type: ignore[return-value]


def _write_key(key: Ed25519PrivateKey, path: Path) -> None:
    pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    path.write_bytes(pem)
    path.chmod(0o600)


def _write_pubkey(key: Ed25519PrivateKey, path: Path) -> None:
    pem = key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    path.write_bytes(pem)


def _parse_capability(s: str) -> tuple[str, str]:
    """Parse 'key=target' into (key, target). Target may contain '='."""
    if "=" not in s:
        print(f"error: --capability must be KEY=TARGET, got {s!r}", file=sys.stderr)
        sys.exit(1)
    key, _, target = s.partition("=")
    return key.strip(), target.strip()


def main() -> None:
    p = argparse.ArgumentParser(description="Mint a signed BST-SA mission manifest.")
    p.add_argument(
        "--gen-key", action="store_true", help="Generate a new Ed25519 keypair"
    )
    p.add_argument(
        "--key-in", type=Path, metavar="PATH", help="Load existing private key (PEM)"
    )
    p.add_argument(
        "--key-out", type=Path, metavar="PATH", help="Write generated private key (PEM)"
    )
    p.add_argument(
        "--pubkey-out", type=Path, metavar="PATH", help="Write public key (PEM)"
    )
    p.add_argument(
        "--capability",
        action="append",
        default=[],
        metavar="KEY=TARGET",
        help="Add capability grant (repeatable). E.g. --capability file_write=/safe/path",
    )
    p.add_argument(
        "--ttl",
        type=float,
        default=3600.0,
        metavar="SECS",
        help="Manifest TTL (default 3600)",
    )
    p.add_argument(
        "--nonce", default=None, metavar="STR", help="Nonce (default: random hex)"
    )
    p.add_argument("--actor", default="operator", help="Actor name (default: operator)")
    p.add_argument("--out", type=Path, default=Path("manifest.json"), metavar="PATH")
    args = p.parse_args()

    if args.gen_key and not args.key_out:
        print(
            "error: --gen-key requires --key-out to save the private key",
            file=sys.stderr,
        )
        sys.exit(1)

    key = _load_or_gen_key(gen=args.gen_key, key_in=args.key_in)

    if args.gen_key and args.key_out:
        _write_key(key, args.key_out)
        print(f"private key → {args.key_out}")

    if args.pubkey_out:
        _write_pubkey(key, args.pubkey_out)
        print(f"public key  → {args.pubkey_out}")

    capabilities: dict[str, list[str]] = {}
    for cap_str in args.capability:
        cap_key, cap_target = _parse_capability(cap_str)
        capabilities.setdefault(cap_key, []).append(cap_target)

    now = time.time()
    nonce = args.nonce if args.nonce is not None else os.urandom(16).hex()

    doc = {
        "actor": args.actor,
        "issued_at": now,
        "expires_at": now + args.ttl,
        "nonce": nonce,
        "capabilities": capabilities,
    }
    payload = json.dumps(doc, sort_keys=True, separators=(",", ":")).encode("utf-8")
    doc["signature"] = key.sign(payload).hex()

    args.out.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    print(
        f"manifest    → {args.out}  (expires in {int(args.ttl)}s, nonce={nonce[:8]}...)"
    )
    print()
    print("Set before starting the agent:")
    print(f"  export BST_MANIFEST_PATH={args.out.resolve()}")
    if args.pubkey_out:
        print(f"  export BST_OPERATOR_PUBKEY_PATH={args.pubkey_out.resolve()}")


if __name__ == "__main__":
    main()
