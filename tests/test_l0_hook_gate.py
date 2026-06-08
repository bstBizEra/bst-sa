"""Integration tests for M0-G1 PreToolUse hook gate (issue #58).

All three tests spawn the hook module as a real subprocess so the test
proves the guard actually runs end-to-end, not just that the library works.

The hook is invoked via ``uv run python -m bst_coffee.l0.hook_gate`` with
PreToolUse JSON piped to stdin.  Exit 0 → ALLOW, non-zero → block.
"""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

REPO_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _gen_keypair() -> tuple[Ed25519PrivateKey, Any]:
    priv = Ed25519PrivateKey.generate()
    return priv, priv.public_key()


def _write_pubkey(pub: Any, path: Path) -> None:
    path.write_bytes(
        pub.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )


def _write_manifest(
    *,
    priv: Ed25519PrivateKey,
    path: Path,
    capabilities: dict[str, list[str]],
    nonce: str = "nonce-hook-test",
    ttl: float = 3600.0,
) -> None:
    now = time.time()
    doc = {
        "actor": "operator",
        "issued_at": now,
        "expires_at": now + ttl,
        "nonce": nonce,
        "capabilities": capabilities,
    }
    payload = json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()
    doc["signature"] = priv.sign(payload).hex()
    path.write_text(json.dumps(doc))


def _run_hook(
    *,
    tool_name: str,
    tool_input: dict[str, Any],
    env: dict[str, str],
    nonce_log_path: Path,
) -> subprocess.CompletedProcess:
    """Spawn hook_gate as a subprocess with given env; return the result."""
    import os
    import shutil
    uv = shutil.which("uv") or "uv"
    payload = json.dumps({
        "hook_event_name": "PreToolUse",
        "tool_name": tool_name,
        "tool_input": tool_input,
    })
    full_env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": os.environ.get("HOME", ""),
        "BST_NONCE_LOG_PATH": str(nonce_log_path),
        **env,
    }
    return subprocess.run(
        [uv, "run", "python", "-m", "bst_coffee.l0.hook_gate"],
        input=payload,
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        env=full_env,
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_hook_allows_granted_tool_call(tmp_path: Path) -> None:
    """Valid manifest granting file_write on target → hook exits 0 (ALLOW).

    Proves the guard actually runs and passes a legitimate call through.
    """
    priv, pub = _gen_keypair()
    manifest_path = tmp_path / "manifest.json"
    pubkey_path = tmp_path / "operator.pub.pem"
    nonce_log = tmp_path / "nonce.json"

    _write_pubkey(pub, pubkey_path)
    target = "/opt/bst-sa/agents/1/src/bst_coffee/l0/shim.py"
    _write_manifest(
        priv=priv,
        path=manifest_path,
        capabilities={"file_write": [target]},
        nonce="nonce-allow",
    )

    result = _run_hook(
        tool_name="Edit",
        tool_input={"file_path": target, "old_string": "x", "new_string": "x"},
        env={
            "BST_MANIFEST_PATH": str(manifest_path),
            "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
        },
        nonce_log_path=nonce_log,
    )

    assert result.returncode == 0, f"expected exit 0; stderr={result.stderr!r}"


def test_hook_blocks_missing_manifest(tmp_path: Path) -> None:
    """No BST_MANIFEST_PATH set → shim returns HALT_HARD → hook exits 1.

    Proves the guard runs fail-closed when the manifest is absent.
    """
    nonce_log = tmp_path / "nonce.json"

    result = _run_hook(
        tool_name="Edit",
        tool_input={"file_path": "/opt/bst-sa/agents/1/src/safe.py"},
        env={},  # no manifest env vars
        nonce_log_path=nonce_log,
    )

    assert result.returncode != 0, "expected non-zero exit for missing manifest"
    assert "HALT_HARD" in result.stderr or "G2-R2" in result.stderr, (
        f"expected HALT_HARD in stderr; got {result.stderr!r}"
    )


def test_hook_blocks_denied_target(tmp_path: Path) -> None:
    """Manifest grants file_write on /safe/path; call targets /etc/passwd → DENY → exit 1.

    Proves the guard enforces the capability grant boundary.
    """
    priv, pub = _gen_keypair()
    manifest_path = tmp_path / "manifest.json"
    pubkey_path = tmp_path / "operator.pub.pem"
    nonce_log = tmp_path / "nonce.json"

    _write_pubkey(pub, pubkey_path)
    _write_manifest(
        priv=priv,
        path=manifest_path,
        capabilities={"file_write": ["/opt/bst-sa/agents/1/src/safe.py"]},
        nonce="nonce-deny",
    )

    result = _run_hook(
        tool_name="Edit",
        tool_input={"file_path": "/etc/passwd", "old_string": "x", "new_string": "x"},
        env={
            "BST_MANIFEST_PATH": str(manifest_path),
            "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
        },
        nonce_log_path=nonce_log,
    )

    assert result.returncode != 0, "expected non-zero exit for denied target"
    assert "DENY" in result.stderr or "capability" in result.stderr.lower(), (
        f"expected DENY in stderr; got {result.stderr!r}"
    )


# ---------------------------------------------------------------------------
# Scope guard
# ---------------------------------------------------------------------------


def test_no_unrelated_modifications() -> None:
    """Diff vs origin/main touches only the M0-G1 deliverable files."""
    result = subprocess.run(
        ["git", "diff", "--name-only", "origin/main", "HEAD"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        check=False,
    )
    if result.returncode != 0:
        pytest.fail("git diff against origin/main unavailable — add fetch-depth: 0 to CI checkout")
    files = {line.strip() for line in result.stdout.splitlines() if line.strip()}
    expected = {
        "scripts/mint-manifest.py",
        "scripts/bst-pre-tool-use.sh",
        "src/bst_coffee/l0/hook_gate.py",
        ".claude/settings.json",
        "tests/test_l0_hook_gate.py",
        # shim.py extended to add SpentNonceLog.all_nonces() public accessor
        "src/bst_coffee/l0/shim.py",
        # Cumulative scope guard updates in adjacent test files
        "tests/test_l0_halt.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
    }
    if not files & expected:
        pytest.skip("not on the feat/l0-m0-g1-hook-wiring PR branch (expected files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
