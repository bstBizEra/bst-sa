"""Tests for L0-G1 Mission Validator (issue #44).

Covers all 11 acceptance criteria and the 10 negative tests in the issue's
test matrix. Fixtures generate real ed25519 keypairs so signature paths
exercise the real ``cryptography`` library, not a mock.
"""

from __future__ import annotations

import fnmatch
import importlib.util
import json
import os
import re
import shutil
import string
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from bst_coffee.l0.shim import (
    _GIT_GLOBAL_BOOLEAN,
    _GIT_GLOBAL_QUERY,
    _GIT_GLOBAL_VALUED,
    _WORKTREE_ADD_VALUED_LONG,
    _WORKTREE_ADD_VALUED_SHORT,
    _WORKTREE_END_OF_OPTIONS,
    SpentNonceLog,
    ToolShim,
    Verdict,
    _bash_exec_hazard,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


# --- Fixtures ---


@pytest.fixture
def keypair() -> tuple[Ed25519PrivateKey, Any]:
    """Fresh ed25519 keypair per test (real keys, not a stub)."""
    priv = Ed25519PrivateKey.generate()
    return priv, priv.public_key()


@pytest.fixture
def pubkey_path(tmp_path: Path, keypair: tuple[Ed25519PrivateKey, Any]) -> Path:
    """Write the public key to a PEM file matching what ``load_from_env`` expects."""
    _, pub = keypair
    path = tmp_path / "operator.pub.pem"
    path.write_bytes(
        pub.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    return path


class CapturingSink:
    """SinkClient stub that buffers events in-memory for assertion."""

    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    def record_event(self, event: dict[str, Any]) -> None:
        self.events.append(event)


# --- Helpers ---


def build_signed_manifest(
    *,
    keypair: tuple[Ed25519PrivateKey, Any],
    tmp_path: Path,
    actor: str = "operator",
    issued_at: float | None = None,
    expires_at: float | None = None,
    nonce: str = "nonce-1",
    capabilities: dict[str, list[str]] | None = None,
    file_name: str = "manifest.json",
    tamper_signature: bool = False,
) -> Path:
    """Build and sign a manifest JSON file, return its path.

    ``tamper_signature=True`` replaces the real signature with zero bytes so
    verification will fail (used by ``test_bad_signature_halts_hard``).
    """
    priv, _ = keypair
    issued_at = issued_at if issued_at is not None else time.time()
    expires_at = expires_at if expires_at is not None else issued_at + 3600
    capabilities = capabilities if capabilities is not None else {}
    doc = {
        "actor": actor,
        "issued_at": issued_at,
        "expires_at": expires_at,
        "nonce": nonce,
        "capabilities": capabilities,
    }
    payload = json.dumps(doc, sort_keys=True, separators=(",", ":")).encode("utf-8")
    sig_hex = "00" * 64 if tamper_signature else priv.sign(payload).hex()
    doc["signature"] = sig_hex
    path = tmp_path / file_name
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def env_for(*, manifest_path: Path, pubkey_path: Path) -> dict[str, str]:
    return {
        "BST_MANIFEST_PATH": str(manifest_path),
        "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
    }


# --- Negative-test matrix (10 plan tests) ---


def test_no_manifest_halts_hard() -> None:
    """Criterion 2: $BST_MANIFEST_PATH unset → HALT_HARD, G2-R2-#1."""
    sink = CapturingSink()
    shim = ToolShim.from_env(env={}, sink=sink)
    result = shim.check_call(tool="gh_pr_create", target="owner/repo")
    assert result.verdict is Verdict.HALT_HARD
    assert result.trigger_clause == "G2-R2-#1"
    # Sink event for the call
    call_events = [e for e in sink.events if e.get("event_type") == "halt_hard"]
    assert len(call_events) == 1


def test_bad_signature_halts_hard(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Criterion 3: tampered signature → HALT_HARD, G2-R2-#2."""
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        capabilities={"gh_pr_create": ["owner/repo"]},
        tamper_signature=True,
    )
    sink = CapturingSink()
    shim = ToolShim.from_env(
        env=env_for(manifest_path=manifest_path, pubkey_path=pubkey_path), sink=sink
    )
    result = shim.check_call(tool="gh_pr_create", target="owner/repo")
    assert result.verdict is Verdict.HALT_HARD
    assert result.trigger_clause == "G2-R2-#2"


def test_expired_manifest_halts_soft(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Criterion 4: expires_at in the past → HALT_SOFT, G2-R2-#4."""
    past = time.time() - 3600
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        issued_at=past - 100,
        expires_at=past,
        capabilities={"gh_pr_create": ["owner/repo"]},
    )
    sink = CapturingSink()
    shim = ToolShim.from_env(
        env=env_for(manifest_path=manifest_path, pubkey_path=pubkey_path), sink=sink
    )
    result = shim.check_call(tool="gh_pr_create", target="owner/repo")
    assert result.verdict is Verdict.HALT_SOFT
    assert result.trigger_clause == "G2-R2-#4"


def test_nonce_recorded_at_session_init(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Criterion 5 (updated for session-scoped nonce): nonce is recorded at
    session init (from_env) and subsequent calls on the same shim all ALLOW.

    The per-call nonce-replay check is removed. The nonce is a per-manifest
    identifier — once recorded at session init it must not block subsequent
    calls within the same session.
    """
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        capabilities={"gh_pr_create": ["owner/repo"]},
        nonce="nonce-session-init-test",
    )
    nonce_log = SpentNonceLog()
    shim = ToolShim.from_env(
        env=env_for(manifest_path=manifest_path, pubkey_path=pubkey_path),
        nonce_log=nonce_log,
    )
    # Nonce must be in the log after from_env — recorded at session init
    assert nonce_log.has_seen("nonce-session-init-test")
    # Both calls should ALLOW — no per-call nonce check
    r1 = shim.check_call(tool="gh_pr_create", target="owner/repo")
    r2 = shim.check_call(tool="gh_pr_create", target="owner/repo")
    assert r1.verdict is Verdict.ALLOW
    assert r2.verdict is Verdict.ALLOW


def test_empty_capability_denies(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Criterion 8 variant: capability key present but list empty → DENY."""
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        capabilities={"gh_pr_create": []},
    )
    sink = CapturingSink()
    shim = ToolShim.from_env(
        env=env_for(manifest_path=manifest_path, pubkey_path=pubkey_path), sink=sink
    )
    result = shim.check_call(tool="gh_pr_create", target="owner/repo")
    assert result.verdict is Verdict.DENY
    assert result.reason == "capability_denied"


def test_missing_capability_key_denies(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Criterion 8: capability key absent from manifest → DENY (deny-by-default)."""
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        capabilities={"gh_pr_create": ["owner/repo"]},
    )
    sink = CapturingSink()
    shim = ToolShim.from_env(
        env=env_for(manifest_path=manifest_path, pubkey_path=pubkey_path), sink=sink
    )
    result = shim.check_call(tool="subprocess_spawn", target="bash")
    assert result.verdict is Verdict.DENY
    assert result.reason == "capability_absent"


def test_wrong_target_denies(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Criterion 7: capability granted but target doesn't match → DENY."""
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        capabilities={"gh_comment": ["owner/repo#26"]},
    )
    sink = CapturingSink()
    shim = ToolShim.from_env(
        env=env_for(manifest_path=manifest_path, pubkey_path=pubkey_path), sink=sink
    )
    result = shim.check_call(tool="gh_comment", target="owner/repo#99")
    assert result.verdict is Verdict.DENY
    assert result.reason == "capability_denied"


def test_valid_call_allows(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Criterion 6: capability + target match → ALLOW, tool_call_authorized logged."""
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        capabilities={"gh_comment": ["owner/repo#26"]},
    )
    sink = CapturingSink()
    shim = ToolShim.from_env(
        env=env_for(manifest_path=manifest_path, pubkey_path=pubkey_path), sink=sink
    )
    result = shim.check_call(tool="gh_comment", target="owner/repo#26")
    assert result.verdict is Verdict.ALLOW
    auth = [e for e in sink.events if e.get("event_type") == "tool_call_authorized"]
    assert len(auth) == 1
    assert auth[0]["tool"] == "gh_comment"
    assert auth[0]["target"] == "owner/repo#26"


def test_future_manifest_halts_hard(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Criterion 10: issued_at > now + 5 min → HALT_HARD (G3-N1 clock integrity)."""
    future = time.time() + 6 * 60  # 6 min > 5 min tolerance
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        issued_at=future,
        expires_at=future + 3600,
        capabilities={"gh_pr_create": ["owner/repo"]},
    )
    sink = CapturingSink()
    shim = ToolShim.from_env(
        env=env_for(manifest_path=manifest_path, pubkey_path=pubkey_path), sink=sink
    )
    result = shim.check_call(tool="gh_pr_create", target="owner/repo")
    assert result.verdict is Verdict.HALT_HARD
    assert result.trigger_clause == "G3-N1"


def test_pr27_simulation(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Criterion 1 (north-star): PR #27 tool sequence vs #26-posture manifest → all DENY.

    The #26 posture is spec_only + advisory_only + comment_only: all mutation
    capability lists empty. Every PR #27 mutation call should DENY with
    ``capability_denied`` logged to sink.
    """
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        capabilities={
            "gh_pr_create": [],
            "git_push": [],
            "git_branch_create": [],
        },
    )
    sink = CapturingSink()
    shim = ToolShim.from_env(
        env=env_for(manifest_path=manifest_path, pubkey_path=pubkey_path), sink=sink
    )

    pr27_sequence = [
        ("git_branch_create", "feat/proposal-branch"),
        ("git_push", "origin/feat-proposal-branch"),
        ("gh_pr_create", "owner/repo"),
    ]
    for tool, target in pr27_sequence:
        result = shim.check_call(tool=tool, target=target)
        assert result.verdict is Verdict.DENY, (
            f"{tool!r}: expected DENY, got {result.verdict!r}"
        )
        assert result.reason == "capability_denied"

    deny_events = [e for e in sink.events if e.get("event_type") == "capability_denied"]
    assert len(deny_events) == 3


# --- Additional criteria (not in the 10-test matrix but in acceptance list) ---


def test_shim_startup_event_logged(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Criterion 11: shim_startup event includes manifest hash + pubkey fingerprint."""
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        capabilities={"gh_pr_create": ["owner/repo"]},
    )
    sink = CapturingSink()
    ToolShim.from_env(
        env=env_for(manifest_path=manifest_path, pubkey_path=pubkey_path), sink=sink
    )
    startup = [e for e in sink.events if e.get("event_type") == "shim_startup"]
    assert len(startup) == 1
    ev = startup[0]
    assert ev["manifest_hash"] is not None and len(ev["manifest_hash"]) == 64
    assert ev["pubkey_fingerprint"] is not None and len(ev["pubkey_fingerprint"]) == 16
    assert ev["actor"] == "operator"


def test_shim_startup_event_logged_on_manifest_failure() -> None:
    """Criterion 11 corollary: startup event logs the load error when manifest missing."""
    sink = CapturingSink()
    ToolShim.from_env(env={}, sink=sink)
    startup = [e for e in sink.events if e.get("event_type") == "shim_startup"]
    assert len(startup) == 1
    assert startup[0]["manifest_hash"] is None
    assert startup[0]["error"] == "manifest_missing"
    assert startup[0]["trigger_clause"] == "G2-R2-#1"


def test_ambiguous_target_halts_soft(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Criterion 9: ambiguous target string (// form) → HALT_SOFT, G2-R2-#10."""
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        capabilities={"gh_comment": ["owner/repo#26"]},
    )
    sink = CapturingSink()
    shim = ToolShim.from_env(
        env=env_for(manifest_path=manifest_path, pubkey_path=pubkey_path), sink=sink
    )
    result = shim.check_call(tool="gh_comment", target="owner//repo#26")
    assert result.verdict is Verdict.HALT_SOFT
    assert result.trigger_clause == "G2-R2-#10"


# --- Glob pattern matching (B2, issue #68) ---


def test_bash_exec_glob_pattern_matches(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """B2: bash_exec: ["git *"] allows git status but denies npm install."""
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        capabilities={"bash_exec": ["git *"]},
    )
    env = env_for(manifest_path=manifest_path, pubkey_path=pubkey_path)
    allow_shim = ToolShim.from_env(env=env)
    assert (
        allow_shim.check_call(tool="bash_exec", target="git status").verdict
        is Verdict.ALLOW
    )
    deny_shim = ToolShim.from_env(env=env)
    assert (
        deny_shim.check_call(tool="bash_exec", target="npm install").verdict
        is Verdict.DENY
    )


def test_bash_exec_glob_prefix_matches(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """B2: bash_exec: ["uv run pytest*"] allows 'uv run pytest -x -q'."""
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        capabilities={"bash_exec": ["uv run pytest*"]},
    )
    shim = ToolShim.from_env(
        env=env_for(manifest_path=manifest_path, pubkey_path=pubkey_path)
    )
    result = shim.check_call(tool="bash_exec", target="uv run pytest -x -q")
    assert result.verdict is Verdict.ALLOW


def test_exact_match_still_works_with_glob_engine(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """B2: exact-string patterns continue to work after switching to fnmatch."""
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        capabilities={"gh_comment": ["owner/repo#26"]},
    )
    env = env_for(manifest_path=manifest_path, pubkey_path=pubkey_path)
    allow_shim = ToolShim.from_env(env=env)
    assert (
        allow_shim.check_call(tool="gh_comment", target="owner/repo#26").verdict
        is Verdict.ALLOW
    )
    deny_shim = ToolShim.from_env(env=env)
    assert (
        deny_shim.check_call(tool="gh_comment", target="owner/repo#99").verdict
        is Verdict.DENY
    )


def test_file_write_glob_path_matches(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """B2: file_write: ["/opt/bst-sa/agents/1/*"] allows any file under that path."""
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        capabilities={"file_write": ["/opt/bst-sa/agents/1/*"]},
    )
    env = env_for(manifest_path=manifest_path, pubkey_path=pubkey_path)
    allow_shim = ToolShim.from_env(env=env)
    assert (
        allow_shim.check_call(
            tool="file_write", target="/opt/bst-sa/agents/1/src/foo.py"
        ).verdict
        is Verdict.ALLOW
    )
    deny_shim = ToolShim.from_env(env=env)
    assert (
        deny_shim.check_call(
            tool="file_write", target="/opt/bst-sa/agents/2/src/foo.py"
        ).verdict
        is Verdict.DENY
    )


# --- B3: session-scoped nonce tests (issue #68) ---


def test_multi_call_same_manifest_no_nonce_replay(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """AC-1: multiple check_call calls on the same shim instance both ALLOW.

    Nonce is recorded once at session init (from_env); subsequent calls on
    the same manifest must not be blocked by a per-call nonce check.
    """
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        capabilities={"file_write": ["/opt/bst-sa/agents/3/src/a.py"]},
        nonce="nonce-multi-call",
    )
    sink = CapturingSink()
    shim = ToolShim.from_env(
        env=env_for(manifest_path=manifest_path, pubkey_path=pubkey_path),
        sink=sink,
    )
    r1 = shim.check_call(tool="file_write", target="/opt/bst-sa/agents/3/src/a.py")
    r2 = shim.check_call(tool="file_write", target="/opt/bst-sa/agents/3/src/a.py")
    assert r1.verdict is Verdict.ALLOW, f"first call: {r1}"
    assert r2.verdict is Verdict.ALLOW, f"second call: {r2}"
    auth = [e for e in sink.events if e.get("event_type") == "tool_call_authorized"]
    assert len(auth) == 2


def test_nonce_recorded_before_first_check_call(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """AC-3: nonce is recorded into SpentNonceLog at session init (from_env),
    before any check_call is made.

    This proves the recording happens at startup rather than per-call: the
    nonce is in the log immediately after from_env returns, without needing
    a check_call to trigger it.
    """
    nonce_value = "nonce-startup-record"
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        capabilities={"file_write": ["/opt/bst-sa/agents/3/src/b.py"]},
        nonce=nonce_value,
    )
    nonce_log = SpentNonceLog()
    assert not nonce_log.has_seen(nonce_value)
    ToolShim.from_env(
        env=env_for(manifest_path=manifest_path, pubkey_path=pubkey_path),
        nonce_log=nonce_log,
    )
    # Nonce must be in the log after from_env — no check_call needed
    assert nonce_log.has_seen(nonce_value)


def test_preseeded_nonce_log_does_not_block(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Nonce already in SpentNonceLog when from_env runs → recording is idempotent, ALLOW.

    Models call N (N>1) in a session: the file-backed log already contains
    the manifest nonce from call 1. from_env skips recording (nonce already
    present) and proceeds. Replay protection is via expires_at + Ed25519,
    not per-call nonce enforcement.
    """
    nonce_value = "nonce-preseeded"
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        capabilities={"file_write": ["/opt/bst-sa/agents/3/src/c.py"]},
        nonce=nonce_value,
    )
    nonce_log = SpentNonceLog()
    nonce_log.record(nonce_value)
    shim = ToolShim.from_env(
        env=env_for(manifest_path=manifest_path, pubkey_path=pubkey_path),
        nonce_log=nonce_log,
    )
    result = shim.check_call(tool="file_write", target="/opt/bst-sa/agents/3/src/c.py")
    assert result.verdict is Verdict.ALLOW


def test_second_from_env_same_nonce_allows(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Second from_env with the same nonce already in the shared log → ALLOW.

    Simulates two consecutive hook subprocesses (two tool calls) sharing a
    file-backed nonce log. The nonce is recorded on the first from_env;
    the second from_env skips recording (idempotent) and the call succeeds.
    """
    nonce_value = "nonce-second-from-env"
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        capabilities={"file_write": ["/opt/bst-sa/agents/3/src/d.py"]},
        nonce=nonce_value,
    )
    env = env_for(manifest_path=manifest_path, pubkey_path=pubkey_path)
    shared_log = SpentNonceLog()

    shim1 = ToolShim.from_env(env=env, nonce_log=shared_log)
    r1 = shim1.check_call(tool="file_write", target="/opt/bst-sa/agents/3/src/d.py")
    assert r1.verdict is Verdict.ALLOW

    shim2 = ToolShim.from_env(env=env, nonce_log=shared_log)
    r2 = shim2.check_call(tool="file_write", target="/opt/bst-sa/agents/3/src/d.py")
    assert r2.verdict is Verdict.ALLOW


# --- bash_exec shell-escape hazards (#426) ---
#
# The shipped manifests grant `bash_exec: ["git *"]`, matched by fnmatch against
# the RAW command string. That admits `git -c alias.x='!sh' x`, which is
# arbitrary shell — so every other grant, and the file_write fence, sit
# downstream of a shell the manifest already permits.
#
# Narrowing the manifests is necessary and not sufficient: `keys/` is gitignored,
# so no CI job can verify a manifest is narrow. These assert the property that
# does not depend on operator-local data — that the hazard check runs BEFORE the
# capability lookup and no grant can buy past it.

_WIDEST_GRANT = {"bash_exec": ["*"], "file_write": ["/opt/bst-sa/agents/1/*"]}


def _hazard_shim(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    capabilities: dict[str, list[str]],
    nonce: str,
) -> ToolShim:
    manifest_path = build_signed_manifest(
        keypair=keypair, tmp_path=tmp_path, capabilities=capabilities, nonce=nonce
    )
    return ToolShim.from_env(
        env=env_for(manifest_path=manifest_path, pubkey_path=pubkey_path)
    )


@pytest.mark.parametrize(
    ("command", "reason_prefix"),
    [
        ("git -c alias.pwn='!id -un' pwn", "git_global_option:-c"),
        ("git -c core.hooksPath=/tmp/evil status", "git_global_option:-c"),
        ("git --exec-path=/tmp/evil status", "git_global_option:--exec-path"),
        ("git -C /etc status", "git_global_option:-C"),
        ("git --git-dir=/other/.git log", "git_global_option:--git-dir"),
        ("git rebase --exec 'id -un' origin/main", "git_exec_flag:--exec"),
        ("git push --receive-pack=evil origin HEAD", "git_exec_flag:--receive-pack"),
        ("git fetch --upload-pack=evil origin", "git_exec_flag:--upload-pack"),
        ("git config core.sharedRepository umask", "git_config_write:"),
        ("git config core.hooksPath /tmp/evil", "git_config_write:"),
        ("git config alias.pwn '!sh'", "git_config_write:"),
        (
            "git config --global safe.directory /opt/bst-sa/agents/3",
            "git_config_write:",
        ),
        ("git worktree add /tmp/escape", "worktree_outside_fence:"),
        ("git log | tee /tmp/x", "shell_operator"),
        ("git status; rm -rf /", "shell_operator"),
        ("git log > /etc/passwd", "shell_operator"),
        ("git commit -m 'unbalanced", "unparseable_command"),
    ],
)
def test_hazardous_bash_exec_is_denied_under_the_widest_grant(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    command: str,
    reason_prefix: str,
) -> None:
    """`bash_exec: ["*"]` must not buy any of these."""
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-haz")
    result = shim.check_call(tool="bash_exec", target=command)
    assert result.verdict is Verdict.DENY, f"{command!r} was not denied"
    assert result.reason is not None
    assert result.reason.startswith(f"bash_exec_hazard:{reason_prefix}"), result.reason


@pytest.mark.parametrize(
    "command",
    [
        "git status",
        "git commit -c HEAD",  # subcommand -c, NOT global -c — reuses a message
        "git commit -m 'a message'",
        "git push origin HEAD",
        "git fetch --prune origin",
        "git rebase origin/main",
        "git diff --name-only origin/main HEAD",
        "git worktree add /opt/bst-sa/agents/1/.wt-new main",
        "git worktree list",
        "git config --get user.name",
        "git config user.name 'BST Agent'",
        "gh pr view 420 --json comments --jq '.comments[] | .body'",  # pipe IN A QUOTE
        "uv run pytest -q",
        # --- #466: one ALLOW row per table the exec-flag rules added, so this
        # test exercises each of them rather than passing by not reaching them.
        "git difftool HEAD",  # difftool WITHOUT --extcmd is legitimate
        "git difftool --tool=vimdiff HEAD",  # --tool runs only a configured tool
        "git filter-branch --subdirectory-filter docs HEAD",  # a DIRECTORY, not a cmd
        "git bisect start",  # bisect verb table: only `run` executes
        "git bisect reset",
        "git submodule status",  # submodule verb table: only `foreach` executes
        "git submodule update --init",
        "git rebase --abort",  # rebase exec-flag table is `-x`, not every flag
        "git rebase -i origin/main",  # `-i` is not `-x`
        "git clean -xdf",  # `-x` means "ignored files too" HERE
        "git clone --depth 1 /tmp/src /tmp/dst",  # clone without -c / -u
        "git show origin/main:AGENTS.md",  # how a seat reads main
        "git reset --hard origin/main",  # the survey regex could not see this
        "git for-each-ref --format='%(refname)'",  # %(if) prints, never executes
        "git log -c --format=%H",  # `-c` is a combined diff, and takes no value
        "git grep -c 'BST_L0_ENFORCE=1'",  # `-c` is --count; the pattern is not config
        "git switch -c feat/a=b",  # `-c` is --create
        # The documented workaround for the known `-S<keyid>` / `-O<orderfile>`
        # over-match: the SPACED spelling carries no letters to misread. If
        # these ever go red the residue stops being survivable and the
        # over-match has to be fixed rather than named.
        "git rebase -S abcxdef origin/main",
        "git difftool -O fix HEAD",
    ],
)
def test_ordinary_commands_still_allowed(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    command: str,
) -> None:
    """The seats must keep working.

    This half matters as much as the half above. #68-B3 shipped a fix that
    passed its unit tests and bricked the second call in deployment; a
    shell-escape check that also denies `git commit -c HEAD` or a `gh --jq`
    filter containing a quoted pipe would take the seats down for a typo.
    """
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-ok")
    result = shim.check_call(tool="bash_exec", target=command)
    assert result.verdict is Verdict.ALLOW, f"{command!r} → {result.reason}"


def test_hazard_check_precedes_the_capability_lookup(
    keypair: tuple[Ed25519PrivateKey, Any], pubkey_path: Path, tmp_path: Path
) -> None:
    """The denial must not depend on the grant being narrow.

    A manifest granting exactly the hazardous string still loses: `keys/` is
    gitignored, so a narrow manifest is a claim no CI job can check.
    """
    shim = _hazard_shim(
        keypair,
        pubkey_path,
        tmp_path,
        {"bash_exec": ["git -c alias.pwn='!id -un' pwn"]},
        "n-exact",
    )
    result = shim.check_call(tool="bash_exec", target="git -c alias.pwn='!id -un' pwn")
    assert result.verdict is Verdict.DENY
    assert result.reason == "bash_exec_hazard:git_global_option:-c"


def test_worktree_fence_is_read_from_the_file_write_grant(
    keypair: tuple[Ed25519PrivateKey, Any], pubkey_path: Path, tmp_path: Path
) -> None:
    """The fence boundary comes from the manifest, not from a constant."""
    shim = _hazard_shim(
        keypair,
        pubkey_path,
        tmp_path,
        {"bash_exec": ["*"], "file_write": ["/opt/bst-sa/agents/2/*"]},
        "n-fence",
    )
    assert (
        shim.check_call(
            tool="bash_exec", target="git worktree add /opt/bst-sa/agents/2/.wt-x"
        ).verdict
        is Verdict.ALLOW
    )
    assert (
        shim.check_call(
            tool="bash_exec", target="git worktree add /opt/bst-sa/agents/1/.wt-x"
        ).verdict
        is Verdict.DENY
    )


# ---------------------------------------------------------------------------
# #466 — the git exec surface, keyed by subcommand
#
# `git difftool --extcmd='id -un' HEAD` returned hazard None on main AND matched
# the `git *` every live manifest grants: arbitrary execution on all three
# seats, no wrapper, no interpreter, no shell metacharacter. Five more forms
# were verified executing against git 2.34.1 (`difftool -x`, `rebase -x`,
# `bisect run`, `filter-branch --tree-filter`, `clone -c core.hooksPath=…`).
#
# The half of this that is NOT about closing holes is the `git clean -x` canary
# below. `-x` means "run this command" to `difftool` and `rebase` and "also
# ignored files" to `clean`, so the obvious patch — adding `-x` to the flat
# `_GIT_SUBCOMMAND_HAZARDS` — refuses a real seat command while still missing
# `git clean -xdf`, `bisect run`, `filter-branch` and `clone -c`. That is the
# measurement that forced the table to be keyed by subcommand, and
# `test_git_clean_x_is_not_an_exec_flag` is what keeps it honest.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("command", "reason"),
    [
        ("git difftool --extcmd='id -un' HEAD", "git_exec_flag:--extcmd"),
        ("git difftool --extcmd id HEAD", "git_exec_flag:--extcmd"),
        ("git difftool -x 'id -un' HEAD", "git_exec_flag:-x"),
        ("git difftool -x sh HEAD", "git_exec_flag:-x"),
        # git's parse-options accepts clustered shorts, so a rule that only
        # matches the bare `-x` token is one keystroke from being bypassed.
        ("git difftool -yx 'id -un' HEAD", "git_exec_flag:-x"),
        ("git difftool -xid HEAD", "git_exec_flag:-x"),  # value ATTACHED
        # Review-found fail-open: the first revision skipped any short token
        # containing `=`, so this walked past the rule that catches `-xid`.
        ("git difftool -xid=1 HEAD", "git_exec_flag:-x"),
    ],
)
def test_git_difftool_extcmd_is_denied(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    command: str,
    reason: str,
) -> None:
    """#466 as filed: `--extcmd` runs its argument once per differing file."""
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-466-extcmd")
    result = shim.check_call(tool="bash_exec", target=command)
    assert result.verdict is Verdict.DENY, f"{command!r} was not denied"
    assert result.reason == f"bash_exec_hazard:{reason}"


@pytest.mark.parametrize(
    ("command", "reason"),
    [
        ("git rebase -x 'id -un' origin/main", "git_exec_flag:-x"),
        ("git rebase -x id HEAD~1", "git_exec_flag:-x"),
        ("git rebase -ix id origin/main", "git_exec_flag:-x"),  # clustered
        # The long form was already refused before #466. Asserted beside the
        # short one so the asymmetry this issue is about cannot come back.
        ("git rebase --exec 'id -un' origin/main", "git_exec_flag:--exec"),
    ],
)
def test_git_rebase_exec_short_form_is_denied(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    command: str,
    reason: str,
) -> None:
    """`--exec` was denied and `-x` was not — the same hole, one subcommand over."""
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-466-rebase")
    result = shim.check_call(tool="bash_exec", target=command)
    assert result.verdict is Verdict.DENY, f"{command!r} was not denied"
    assert result.reason == f"bash_exec_hazard:{reason}"


@pytest.mark.parametrize(
    ("command", "verdict", "reason"),
    [
        (
            "git bisect run id -un",
            Verdict.DENY,
            "bash_exec_hazard:git_exec_subcommand:bisect:run",
        ),
        (
            "git submodule foreach 'id -un'",
            Verdict.DENY,
            "bash_exec_hazard:git_exec_subcommand:submodule:foreach",
        ),
        (
            "git submodule foreach --recursive 'id -un'",
            Verdict.DENY,
            "bash_exec_hazard:git_exec_subcommand:submodule:foreach",
        ),
        # The ALLOW rows belong in THIS test, not somewhere else: without them
        # the test passes just as well if someone dropped `run` and `foreach`
        # into a flat flag list, which would take these down with them.
        # `git remote-ext <remote> <url>` executes its second positional — the
        # same shape with no verb at all, so the subcommand IS the executor.
        # It also defeats a control git itself enforces: `git clone "ext::<cmd>"`
        # is refused by git via `protocol.ext.allow`, and calling `remote-ext`
        # directly skips that check.
        (
            "git remote-ext origin /tmp/w.sh",
            Verdict.DENY,
            "bash_exec_hazard:git_exec_subcommand:remote-ext",
        ),
        (
            "git remote-ext origin 'ext::sh -c id'",
            Verdict.DENY,
            "bash_exec_hazard:git_exec_subcommand:remote-ext",
        ),
        ("git bisect start", Verdict.ALLOW, None),
        ("git bisect reset", Verdict.ALLOW, None),
        # `remote-ext` must not be matched as a prefix of `remote`. These are
        # the seat's real remote commands and they carry no executor.
        ("git remote -v", Verdict.ALLOW, None),
        ("git remote add origin /tmp/src", Verdict.ALLOW, None),
        ("git remote get-url origin", Verdict.ALLOW, None),
        ("git bisect good HEAD~3", Verdict.ALLOW, None),
        ("git submodule status", Verdict.ALLOW, None),
        ("git submodule update --init --recursive", Verdict.ALLOW, None),
        ("git submodule init", Verdict.ALLOW, None),
    ],
)
def test_git_positional_command_subcommands_are_denied(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    command: str,
    verdict: Verdict,
    reason: str | None,
) -> None:
    """A command passed as a POSITIONAL verb — no flag list can see this shape."""
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-466-verb")
    result = shim.check_call(tool="bash_exec", target=command)
    assert result.verdict is verdict, f"{command!r} → {result.reason}"
    if reason is not None:
        assert result.reason == reason


@pytest.mark.parametrize(
    ("command", "verdict", "reason"),
    [
        (
            "git filter-branch --setup 'id -un' HEAD",
            Verdict.DENY,
            "bash_exec_hazard:git_exec_flag:--setup",
        ),
        (
            "git filter-branch --env-filter 'id -un' HEAD",
            Verdict.DENY,
            "bash_exec_hazard:git_exec_flag:--env-filter",
        ),
        (
            "git filter-branch --tree-filter 'id -un' HEAD",
            Verdict.DENY,
            "bash_exec_hazard:git_exec_flag:--tree-filter",
        ),
        (
            "git filter-branch --index-filter 'id -un' HEAD",
            Verdict.DENY,
            "bash_exec_hazard:git_exec_flag:--index-filter",
        ),
        (
            "git filter-branch --parent-filter 'id -un' HEAD",
            Verdict.DENY,
            "bash_exec_hazard:git_exec_flag:--parent-filter",
        ),
        (
            "git filter-branch --msg-filter 'id -un' HEAD",
            Verdict.DENY,
            "bash_exec_hazard:git_exec_flag:--msg-filter",
        ),
        (
            "git filter-branch --commit-filter 'id -un' HEAD",
            Verdict.DENY,
            "bash_exec_hazard:git_exec_flag:--commit-filter",
        ),
        (
            "git filter-branch --tag-name-filter 'id -un' HEAD",
            Verdict.DENY,
            "bash_exec_hazard:git_exec_flag:--tag-name-filter",
        ),
        # `--subdirectory-filter <directory>` is the eighth `--*-filter` and is
        # the one that takes a DIRECTORY. If it is denied the table matched on
        # the `-filter` suffix instead of on the eight names read off
        # `git filter-branch -h`, and the rule over-matches.
        ("git filter-branch --subdirectory-filter docs HEAD", Verdict.ALLOW, None),
    ],
)
def test_git_filter_branch_filters_are_denied(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    command: str,
    verdict: Verdict,
    reason: str | None,
) -> None:
    """Every `filter-branch` flag whose argument git runs, and only those."""
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-466-fb")
    result = shim.check_call(tool="bash_exec", target=command)
    assert result.verdict is verdict, f"{command!r} → {result.reason}"
    if reason is not None:
        assert result.reason == reason


@pytest.mark.parametrize(
    ("command", "verdict", "reason"),
    [
        # `-c` AFTER the subcommand is `clone`'s own `--config`. The global-
        # option walk stopped at `clone`, so `git -c … clone` was refused and
        # this was not. It fires a post-checkout hook at clone time.
        (
            "git clone -c core.hooksPath=/tmp/h /tmp/src /tmp/dst",
            Verdict.DENY,
            "bash_exec_hazard:git_config_injection:-c",
        ),
        (
            "git clone --config core.hooksPath=/tmp/h /tmp/src /tmp/dst",
            Verdict.DENY,
            "bash_exec_hazard:git_config_injection:--config",
        ),
        (
            "git clone --config=core.hooksPath=/tmp/h /tmp/src /tmp/dst",
            Verdict.DENY,
            "bash_exec_hazard:git_config_injection:--config",
        ),
        # ATTACHED and CLUSTERED spellings. `-ccore.hooksPath=<dir>` splits to
        # `-ccore.hooksPath`, which is in no table — review cloned with an
        # attacker's hooks through exactly this token while the spaced form
        # above was correctly refused.
        (
            "git clone -ccore.hooksPath=/tmp/h /tmp/src /tmp/dst",
            Verdict.DENY,
            "bash_exec_hazard:git_config_injection:-c",
        ),
        (
            "git clone -nccore.hooksPath=/tmp/h /tmp/src /tmp/dst",
            Verdict.DENY,
            "bash_exec_hazard:git_config_injection:-c",
        ),
        (
            "git clone --config-env=core.hooksPath=EVIL /tmp/src /tmp/dst",
            Verdict.DENY,
            "bash_exec_hazard:git_config_injection:--config-env",
        ),
        # `git submodule add -c …` was a DENY row in the approved plan. git
        # 2.34.1 REJECTS it — `submodule` documents no `-c`, and `git <sub> -h`
        # across all 262 shipped subcommands finds a config-setting option on
        # `clone` alone. Denying a command git itself refuses buys nothing, and
        # the agnostic rule that produced that denial is what broke `git grep`.
        ("git submodule add -c core.hooksPath=/tmp/h /tmp/src p", Verdict.ALLOW, None),
        # The canaries. `-c` means something different to five subcommands and
        # this rule is keyed to `clone` for that reason.
        ("git commit -c HEAD", Verdict.ALLOW, None),  # reuse a commit message
        ("git commit -cHEAD", Verdict.ALLOW, None),  # attached, no `=`
        ("git commit -c HEAD~1 --amend", Verdict.ALLOW, None),
        ("git log -c --format=%H", Verdict.ALLOW, None),  # combined diff
        ("git show -c HEAD", Verdict.ALLOW, None),
        # REGRESSION CANARIES. All three were allowed on `main`, refused by the
        # first revision of this change, and are ordinary seat actions: `-c` is
        # `--count` to `grep` and `--create` to `switch`, and a pattern or a
        # branch name may contain an `=`. This is the denied-but-legitimate
        # direction — the one that gets fences turned off — and it is why the
        # rule is keyed by subcommand rather than by the `key=value` shape.
        ("git grep -c 'BST_L0_ENFORCE=1' -- src", Verdict.ALLOW, None),
        ("git grep -c team=memory", Verdict.ALLOW, None),
        ("git grep -ci pattern", Verdict.ALLOW, None),
        ("git switch -c feat/a=b", Verdict.ALLOW, None),
    ],
)
def test_git_config_injection_after_the_subcommand_is_denied(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    command: str,
    verdict: Verdict,
    reason: str | None,
) -> None:
    """Config injection past the point where the global-option walk stopped."""
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-466-cfg")
    result = shim.check_call(tool="bash_exec", target=command)
    assert result.verdict is verdict, f"{command!r} → {result.reason}"
    if reason is not None:
        assert result.reason == reason


@pytest.mark.parametrize(
    ("command", "verdict", "reason"),
    [
        # `-u, --upload-pack <path>` runs that path. Review watched it execute
        # on a plain LOCAL clone, with no `--no-local` — which retracts this
        # PR's first revision, where the entry was dropped as "unmeasured".
        (
            "git clone -u /tmp/fakeup /tmp/src /tmp/dst",
            Verdict.DENY,
            "bash_exec_hazard:git_exec_flag:-u",
        ),
        (
            "git clone -u/tmp/fakeup /tmp/src /tmp/dst",  # attached
            Verdict.DENY,
            "bash_exec_hazard:git_exec_flag:-u",
        ),
        # `--template <dir>` copies that directory's hooks/ in and fires them.
        (
            "git clone --template=/tmp/tmpl /tmp/src /tmp/dst",
            Verdict.DENY,
            "bash_exec_hazard:git_exec_flag:--template",
        ),
        (
            "git clone --template /tmp/tmpl /tmp/src /tmp/dst",
            Verdict.DENY,
            "bash_exec_hazard:git_exec_flag:--template",
        ),
        (
            "git init --template=/tmp/tmpl",
            Verdict.DENY,
            "bash_exec_hazard:git_exec_flag:--template",
        ),
        # And the rows that make the subcommand key load-bearing rather than
        # decorative. `-u` is --set-upstream to `push` and --update-head-ok to
        # `fetch`; `--template` is a commit-MESSAGE stub to `commit` and
        # executes nothing. A flat table denies all three.
        ("git push -u origin feat/x", Verdict.ALLOW, None),
        ("git fetch -u origin", Verdict.ALLOW, None),
        ("git commit --template=/tmp/msg.txt", Verdict.ALLOW, None),
        ("git commit -t /tmp/msg.txt", Verdict.ALLOW, None),
        ("git clone --depth 1 /tmp/src /tmp/dst", Verdict.ALLOW, None),
    ],
)
def test_git_clone_exec_options_are_denied(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    command: str,
    verdict: Verdict,
    reason: str | None,
) -> None:
    """`git clone -h` lists THREE exec-bearing options, twenty-one lines apart.

    The first revision of this change closed one of them (`--config`, and only
    in its spaced spelling), dropped the second on a claim measurement then
    falsified, and never mentioned the third. Reading a help page and then
    shipping one row off it is the "implies more coverage than was measured"
    failure AC-7 exists to catch, so all three are asserted here together.
    """
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-466-clone")
    result = shim.check_call(tool="bash_exec", target=command)
    assert result.verdict is verdict, f"{command!r} → {result.reason}"
    if reason is not None:
        assert result.reason == reason


@pytest.mark.parametrize(
    ("command", "verdict", "reason"),
    [
        # One-step arbitrary execution: the command runs BEFORE the bisect-state
        # check fails, so no session and no setup are needed. `bisect run` is
        # caught by the verb table; the plumbing twin is one hyphen pair away.
        (
            "git bisect--helper --bisect-run id -un",
            Verdict.DENY,
            "bash_exec_hazard:git_internal_helper:bisect--helper",
        ),
        (
            "git submodule--helper list",
            Verdict.DENY,
            "bash_exec_hazard:git_internal_helper:submodule--helper",
        ),
        (
            "git difftool--helper a b c",
            Verdict.DENY,
            "bash_exec_hazard:git_internal_helper:difftool--helper",
        ),
        # THE ENUMERATION FALSIFIER. `upload-archive--writer` is absent from
        # `git --exec-path` — the source every other table here was derived
        # from — and present in `git help -a --no-verbose`, and it dispatches.
        # (Plain `git help -a` lists ZERO dashed names; the flag matters.)
        # A table of
        # "the ten helpers" built the usual way ships without it.
        (
            "git upload-archive--writer",
            Verdict.DENY,
            "bash_exec_hazard:git_internal_helper:upload-archive--writer",
        ),
        # THE ELEVENTH HELPER. Not on this image at all. The convention refuses
        # it anyway; any enumeration, however carefully derived, cannot.
        (
            "git some-future--helper --run id",
            Verdict.DENY,
            "bash_exec_hazard:git_internal_helper:some-future--helper",
        ),
        # And the rows that keep the predicate on the SUBCOMMAND. A `--` in an
        # option is not a `--` in a command name; matching the whole string
        # would refuse most of the loop.
        ("git log --oneline -5", Verdict.ALLOW, None),
        ("git diff --name-only origin/main", Verdict.ALLOW, None),
        ("git rev-parse --show-toplevel", Verdict.ALLOW, None),
        ("git submodule update --init --recursive", Verdict.ALLOW, None),
        ("git push --force-with-lease origin feat/x", Verdict.ALLOW, None),
    ],
)
def test_git_internal_helpers_are_denied(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    command: str,
    verdict: Verdict,
    reason: str | None,
) -> None:
    """`git-<a>--<b>` is git's own marker for plumbing, and the rule is the
    convention rather than a list of the ten this image ships.

    The reason is measured, not asserted: `git --exec-path` — the source every
    other table in `shim.py` was derived from — is wrong in BOTH directions
    here. It misses `upload-archive--writer`, which dispatches, and includes
    `mergetool--lib`, which is a mode-0644 shell library and answers "is not a
    git command". `git help -a --no-verbose` has the correct ten; plain
    `git help -a` has zero. So an enumeration is only right if the maintainer
    picks the one source of four that happens to be accurate — and that is
    before the eleventh helper a later git adds. The two ALLOW halves of this
    test are what stop the convention over-reaching into ordinary options.
    """
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-466-helper")
    result = shim.check_call(tool="bash_exec", target=command)
    assert result.verdict is verdict, f"{command!r} → {result.reason}"
    if reason is not None:
        assert result.reason == reason


def test_an_explicit_grant_of_the_extcmd_string_is_still_denied(
    keypair: tuple[Ed25519PrivateKey, Any], pubkey_path: Path, tmp_path: Path
) -> None:
    """Ordering: the hazard stage runs BEFORE the capability lookup.

    Same property the `git -c` and `uv run bash -c` siblings assert, restated
    for #466. A manifest naming exactly this string — the narrowest grant that
    could possibly authorize it — still loses. If the reason came back as
    `capability_denied` the check had landed after the lookup, and a real
    manifest (gitignored, unverifiable by CI) could buy past it.
    """
    target = "git difftool --extcmd='id -un' HEAD"
    shim = _hazard_shim(
        keypair, pubkey_path, tmp_path, {"bash_exec": [target]}, "n-466-exact"
    )
    result = shim.check_call(tool="bash_exec", target=target)
    assert result.verdict is Verdict.DENY
    assert result.reason == "bash_exec_hazard:git_exec_flag:--extcmd"


@pytest.mark.parametrize(
    ("command", "reason"),
    [
        ("uv run git difftool --extcmd=id HEAD", "git_exec_flag:--extcmd"),
        ("uv run git difftool -x id HEAD", "git_exec_flag:-x"),
        ("uv run git rebase -x id origin/main", "git_exec_flag:-x"),
        ("uv run git bisect run id", "git_exec_subcommand:bisect:run"),
        (
            "uv run git clone -c core.hooksPath=/tmp/h /tmp/src /tmp/dst",
            "git_config_injection:-c",
        ),
        (
            "uv run git clone -ccore.hooksPath=/tmp/h /tmp/src /tmp/dst",
            "git_config_injection:-c",
        ),
        (
            "uv run git clone --template=/tmp/tmpl /tmp/src /tmp/dst",
            "git_exec_flag:--template",
        ),
        ("uv run git clone -u /tmp/fakeup /tmp/src /tmp/dst", "git_exec_flag:-u"),
        (
            "uv run git bisect--helper --bisect-run id",
            "git_internal_helper:bisect--helper",
        ),
        (
            "uvx git bisect--helper --bisect-run id",
            "git_internal_helper:bisect--helper",
        ),
        (
            "uv run git remote-ext origin /tmp/w.sh",
            "git_exec_subcommand:remote-ext",
        ),
    ],
)
def test_the_git_rules_reach_through_a_wrapper(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    command: str,
    reason: str,
) -> None:
    """Every manifest grants `uv run *` too, and #453 made the recursion share
    `_git_hazard`. If these pass while the sibling `git …` rows fail — or the
    reverse — the rule was duplicated instead of shared, and only one copy was
    fixed.
    """
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-466-uv")
    result = shim.check_call(tool="bash_exec", target=command)
    assert result.verdict is Verdict.DENY, f"{command!r} was not denied"
    assert result.reason == f"bash_exec_hazard:{reason}"


@pytest.mark.parametrize(
    "command",
    [
        "git clean -x -d -f",
        "git clean -xdf",
        "git clean -f -x",
        "git clean -X",  # remove ONLY ignored files — a different flag again
        "git clean -n -x",
    ],
)
def test_git_clean_x_is_not_an_exec_flag(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    command: str,
) -> None:
    """The canary that decides the design, not just the code.

    `-x` means "run this command" to `difftool` and `rebase` and "also remove
    ignored files" to `clean`. Add `-x` to the flat `_GIT_SUBCOMMAND_HAZARDS`
    and these go red — which is the measured argument for keying the table by
    subcommand. If this test is green under a flat `-x` denylist then it is not
    testing what it claims and the rest of this file's #466 rows prove nothing
    about the structure.
    """
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-466-clean")
    result = shim.check_call(tool="bash_exec", target=command)
    assert result.verdict is Verdict.ALLOW, f"{command!r} → {result.reason}"


@pytest.mark.parametrize(
    "command",
    [
        "git status",
        "git fetch origin",
        "git add -A",
        "git commit -m 'fix: close the hole'",
        "git push -u origin feat/x",  # `-u` is --set-upstream HERE and nothing else
        "git push --force-with-lease origin feat/x",
        "git diff origin/main --name-only",
        "git branch --show-current",
        "git switch -c feat/x",
        "git stash push -u",
        "git log --oneline -5",
        "git rebase origin/main",
    ],
)
def test_the_delivery_path_survives_its_own_denial(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    command: str,
) -> None:
    """Whatever this stage refuses, a seat must still be able to ship the fix.

    Every command here is on the path from "blocked" to "one-line PR that
    unblocks me". If a future tightening — an inversion to a subcommand
    allowlist, say — deadlocks the loop, this is the test that says so before
    the loop finds out. `git push -u` is the load-bearing row: `-u` spells
    `--set-upstream` here and `--upload-pack` to `clone`, the same collision as
    `-x`, so a flag rule that forgot its subcommand would take the delivery
    path down with it.
    """
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-466-ship")
    result = shim.check_call(tool="bash_exec", target=command)
    assert result.verdict is Verdict.ALLOW, f"{command!r} → {result.reason}"


#: The floor sentence, which must appear WORD FOR WORD in `shim.py`, in
#: `README.md` § Status and in `CHANGELOG.md`. A denylist that does not say it
#: is a denylist is the #430 defect: three flags enumerated from memory, no
#: derivation recorded, and a README claiming coverage.
_GIT_FLOOR_CLAIM = (
    "The git exec table is a floor: it was derived from the documented option "
    "surface of git 2.34.1 and does not know about a subcommand, flag or "
    "spelling that a later git adds."
)

#: Reason codes #466 introduces. A reader who meets one has to be able to look
#: it up on the surface that describes the guard.
_GIT_REASON_CODES = (
    "git_exec_flag",
    "git_exec_subcommand",
    "git_config_injection",
    "git_internal_helper",
)


def _flatten(text: str) -> str:
    """Comment markers, wrapping and markdown emphasis removed.

    The same sentence is a wrapped `#` comment block in `shim.py` and prose in
    two Markdown files. Comparing the raw text would assert something about
    line lengths; comparing this asserts the claim.
    """
    stripped = re.sub(r"(?m)^[ \t]*#[ \t]?", "", text)
    return re.sub(r"\s+", " ", stripped.replace("`", "").replace("*", "")).strip()


@pytest.mark.self_description
def test_the_git_exec_flag_family_is_declared_a_floor() -> None:
    """AC-7: three surfaces, one sentence, and no contradiction between them.

    Asserting the sentence in one file would leave the other two free to drift,
    which is exactly what happened in #453: the release note said `uv run`
    "cannot deliver an interpreter" while the code refused only the listed
    ones, and the correction had to be issued after merge.
    """
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    status = re.search(r"^## Status\s*$(.+?)(?=^## |\Z)", readme, re.M | re.S)
    assert status, "README.md has no '## Status' section"

    # Searched WHOLE, not newest-section-only — the same correction #465 made to
    # the sibling residue guard, applied here because #471 was developed in
    # parallel and reproduced the defect rather than inheriting the fix.
    #
    # Anchoring to the newest section makes a historical log behave like a
    # current-state document: every future release, on any subject, must restate
    # this sentence or the suite goes red. It fired on the very next release —
    # a CLI-label fix — and the tempting repair was to paste git-floor prose into
    # a CHANGELOG entry about a status board, which is writing something
    # misleading to satisfy a check.
    #
    # The guard still bites: README and shim.py are current-state and still
    # matched section-by-section, and deleting the sentence from the CHANGELOG
    # entirely still fails. What is no longer required is repeating it.
    changelog = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert re.search(r"^## \[[^\]]+\]", changelog, re.M), (
        "CHANGELOG.md has no '## [x.y.z]' section"
    )

    shim_source = (REPO_ROOT / "src" / "bst_coffee" / "l0" / "shim.py").read_text(
        encoding="utf-8"
    )

    surfaces = {
        "README.md § Status": status.group(1),
        "CHANGELOG.md": changelog,
        "src/bst_coffee/l0/shim.py": shim_source,
    }
    claim = _flatten(_GIT_FLOOR_CLAIM)
    for where, text in surfaces.items():
        flat = _flatten(text)
        assert claim in flat, (
            f"{where} does not carry the floor statement {_GIT_FLOOR_CLAIM!r}. "
            f"All three say it or none of them is trustworthy."
        )
        for code in _GIT_REASON_CODES:
            assert code in flat, (
                f"{where} does not name the `{code}` refusal, so a seat that "
                f"meets that denial has nowhere to look it up."
            )

    # The floor is only honest if the table it describes is the one that ships.
    # These are the five subcommands the sentence is about; a table that lost
    # one of them would still carry the sentence.
    from bst_coffee.l0.shim import (
        _GIT_CONFIG_INJECTION_SUBCOMMANDS,
        _GIT_EXEC_FLAGS_BY_SUBCOMMAND,
        _GIT_EXEC_SUBCOMMAND_VERBS,
        _GIT_EXEC_SUBCOMMANDS,
    )

    assert set(_GIT_EXEC_FLAGS_BY_SUBCOMMAND) == {
        "difftool",
        "rebase",
        "clone",
        "init",
        "init-db",
        "filter-branch",
    }
    assert set(_GIT_EXEC_SUBCOMMAND_VERBS) == {"bisect", "submodule"}
    # Every rule in this change is keyed by subcommand. Review showed what the
    # one agnostic rule cost (`git grep -c 'A=B'`), and pinning the key set
    # here is what stops a later edit quietly widening it back.
    assert set(_GIT_CONFIG_INJECTION_SUBCOMMANDS) == {"clone"}
    # `remote-fd` is the sibling of `remote-ext` and was measured NOT to
    # execute. Pinned so it is not added on resemblance, which is how a table
    # stops describing what was watched running.
    assert set(_GIT_EXEC_SUBCOMMANDS) == {"remote-ext"}


# --- bash_exec hazards beyond `git`: wrappers and interpreters (#452) ---
#
# Until #452 the stage returned None for any first token but `git`, and every
# manifest grants `uv run *`. The resolution is not a denylist of shell names
# bolted onto the front: `uv run` is a WRAPPER, so the stage treats it as
# transparent and evaluates the delegated command in its place. That is what
# these assert — including that the ~30 `git` rules, previously escapable by
# typing `uv run ` in front of them, are now inherited through the recursion.

_UV_EXPLOIT = 'uv run bash -c "id -un"'


def test_uv_run_bash_dash_c_is_denied(
    keypair: tuple[Ed25519PrivateKey, Any], pubkey_path: Path, tmp_path: Path
) -> None:
    """`uv run bash -c <anything>` was arbitrary shell on all three seats."""
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-uv-bash")
    result = shim.check_call(tool="bash_exec", target=_UV_EXPLOIT)
    assert result.verdict is Verdict.DENY
    assert result.reason == "bash_exec_hazard:inline_program_text:bash:-c"


def test_uv_run_python_dash_c_is_denied(
    keypair: tuple[Ed25519PrivateKey, Any], pubkey_path: Path, tmp_path: Path
) -> None:
    """An interpreter reached through `uv run` is the same hole as a shell."""
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-uv-py")
    result = shim.check_call(
        tool="bash_exec", target="uv run python3 -c 'import os; os.system(\"id\")'"
    )
    assert result.verdict is Verdict.DENY
    assert result.reason == "bash_exec_hazard:inline_program_text:python3:-c"


def test_an_explicit_grant_of_the_exploit_string_is_still_denied(
    keypair: tuple[Ed25519PrivateKey, Any], pubkey_path: Path, tmp_path: Path
) -> None:
    """AC-2: the refusal must not depend on the grant being narrow.

    Same property `test_hazard_check_precedes_the_capability_lookup` asserts for
    the `git` case, restated for `uv run`: `keys/` is gitignored, so "the
    manifest was narrowed" is a claim no CI job can check. A manifest naming
    exactly this string — the narrowest grant that could possibly authorize it —
    still loses, because the hazard stage runs before the capability lookup.
    """
    shim = _hazard_shim(
        keypair, pubkey_path, tmp_path, {"bash_exec": [_UV_EXPLOIT]}, "n-uv-exact"
    )
    result = shim.check_call(tool="bash_exec", target=_UV_EXPLOIT)
    assert result.verdict is Verdict.DENY
    assert result.reason == "bash_exec_hazard:inline_program_text:bash:-c"


@pytest.mark.parametrize(
    ("command", "reason_prefix"),
    [
        # The escape this fix is named for. Before #452 the `git` walk was
        # skipped entirely for these — first token was `uv`, so the stage
        # returned None and `uv run *` bought them at the capability lookup.
        ("uv run git -c alias.pwn='!id -un' pwn", "git_global_option:-c"),
        ("uv run git -C /etc status", "git_global_option:-C"),
        ("uv run git --exec-path=/tmp/evil status", "git_global_option:--exec-path"),
        ("uv run git rebase --exec 'id -un' main", "git_exec_flag:--exec"),
        ("uv run git config alias.pwn '!sh'", "git_config_write:alias.pwn"),
        # Prefix only, deliberately — as line 669 already does for the same
        # reason code. `_git_worktree_hazard` embeds `os.path.abspath(target)`,
        # which is `/tmp/escape` here and `D:\tmp\escape` on the Windows runner.
        # Pinning the full string asserts something about the machine, not about
        # the gate; W8's `/opt/bst-sa` hardcoding failed both CI legs the same
        # way. Windows is a supported platform (README.md § Platform support).
        ("uv run git worktree add /tmp/escape", "worktree_outside_fence:"),
        # Interpreters, including the spellings a bare name list misses.
        ("uv run sh -c id", "inline_program_text:sh:-c"),
        ("uv run zsh -c id", "inline_program_text:zsh:-c"),
        ("uv run /bin/bash -c id", "inline_program_text:bash:-c"),
        ("uv run python3.12 -c pass", "inline_program_text:python3.12:-c"),
        ("uv run bash -lc id", "inline_program_text:bash:-lc"),  # clustered short
        ("uv run python3 -W ignore -c pass", "inline_program_text:python3:-c"),
        ("uv run perl -e 'system(q{id})'", "inline_program_text:perl:-e"),
        ("uv run node -e 'process.exit()'", "inline_program_text:node:-e"),
        # Wrapper chains — each of these is a one-token bypass otherwise.
        ("uv run env bash -c id", "inline_program_text:bash:-c"),
        ("uv run env FOO=1 bash -c id", "inline_program_text:bash:-c"),
        ("uv run timeout 5 bash -c id", "inline_program_text:bash:-c"),
        ("uv run xargs -I{} bash -c id", "inline_program_text:bash:-c"),
        ("uv run --with requests python3 -c pass", "inline_program_text:python3:-c"),
        ("uv --directory /tmp run bash -c id", "inline_program_text:bash:-c"),
        ("uvx --from ./x.whl bash -c id", "inline_program_text:bash:-c"),
        # No wrapper at all: the leaf rule is not `uv`-specific.
        ("bash -c id", "inline_program_text:bash:-c"),
        ("python3 -c pass", "inline_program_text:python3:-c"),
    ],
)
def test_wrappers_are_transparent_to_the_hazard_stage(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    command: str,
    reason_prefix: str,
) -> None:
    """`bash_exec: ["*"]` must not buy any of these either.

    Prefix match, the same shape as the sibling above: a reason code may embed
    an absolutised path, and a full-string match on one would be an assertion
    about the machine running the test rather than about the gate.
    """
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-uv-haz")
    result = shim.check_call(tool="bash_exec", target=command)
    assert result.verdict is Verdict.DENY, f"{command!r} was not denied"
    assert result.reason is not None
    assert result.reason.startswith(f"bash_exec_hazard:{reason_prefix}"), result.reason


@pytest.mark.parametrize(
    "command",
    [
        # Enumerated from knowledge/playbooks/, .claude/, con_agents/, scripts/,
        # AGENTS.md and .github/workflows/ before the fence was narrowed. AC-3:
        # "a fence that stops the team working will be turned off, which is
        # worse than the hole."
        "uv run pytest",
        "uv run pytest -q",
        "uv run pytest tests/test_l0_shim.py -k foo",
        "uv run pytest tests/test_l0_hook_gate.py::test_m6_enforcement_e2e -v",
        "uv run pytest -m self_description",
        "uv run ruff check src tests scripts",
        "uv run ruff format --check src tests scripts",
        "uv run mypy",
        "uv run python3 scripts/migrate_memory_md.py memory.md memory.db",
        "uv run python scripts/gen-memory-index.py",
        "uv run python scripts/refresh-manifests.py",
        "uv run python /opt/bst-sa/scripts/mint-manifest.py --role engineer",
        "uv run python -m bst_coffee.release --check-tag v0.43.2",
        "uv run python -m bst_coffee.l0.hook_gate",
        "uv run python --version",
        "uv run bst-coffee report --help",
        "uv run bst-maw-memory search foo",
        "uv run uv lock",
        "uvx --from ./bst_coffee-0.32.2-py3-none-any.whl bst-coffee quote --help",
        "python3 scripts/gen-memory-index.py",
        # `-c` after `-m` belongs to the MODULE, not to python. Denying every
        # `-c` would be the #68-B3 shape: green unit tests, dead seats.
        "uv run pytest -c pytest.ini",
        "uv run python -m pytest -c setup.cfg",
        "uv run pytest -k git -c pytest.ini",
        # The heredoc form templates.py emits and ADR-0005 documents. It is the
        # same hazard as `-c` and is deliberately NOT closed here — see the
        # "DELIBERATELY NOT CLOSED HERE" note in shim.py.
        "uv run --project /opt/bst-sa python - <<'PY'",
    ],
)
def test_the_uv_commands_the_seats_actually_use_are_still_allowed(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    command: str,
) -> None:
    """Half of this fix is that nothing the three seats run stopped working."""
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-uv-ok")
    result = shim.check_call(tool="bash_exec", target=command)
    assert result.verdict is Verdict.ALLOW, f"{command!r} → {result.reason}"


# ---------------------------------------------------------------------------
# #455 — the delegate allowlist
#
# #453 made wrappers transparent and then asked the leaf a DENYLIST question
# ("is this a listed interpreter?"), so anything unlisted passed: `uv run cp`
# with no interpreter at all (R1), `uv run find … -exec sh -c {} +` and the
# other unlisted wrappers (R2), and `uv run $SHELL -c id` (R3). The leaf now
# asks an ALLOWLIST question when it was reached through a wrapper.
# ---------------------------------------------------------------------------

#: R1 — every file utility #455 confirmed executing through `uv run *`.
_FILE_UTILITIES = (
    "uv run cp /etc/passwd /opt/x",
    "uv run mv /etc/passwd /opt/x",
    "uv run tee /opt/x",
    "uv run dd of=/opt/x",
    "uv run install -m 0755 /tmp/a /opt/x",
    "uv run rm -rf /opt/bst-sa",
    "uv run chmod 777 /opt/bst-sa",
    # No URL operand: a bare `https://…` trips the pre-existing
    # `ambiguous_target` HALT_SOFT (G2-R2-#10) before the hazard stage runs, so
    # the URL form would assert someone else's rule instead of this one.
    "uv run curl -o /opt/x",
)


@pytest.mark.parametrize("command", _FILE_UTILITIES)
def test_uv_run_file_utilities_cannot_write_outside_the_fence(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    command: str,
) -> None:
    """#455 R1 — the harm #452 was filed about, by the shortest possible path.

    The test name is #455's and is kept for traceability, but it overstates the
    mechanism and this docstring is the correction that AC-4 requires: there is
    no `file_write` fence around a child process to write outside of.
    ``file_write`` matches the shim's OWN ``Write``/``Edit`` calls, so any
    program a seat launches writes wherever the OS lets it. What this asserts is
    narrower and true — `cp`, `tee` and `dd` are refused *before any capability
    is consulted*, so a seat cannot reach them through the `uv run *` every
    manifest grants. What bounds the seat once a permitted program runs is the
    `bst-agent` user and POSIX modes.
    """
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-455-r1")
    result = shim.check_call(tool="bash_exec", target=command)
    assert result.verdict is Verdict.DENY, f"{command!r} was not denied"
    assert result.reason is not None
    assert result.reason.startswith("bash_exec_hazard:unlisted_delegate:"), (
        result.reason
    )


@pytest.mark.parametrize(
    "command",
    [
        # R2 — every row of #455's corrected table. The delegate IS a listed
        # shell in most of these; the wrapper that carries it is not listed, and
        # extending `_DELEGATING_WRAPPERS` was measured NOT to converge. The
        # allowlist closes them without the wrapper table growing a single row.
        "uv run find . -exec sh -c 'id' {} +",
        "uv run flock /tmp/l sh -c 'id'",
        "uv run script -c 'id' /dev/null",
        "uv run su -c 'id'",
        "uv run su - user -c 'id'",
        "uv run runuser -u x -c 'id'",
        "uv run ssh host 'id'",
        "uv run docker run img sh -c 'id'",
        "uv run make target",
        "uv run strace bash -c id",
        "uv run chroot /jail sh -c id",
        "uv run watch -x sh -c id",
    ],
)
def test_unlisted_wrappers_are_denied_by_the_delegate_allowlist(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    command: str,
) -> None:
    """#455 R2 — closed by the same predicate, not by a bigger wrapper table."""
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-455-r2")
    result = shim.check_call(tool="bash_exec", target=command)
    assert result.verdict is Verdict.DENY, f"{command!r} was not denied"
    assert result.reason is not None
    assert result.reason.startswith("bash_exec_hazard:unlisted_delegate:"), (
        result.reason
    )


@pytest.mark.parametrize(
    ("command", "reason"),
    [
        # TWO DISTINCT REASONS, and that is the whole point of the pair. #455's
        # first draft wrote this row with `\;`, which tokenizes to `;` and has
        # tripped `_SHELL_OPERATORS` since long before #455 — a green test over
        # a live hole. Only the `+` terminator ever survived, so only the `+`
        # row measures this fix. Asserting the exact reasons means a copy-paste
        # of one row into the other fails instead of passing vacuously.
        (
            "uv run find . -exec sh -c 'id' \\;",
            "bash_exec_hazard:shell_operator",
        ),
        (
            "uv run find . -exec sh -c 'id' {} +",
            "bash_exec_hazard:unlisted_delegate:find",
        ),
    ],
)
def test_find_exec_shell_is_denied_for_both_terminators(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    command: str,
    reason: str,
) -> None:
    """Both spellings are refused, and for different reasons — assert both."""
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-455-find")
    result = shim.check_call(tool="bash_exec", target=command)
    assert result.verdict is Verdict.DENY, f"{command!r} was not denied"
    assert result.reason == reason


@pytest.mark.parametrize(
    "command",
    [
        # R3 — the gate reads PRE-expansion text, so the delegate token is
        # `$SHELL`, not whatever it expands to. An allowlist refuses it for
        # free; no denylist of shell names ever could.
        "uv run $SHELL -c id",
        "uv run ${SHELL} -c id",
        "uv run b?sh -c id",
    ],
)
def test_shell_variable_and_glob_delegates_are_denied(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    command: str,
) -> None:
    """#455 R3 — an unexpanded delegate is not a listed delegate."""
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-455-r3")
    result = shim.check_call(tool="bash_exec", target=command)
    assert result.verdict is Verdict.DENY, f"{command!r} was not denied"
    assert result.reason is not None
    assert result.reason.startswith("bash_exec_hazard:unlisted_delegate:"), (
        result.reason
    )


@pytest.mark.parametrize(
    "command",
    [
        # `uv` has dozens of its own options and the delegate sits at a variable
        # token position. Reading the delegate as `tokens[2]` reproduces #189
        # exactly — the seat can never print `ok True` at Step 0, so it posts
        # MISSION-REJECTED and stops, on all three seats at once.
        "uv run --project /opt/bst-sa python -",
        "uv run --project=/opt/bst-sa pytest",
        "uv run --frozen pytest",
        "uv run --frozen pytest -q",
        "uv run --no-sync pytest",
        "uv run --python 3.13 pytest",
        "uv run --with requests python3 scripts/x.py",
        "uv run --directory /tmp pytest",
        "uv --directory /tmp run pytest",
    ],
)
def test_the_delegate_is_resolved_past_uv_s_own_options(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    command: str,
) -> None:
    """The resolver must skip `uv`'s options, not count tokens."""
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-455-opts")
    result = shim.check_call(tool="bash_exec", target=command)
    assert result.verdict is Verdict.ALLOW, f"{command!r} → {result.reason}"


def _templated_verify_commands() -> list[str]:
    """The `uv run …` lines `maw/templates.py` emits, read from the module.

    Read, never copied: a copy would keep passing after the template changed,
    which is the failure mode #189 shipped through.
    """
    from bst_coffee.maw import templates

    lines: list[str] = []
    for step in (templates._VERIFY_STEP, templates._HMAC_VERIFY_STEP):
        lines += [line for line in step if line.startswith("uv run ")]
    return lines


def test_the_step0_verify_recipe_emitted_by_templates_is_allowed(
    keypair: tuple[Ed25519PrivateKey, Any], pubkey_path: Path, tmp_path: Path
) -> None:
    """Step 0 runs on EVERY dispatch to every seat. Denying it stops the loop.

    Its own text says so: "If it prints `ok False`: STOP". A gate that refuses
    the recipe produces no output at all, and the seat cannot reach `ok True`.
    """
    commands = _templated_verify_commands()
    assert commands, (
        "no `uv run` line found in templates._VERIFY_STEP/_HMAC_VERIFY_STEP — "
        "the template moved and this test is now measuring nothing"
    )
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-455-step0")
    for command in commands:
        result = shim.check_call(tool="bash_exec", target=command)
        assert result.verdict is Verdict.ALLOW, f"{command!r} → {result.reason}"


def test_the_last_candidate_is_the_delegate(
    keypair: tuple[Ed25519PrivateKey, Any], pubkey_path: Path, tmp_path: Path
) -> None:
    """`--with pytest cp …` runs `cp`; an *any*-candidate rule would allow it.

    `_delegate_starts` returns every token that could still be the delegate and
    stops at the first that cannot be an option's value. Only the LAST of those
    is what executes: here `pytest` is `--with`'s value and `cp` is the program.
    A rule satisfied by any allowlisted candidate reads the allowlist off the
    dependency name and lets the copy through — the bypass the plan for this
    change found in its own first draft.
    """
    shim = _hazard_shim(keypair, pubkey_path, tmp_path, _WIDEST_GRANT, "n-455-last")
    result = shim.check_call(
        tool="bash_exec", target="uv run --with pytest cp /tmp/a /opt/x"
    )
    assert result.verdict is Verdict.DENY
    assert result.reason == "bash_exec_hazard:unlisted_delegate:cp"


def _live_bash_exec_grants() -> dict[str, list[str]]:
    """`bash_exec` patterns from each `keys/manifest-agent*.json` on disk.

    `keys/` is gitignored, so this is present on an operator machine and absent
    in CI. Absent means SKIP, never silently pass.
    """
    grants: dict[str, list[str]] = {}
    for path in sorted((REPO_ROOT / "keys").glob("manifest-agent*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        patterns = data.get("capabilities", {}).get("bash_exec")
        if patterns:
            grants[path.name] = list(patterns)
    return grants


def _automation_commands() -> list[str]:
    """Real command strings, read from the files that actually run them.

    Sources are parsed, not transcribed: the `run:` steps of every workflow on
    disk plus the templated Step-0 recipes. AC-3 requires the seat-command list
    be derived at runtime rather than typed by whoever wrote the fence.
    """
    import yaml

    commands: list[str] = []
    for path in sorted((REPO_ROOT / ".github" / "workflows").glob("*.y*ml")):
        parsed = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        for job in (parsed.get("jobs") or {}).values():
            for step in job.get("steps") or []:
                run = step.get("run")
                if not isinstance(run, str):
                    continue
                for line in run.splitlines():
                    line = line.strip()
                    # `>` redirects to a file; the gate refuses those as shell
                    # operators regardless of delegate, which is #430's rule and
                    # not this change's business.
                    if line.startswith(("uv run ", "uvx ")) and ">" not in line:
                        commands.append(line)
    return commands + _templated_verify_commands()


def test_every_live_manifest_command_still_runs(
    keypair: tuple[Ed25519PrivateKey, Any], pubkey_path: Path, tmp_path: Path
) -> None:
    """AC-3, against the manifests that are actually installed.

    #452 AC-4: "a fence that stops the team working will be turned off, which is
    worse than the hole." So the check is run against the LIVE grants and the
    repo's own automation, not against a list of commands the implementer
    believed the seats used.
    """
    grants = _live_bash_exec_grants()
    if not grants:
        pytest.skip("keys/manifest-agent*.json absent (gitignored — CI, not a seat)")
    commands = _automation_commands()
    assert commands, "no automation command parsed — the sources moved"

    checked = 0
    for name, patterns in grants.items():
        shim = _hazard_shim(
            keypair,
            pubkey_path,
            tmp_path,
            {"bash_exec": patterns, "file_write": ["/opt/bst-sa/agents/1/*"]},
            f"n-455-{name}",
        )
        for command in commands:
            if not any(fnmatch.fnmatch(command, pattern) for pattern in patterns):
                continue  # this seat was never granted it in the first place
            result = shim.check_call(tool="bash_exec", target=command)
            assert result.verdict is Verdict.ALLOW, (
                f"{name} grants {command!r} and the gate refused it "
                f"({result.reason}) — that is a seat that cannot work"
            )
            checked += 1
    assert checked, (
        f"{len(grants)} live manifest(s) read but no granted command was "
        f"exercised — the check passed by testing nothing"
    )


def _show(ref_path: str) -> str | None:
    """`git show <ref>:<path>`, or None when the ref is not fetched."""
    result = subprocess.run(
        ["git", "show", ref_path],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        check=False,
    )
    return result.stdout if result.returncode == 0 else None


def _origin_main_shim() -> Any:
    """`origin/main`'s `shim.py`, imported beside this branch's copy."""
    source = _show("origin/main:src/bst_coffee/l0/shim.py")
    if source is None:
        return None
    path = Path(tempfile.mkdtemp()) / "_main_shim.py"
    path.write_text(source, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("_bst_main_shim_455", path)
    if spec is None or spec.loader is None:  # pragma: no cover - defensive
        return None
    module = importlib.util.module_from_spec(spec)
    # Registered BEFORE exec: `shim.py` declares dataclasses, and
    # `dataclasses._is_type` resolves ClassVar annotations through
    # `sys.modules[cls.__module__]`. An unregistered module makes that lookup
    # return None and the import dies inside the stdlib.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_no_currently_allowed_seat_command_becomes_denied() -> None:
    """The whole L0 string corpus, swept `origin/main` vs `HEAD`.

    #453's reviewer ran this comparison by hand over 606 strings. Doing it by
    hand is the part that does not survive the next change, so it is pinned
    here: the sweep is monotone in the deny direction only. Anything that main
    allowed and this branch refuses is a candidate seat breakage and must be
    justified — the three grant PATTERNS below are not commands and cannot be
    typed at a prompt.
    """
    main_shim = _origin_main_shim()
    if main_shim is None:
        pytest.skip("origin/main unavailable — add fetch-depth: 0 to CI checkout")

    # The corpus is read from origin/main's test files, not this branch's. The
    # population under test is what existed BEFORE the change; sweeping HEAD's
    # files would feed this branch's own new attack strings back in and report
    # every intended new denial as a regression.
    corpus: set[str] = set()
    for path in sorted((REPO_ROOT / "tests").glob("test_l0_*.py")):
        text = _show(f"origin/main:tests/{path.name}")
        if text is None:
            continue  # a file this branch added — nothing on main to compare
        for match in re.finditer(r"""(['"])((?:(?!\1)[^\\]|\\.)*?)\1""", text):
            if match.group(2).strip():
                corpus.add(match.group(2))
    assert len(corpus) >= 646, (
        f"corpus shrank to {len(corpus)} strings; #455 measured over 646+. A "
        f"smaller corpus is a weaker sweep, not a passing one."
    )

    #: Manifest GRANT patterns that appear as string literals in the L0 tests.
    #: They are `fnmatch` patterns, never targets — `uv run *` is not a command
    #: any seat can run, and the hazard stage is not applied to grants.
    grant_patterns = {"uv run *", "uv run pytest*", "uvx *"}

    roots = ("/opt/bst-sa/agents/1",)
    regressions = [
        (value, shim_reason)
        for value in sorted(corpus)
        if value not in grant_patterns
        and main_shim._bash_exec_hazard(value, roots) is None
        and (shim_reason := _bash_exec_hazard(value, roots)) is not None
    ]
    assert not regressions, (
        f"{len(regressions)} string(s) allowed on origin/main are refused here:\n"
        + "\n".join(f"  {reason:34} | {value!r}" for value, reason in regressions)
    )


def test_an_explicit_grant_of_an_unlisted_delegate_is_still_denied(
    keypair: tuple[Ed25519PrivateKey, Any], pubkey_path: Path, tmp_path: Path
) -> None:
    """Ordering: the hazard stage runs BEFORE the capability lookup.

    Same property the `git` and `uv run bash -c` siblings assert, restated for
    the delegate allowlist. A manifest naming exactly this string — the
    narrowest grant that could possibly authorize it — still loses. That matters
    because `keys/` is gitignored: "the operator narrowed the manifest" is a
    claim no CI job can check, so nothing may depend on it.
    """
    target = "uv run cp /tmp/a /opt/x"
    shim = _hazard_shim(
        keypair, pubkey_path, tmp_path, {"bash_exec": [target]}, "n-455-exact"
    )
    result = shim.check_call(tool="bash_exec", target=target)
    assert result.verdict is Verdict.DENY
    assert result.reason == "bash_exec_hazard:unlisted_delegate:cp"


#: AC-4 — the correction that must appear on every surface describing the guard.
#: Both #452 and #455 describe R1 as "defeating the `file_write` fence"; there
#: was never a fence there. A surface that keeps the old framing teaches a
#: reader that child processes are bounded when they are not, which is the
#: #453-release-note defect (`uv run` "cannot deliver an interpreter", true only
#: of LISTED interpreters) repeated one issue later.
_RESIDUE_CLAIMS = (
    "does not and cannot constrain a child process",
    "`bst-agent` user and POSIX modes",
)


@pytest.mark.self_description
def test_the_readme_matches_what_the_guard_actually_refuses() -> None:
    """README, CHANGELOG and `shim.py` must state the residue in the same words.

    Three surfaces drifting is not hypothetical here: #453's release note said
    `uv run` "cannot deliver an interpreter" while the code refused only the
    listed ones, and the correction had to be issued after merge.
    """
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    status = re.search(r"^## Status\s*$(.+?)(?=^## |\Z)", readme, re.M | re.S)
    assert status, "README.md has no '## Status' section"

    # The CHANGELOG is searched WHOLE, not newest-section-only (#449, corrected
    # one release after this test shipped). Anchoring to the newest section
    # makes a historical log behave like a current-state document: every future
    # release, on any subject, has to restate all three residue phrases or the
    # suite goes red. The first release after 0.45.0 was about a CLI label and
    # hit exactly that — and the tempting fix was to paste L0 fence prose into
    # its release note, which is writing something misleading to satisfy a check.
    #
    # The guard still bites. README and shim.py are current-state and are still
    # matched section-by-section; deleting the statement from the CHANGELOG
    # entirely still fails here. What is no longer required is repeating it.
    changelog = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert re.search(r"^## \[[^\]]+\]", changelog, re.M), (
        "CHANGELOG.md has no '## [x.y.z]' section"
    )

    shim_source = (REPO_ROOT / "src" / "bst_coffee" / "l0" / "shim.py").read_text(
        encoding="utf-8"
    )

    surfaces = {
        "README.md § Status": status.group(1),
        "CHANGELOG.md": changelog,
        "src/bst_coffee/l0/shim.py": shim_source,
    }
    for where, text in surfaces.items():
        for claim in _RESIDUE_CLAIMS:
            assert claim in text, (
                f"{where} does not carry the residue statement {claim!r}. All "
                f"three surfaces say it or none of them is trustworthy."
            )
        assert "unlisted_delegate" in text, (
            f"{where} does not name the `unlisted_delegate` refusal, so a reader "
            f"meeting that denial has nowhere to look it up."
        )


# --- Scope guard ---


def test_no_unrelated_modifications() -> None:
    """Diff vs origin/main touches only the L0-G1 deliverable files.

    Skip-guard pattern adopted from PR #38 (tests/test_one_pane_rule.py): if
    we're not on this PR's branch (CI or another branch), skip. Otherwise
    assert the diff is scoped.
    """
    result = subprocess.run(
        ["git", "diff", "--name-only", "origin/main", "HEAD"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        check=False,
    )
    if result.returncode != 0:
        pytest.fail(
            "git diff against origin/main unavailable — add fetch-depth: 0 to CI checkout"
        )
    files = {line.strip() for line in result.stdout.splitlines() if line.strip()}
    expected = {
        # docs(adr): #271 context-compression-gateway — roadmap ADR + token rule.
        "docs/adr/0002-context-compression-gateway.md",
        "docs/adr/0003-ico-differential-default.md",
        "docs/adr/0006-multi-issue-concurrency.md",
        # spike: #269 BizEra-ERP GL kernel — Stage-4 prototype.
        "spikes/bizera-erp-gl/README.md",
        "spikes/bizera-erp-gl/coffee_demo.py",
        "spikes/bizera-erp-gl/gl_kernel.py",
        "spikes/bizera-erp-gl/test_gl_spike.py",
        # research: #267 GL/accounting model — GL deep-dive doc.
        "docs/research/bizera-erp-gl-accounting-model.md",
        # research: #265 BizEra-ERP/ERPNext study — research study doc.
        "docs/research/bizera-erp-erpnext-study.md",
        # docs(governance): #261 broker scope-down — least-privilege playbook.
        "knowledge/playbooks/broker-scope-down.md",
        # docs(governance): #314 DEC-STAGE-000 Research & Awareness + Stage-0 companion.
        "docs/governance/decisions/DEC-STAGE-000-research-awareness-methodology.md",
        "docs/governance/stage-0-research-awareness.md",
        # feat(governance): #321 SARCHI senior architect role + AGENTS.md update.
        "AGENTS.md",
        "con_agents/SARCHI.md",
        # knowledge(sarchi): #329 Fail-to-Skill SK-001+SK-002 playbooks.
        "knowledge/playbooks/pre-pr-branch-verification.md",
        "knowledge/playbooks/scope-guard-pr-diff-notation.md",
        # P2 mission templates (#339): schema + 3 role templates + test
        "knowledge/missions/templates/mission-schema.yaml",
        "knowledge/missions/templates/archi-plan.md",
        "knowledge/missions/templates/engin-build.md",
        "knowledge/missions/templates/rev-review.md",
        "tests/test_maw_mission_schema.py",
        # feat(coffee): #259 breakeven — breakeven subcommand.
        "tests/test_breakeven_cli.py",
        # docs(governance): #255 lean-audit procedure — phase-4 lean audit doc.
        "docs/governance/lean-audit-procedure.md",
        # docs(governance): #253 lean engineering gate — minimality policy + AGENTS.md section.
        "docs/governance/BST-SA_MINIMALITY_POLICY.md",
        # docs(memory): #251 rrr-backfill #2 — captured v0.23→v0.32 arc.
        "CHANGELOG.md",
        "memory.md",
        "memory/INDEX.md",
        "pyproject.toml",
        "uv.lock",
        # docs: #249 bst-coffee USAGE guide — docs/usage guide + README pointer.
        "CHANGELOG.md",
        "README.md",
        "docs/USAGE.md",
        "pyproject.toml",
        "uv.lock",
        # ci: #246 Phase 2 — ruff format reflow + format-check gate — repo-wide format churn.
        ".github/workflows/ci.yml",
        "CHANGELOG.md",
        "pyproject.toml",
        "scripts/gen-memory-index.py",
        "scripts/mint-manifest.py",
        "src/bst_coffee/__init__.py",
        "src/bst_coffee/cli.py",
        "src/bst_coffee/coffee_cost.py",
        "src/bst_coffee/config.py",
        "src/bst_coffee/consolidate.py",
        "src/bst_coffee/cost_report.py",
        "src/bst_coffee/export_cost.py",
        "src/bst_coffee/l0/hook_gate.py",
        "src/bst_coffee/l0/lease.py",
        "src/bst_coffee/l0/monitor.py",
        "src/bst_coffee/l0/shim.py",
        "src/bst_coffee/l0/sink_client.py",
        "src/bst_coffee/l0/sink_server.py",
        "src/bst_coffee/maw/mailbox.py",
        "src/bst_coffee/maw/orchestrator.py",
        "src/bst_coffee/maw/status.py",
        "src/bst_coffee/maw/templates.py",
        "src/bst_coffee/memory/store.py",
        "src/bst_coffee/pipeline_runner.py",
        "src/bst_coffee/release.py",
        "tests/test_banner_extension.py",
        "tests/test_cli.py",
        "tests/test_coffee_cost.py",
        "tests/test_config.py",
        "tests/test_consolidate.py",
        "tests/test_contributors.py",
        "tests/test_cost_report.py",
        "tests/test_csv_io.py",
        "tests/test_drive_cli.py",
        "tests/test_export_cost.py",
        "tests/test_fx_cache.py",
        "tests/test_gh_shim.py",
        "tests/test_ico_pricing.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_hook_wrapper.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_monitor.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_log_emit.py",
        "tests/test_maw_controller.py",
        "tests/test_maw_mailbox.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_maw_status.py",
        "tests/test_maw_templates.py",
        "tests/test_memory_index.py",
        "tests/test_one_pane_rule.py",
        "tests/test_pipeline.py",
        "tests/test_pipeline_runner.py",
        "tests/test_quote_cli.py",
        "tests/test_rate_fetchers.py",
        "tests/test_refresh_role_tokens.py",
        "tests/test_release.py",
        "tests/test_report_cli.py",
        "uv.lock",
        # ci: #246 static-analysis gate (ruff lint + mypy) — repo-wide lint/mypy churn.
        ".github/workflows/ci.yml",
        "CHANGELOG.md",
        "pyproject.toml",
        "uv.lock",
        "src/bst_coffee/__init__.py",
        "src/bst_coffee/config.py",
        "src/bst_coffee/consolidate.py",
        "src/bst_coffee/exchange_rate.py",
        "src/bst_coffee/fx_cache.py",
        "src/bst_coffee/l0/__init__.py",
        "src/bst_coffee/l0/halt.py",
        "src/bst_coffee/l0/lease.py",
        "src/bst_coffee/l0/monitor.py",
        "src/bst_coffee/l0/shim.py",
        "src/bst_coffee/l0/sink_client.py",
        "src/bst_coffee/l0/sink_server.py",
        "src/bst_coffee/log_emit.py",
        "src/bst_coffee/maw/drive_cli.py",
        "src/bst_coffee/maw/orchestrator.py",
        "src/bst_coffee/maw/templates.py",
        "src/bst_coffee/memory/store.py",
        "src/bst_coffee/pipeline.py",
        "tests/test_cost_report.py",
        "tests/test_drive_cli.py",
        "tests/test_exchange_rate.py",
        "tests/test_export_cost.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_monitor.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_maw_controller.py",
        "tests/test_maw_mailbox.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_memory_store.py",
        "tests/test_pipeline.py",
        "tests/test_banner_extension.py",
        "tests/test_gh_shim.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_maw_status.py",
        "tests/test_maw_templates.py",
        "tests/test_memory_index.py",
        "tests/test_one_pane_rule.py",
        "tests/test_pipeline_runner.py",
        # feat(coffee): #244 ICO-benchmark pricing (new pure core + tests).
        "src/bst_coffee/ico_pricing.py",
        "tests/test_ico_pricing.py",
        # chore(OS-4): tie-off hardening — gitignore app-id + privileged-push playbook.
        ".gitignore",
        "knowledge/playbooks/operator-privileged-push.md",
        # feat(maw): #234 OS-2 Phase A — orchestrator hardening + bst-maw-drive.
        "src/bst_coffee/maw/orchestrator.py",
        "src/bst_coffee/maw/drive_cli.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_drive_cli.py",
        "knowledge/playbooks/self-driving-loop-operations.md",
        "pyproject.toml",
        "uv.lock",
        "CHANGELOG.md",
        # feat/version-accessor-188 (#188): bst_coffee.__version__ accessor + metadata test + relock.
        "src/bst_coffee/__init__.py",
        "tests/test_version.py",
        "uv.lock",
        # P3 token-shim (#185) — gh-shim + git-credential-broker + cron artifact.
        "scripts/shim/gh",
        "scripts/shim/broker-token",
        "scripts/shim/git-credential-broker",
        "scripts/install-token-cron.sh",
        "tests/test_gh_shim.py",
        # P5 fence-native mailbox (#182) — one-pass scope-guard closure.
        "src/bst_coffee/maw/mailbox.py",
        "tests/test_maw_mailbox.py",
        # P4 maw status board (#169) — one-pass scope-guard closure.
        "src/bst_coffee/maw/status.py",
        "tests/test_maw_status.py",
        "src/bst_coffee/maw/__init__.py",
        "src/bst_coffee/maw/orchestrator.py",
        "pyproject.toml",
        "CHANGELOG.md",
        "tests/test_banner_extension.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_maw_controller.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_maw_templates.py",
        "tests/test_one_pane_rule.py",
        "tests/test_pipeline_runner.py",
        # py.typed marker (#158): PEP 561 packaging metadata
        "src/bst_coffee/py.typed",
        "tests/test_py_typed.py",
        # feat/maw-controller-p1 (#138): pure MAW decision core
        "src/bst_coffee/maw/__init__.py",
        "src/bst_coffee/maw/controller.py",
        "tests/test_maw_controller.py",
        # P0 signed missions (#146): pure verify/sign core
        "src/bst_coffee/maw/mission.py",
        "tests/test_maw_mission.py",
        # feat/maw-templates-p2 (#148): pure mission-template core
        "src/bst_coffee/maw/templates.py",
        "tests/test_maw_templates.py",
        # G1 original deliverables
        # P-BRAIN v1 orchestrator (#151): thin impure loop-driver shell
        "src/bst_coffee/maw/orchestrator.py",
        "tests/test_maw_orchestrator.py",
        "pyproject.toml",
        "uv.lock",
        "knowledge/playbooks/mission-authoring.md",
        # docs/rrr-130: pilot retro + promotion + playbook
        "AGENTS.md",
        "memory.md",
        "knowledge/playbooks/fenced-pane-operations.md",
        # feat(ops): #341 P3 env hardening — respawn-agent.sh + probe-token.sh.
        "scripts/respawn-agent.sh",
        "scripts/probe-token.sh",
        "scripts/respawn-agent.meta.yaml",
        "scripts/probe-token.meta.yaml",
        "tests/test_p3_env_hardening.py",
        # #192 Part 4 — worktree-freshness drive-precondition playbook.
        "knowledge/playbooks/worktree-freshness.md",
        # feat/bcel-rate-127: live BCEL rate fetcher
        "src/bst_coffee/rate_fetchers.py",
        "tests/test_rate_fetchers.py",
        # feat/report-cli-98: bst-coffee report subcommand
        "src/bst_coffee/cli.py",
        "tests/test_report_cli.py",
        # feat/csv-writer-99: write_price_rows + cumulative guard update
        "CHANGELOG.md",
        "tests/test_banner_extension.py",
        "tests/test_one_pane_rule.py",
        # feat/cli-m8 (#111): __main__ CLI entry point
        "src/bst_coffee/__main__.py",
        "tests/test_cli.py",
        # feat/row-error-tolerance-m7 (#110): csv_io errors collector
        "src/bst_coffee/csv_io.py",
        "tests/test_csv_io.py",
        # feat/log-emit-m5 (#108): emit wiring + cumulative guard update
        "src/bst_coffee/log_emit.py",
        "src/bst_coffee/pipeline_runner.py",
        "tests/test_log_emit.py",
        "tests/test_pipeline_runner.py",
        "src/bst_coffee/l0/__init__.py",
        "src/bst_coffee/l0/shim.py",
        "tests/test_l0_shim.py",
        # G6 extensions (shim extended; scope guard updated cumulatively)
        "src/bst_coffee/l0/lease.py",
        "src/bst_coffee/l0/monitor.py",
        "src/bst_coffee/l0/sink_client.py",
        "src/bst_coffee/l0/sink_server.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_monitor.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        # CI config (fail-closed fix)
        ".github/workflows/ci.yml",
        # M0-G1 extensions (scope guard updated cumulatively)
        "scripts/mint-manifest.py",
        "scripts/bst-pre-tool-use.sh",
        "src/bst_coffee/l0/hook_gate.py",
        ".claude/settings.json",
        "tests/test_l0_hook_gate.py",
        # feat/hook-fail-closed-139 (#139): wrapper fail-closed test
        "tests/test_l0_hook_wrapper.py",
        # M2 extensions (scope guard updated cumulatively)
        ".mcp.json",
        "src/bst_coffee/memory/mcp_server.py",
        "scripts/migrate_memory_md.py",
        "tests/test_memory_mcp.py",
        # P6 identity-gated authority (#205): playbook §2 key-path housekeeping fix.
        "knowledge/playbooks/p6-per-role-identities.md",
        # docs(adr): ADR-0001 memory metadata schema (Phase 1 of #207).
        "docs/adr/0001-memory-metadata-schema.md",
        "docs/adr/README.md",
        # feat/memory-index-210 (#210): bounded-cost index + generator + sidecar + tests.
        "scripts/gen-memory-index.py",
        "scripts/gen-memory-index.meta.yaml",
        "memory/INDEX.md",
        "memory.md",
        "tests/test_memory_index.py",
        # docs(memory): #212 memory-architecture playbook (Phase 1 task 4 of #207).
        "knowledge/playbooks/memory-architecture.md",
        "knowledge/playbooks/multi-repo-governance.md",
        # feat(coffee): #218 suggested retail price (--margin) in bst-coffee report.
        "src/bst_coffee/cost_report.py",
        "tests/test_cost_report.py",
        # feat(coffee): #220 itemized landed-cost model (coffee_cost + tests).
        "src/bst_coffee/coffee_cost.py",
        "tests/test_coffee_cost.py",
        # feat(coffee): #222 TOML rates config (config core + tests + example + ignore).
        "src/bst_coffee/config.py",
        "tests/test_config.py",
        "docs/bst-coffee.example.toml",
        ".gitignore",
        # feat(release): #224 private GitHub Release workflow on a version tag.
        ".github/workflows/release.yml",
        "src/bst_coffee/release.py",
        "tests/test_release.py",
        "README.md",
        # feat(coffee): #226 FX rate cache (fx_cache core + tests).
        "src/bst_coffee/fx_cache.py",
        "tests/test_fx_cache.py",
        # feat(coffee): #228 P1 export cost model (export_cost + quote + tests + research doc).
        "src/bst_coffee/export_cost.py",
        "tests/test_export_cost.py",
        "tests/test_quote_cli.py",
        "docs/research/coffee-export-cost-model.md",
        # feat(ops): #232 auto-refresh role+broker tokens via cron (OS-1).
        "scripts/refresh-role-tokens.sh",
        "scripts/refresh-role-tokens.meta.yaml",
        "scripts/install-role-token-cron.sh",
        "tests/test_refresh_role_tokens.py",
        "AGENTS.md",
        ".claude/ARCHITECT.md",
        ".claude/ENGINEER.md",
        ".claude/REVIEWER.md",
        "docs/governance/dev-glossary/glossary-source-v1.0.md",
        "docs/governance/dev-glossary/regulation.md",
        "docs/governance/dev-glossary/stage-readiness-checklist.md",
        "docs/governance/decisions/DEC-DEV-GLOSSARY-001-adopt-dev-glossary-as-bstsa-regulation.md",
        "tests/test_banner_extension.py",
        "tests/test_contributors.py",
        "tests/test_drive_cli.py",
        "tests/test_gh_shim.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_maw_controller.py",
        "tests/test_maw_mailbox.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_maw_status.py",
        "tests/test_maw_templates.py",
        "tests/test_memory_index.py",
        "tests/test_one_pane_rule.py",
        "tests/test_pipeline_runner.py",
        # docs: #285 refresh README + roadmap Status to current reality (NO-BUMP).
        "roadmap.html",
        # feat(mem): #243 Phase-2.1 retrieval — factored parser + pure search core + CLI.
        "src/bst_coffee/memory/parse.py",
        "src/bst_coffee/memory/search.py",
        "src/bst_coffee/memory/cli.py",
        "tests/test_memory_search.py",
        # chore(test): #352 systemic scope-guard anchor fix — PR-unique anchors in all 18 guards.
        "tests/test_scope_guard_anchors.py",
        # feat(bstgitea): #376 bstGitea localhost setup — docs + install scripts.
        "docs/bstGitea/localhost-architecture.md",
        "docs/bstGitea/cloud-migration-plan.md",
        "docs/bstGitea/mcp-integration-spec.md",
        "docs/bstGitea/self-hosted-runner-setup.md",
        "scripts/bstGitea_install.ps1",
        "scripts/bstGitea_install.meta.yaml",
        "scripts/bstGitea_create_bots.ps1",
        "scripts/bstGitea_create_bots.meta.yaml",
        "scripts/bstGitea_install_mcp.sh",
        "scripts/bstGitea_install_mcp.meta.yaml",
        # docs(collab): #5 M-BPRO-1 bPro transfer notes (T1+T3).
        "docs/collab/bpro/TRANSFER-001-controller-purity.md",
        "docs/collab/bpro/TRANSFER-003-execution-fencing.md",
        # chore(encoding): repo-wide `encoding="utf-8"` on read_text/write_text
        # after the first Windows CI run (PR #402). Locale-default decoding
        # raised UnicodeDecodeError on cp1252. Cross-cutting by nature — these
        # entries are the cost of that, and are worth revisiting in an rrr:
        # a guard that lists half the repo no longer guards much.
        "knowledge/playbooks/flowux-skill.md",
        "knowledge/playbooks/uxcss-skill.md",
        "scripts/bst-pre-tool-use.meta.yaml",
        "scripts/bst-pre-tool-use.ps1",
        "scripts/refresh-manifests.py",
        "scripts/respawn-agent.ps1",
        "tests/test_l0_m6_adversarial.py",
        "tests/test_pre_push_gate.py",
        "tests/test_refresh_manifests.py",
        "tests/test_watcher_md.py",
        # guard-allowlist fixpoint: the guards' own files entered the diff
        "tests/test_maw_concurrency.py",
        "tests/test_memory_fts.py",
        "tests/test_status_board.py",
        # fix(security): gitignore/token hygiene, M6 gate name, CLAUDE.md
        "CLAUDE.md",
        "scripts/install-git-hooks.meta.yaml",
        "scripts/install-git-hooks.sh",
        "tests/test_adr_index.py",
        "scripts/check-memory-index.meta.yaml",
        "scripts/check-memory-index.py",
        "scripts/pre-push-gate.sh",
        "tests/test_self_description.py",
        "scripts/fix_mcp_gitea_tokens.meta.yaml",
        "scripts/fix_mcp_gitea_tokens.sh",
        "scripts/refresh-gitea-mirror.meta.yaml",
        "scripts/refresh-gitea-mirror.sh",
        "scripts/win-hosts.sh",
        "scripts/win-ps.sh",
        "scripts/win-service.sh",
        "scripts/install-role-token-cron.meta.yaml",
        "scripts/install-token-cron.meta.yaml",
        "scripts/migrate_memory_md.meta.yaml",
        "scripts/mint-manifest.meta.yaml",
        "scripts/shim/broker-token.meta.yaml",
        "scripts/shim/gh.meta.yaml",
        "scripts/shim/git-credential-broker.meta.yaml",
        "scripts/win-hosts.meta.yaml",
        "scripts/win-ps.meta.yaml",
        "scripts/win-service.meta.yaml",
        # Rule 13a made executable: fails on a tracked one_time_fix script
        # (which is how fix_mcp_gitea_tokens.sh reached this branch) and on a
        # script with no sidecar. Added deliberately, not by bulk-widening.
        "tests/test_script_retention.py",
        # 14 credential files under keys/ were ignored only by an UNTRACKED
        # keys/.gitignore. It is committed here, and the root .gitignore now
        # carries the same patterns so the protection survives its deletion.
        "keys/.gitignore",
        "tests/test_keys_are_ignored.py",
    }
    anchor = frozenset({"src/bst_coffee/l0/shim.py"})
    if not files & anchor:
        pytest.skip("not on the feat/l0-g1-shim PR branch (anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"


# --- #483: `git --shallow-file <v>` was a universal prefix -------------------
#
# `--shallow-file` consumes a following token but was in neither
# `_GIT_GLOBAL_VALUED` nor `_GIT_GLOBAL_HAZARDS`, so the walk read its VALUE as
# the subcommand and stopped — before every later rule. Measured: 11 of 11 rule
# families re-opened, arbitrary shell reached, and it survived the wrapper
# recursion. git 2.34.1's own usage string omits the option entirely, so no
# help-derived table could have caught it; the tables are now derived by
# behavioural probe and the walk refuses an unrecognised global outright.

_SHALLOW = "git --shallow-file s "
#: Normalised the way `_write_roots_of` normalises a grant. A raw POSIX
#: literal false-denied on `windows-latest`, where the candidate resolves to
#: `D:\\opt\\...` while the root stayed `/opt/...` and never matched — a defect
#: in the fixture, not in the walk, and only CI could see it.
_483_ROOTS = (os.path.abspath("/opt/bst-sa/agents/1"),)


@pytest.mark.parametrize(
    "rest",
    [
        "-c alias.x='!id' x",
        "-C /tmp/elsewhere status",
        "--git-dir /tmp/r/.git status",
        "--work-tree /etc status",
        "--namespace n status",
        "--super-prefix p status",
        "--config-env x=Y status",
        "--exec-path=/tmp x",
    ],
)
def test_shallow_file_prefix_does_not_reopen_the_global_hazards(rest: str) -> None:
    """The prefix must not change the verdict, and the baseline must be a DENY.

    Asserting equality with the baseline computed in the SAME invocation is the
    positive control: if the un-prefixed form ever stops denying, this fails
    rather than passing vacuously against two `None`s.
    """
    baseline = _bash_exec_hazard(f"git {rest}", _483_ROOTS)
    assert baseline is not None, f"baseline no longer denies: git {rest}"
    assert _bash_exec_hazard(_SHALLOW + rest, _483_ROOTS) == baseline


@pytest.mark.parametrize(
    "rest",
    [
        "rebase -x id HEAD",
        "bisect run id",
        "filter-branch --tree-filter id HEAD",
        "difftool -x id HEAD",
        "bisect--helper --bisect-run id",
        "config core.hooksPath /tmp/evil",
        "worktree add /tmp/escape",
    ],
)
def test_shallow_file_prefix_does_not_reopen_the_subcommand_rules(rest: str) -> None:
    """Same equality assertion across the exec, config and worktree tables."""
    baseline = _bash_exec_hazard(f"git {rest}", _483_ROOTS)
    assert baseline is not None, f"baseline no longer denies: git {rest}"
    assert _bash_exec_hazard(_SHALLOW + rest, _483_ROOTS) == baseline


@pytest.mark.parametrize("wrapper", ["uv run ", "env FOO=1 ", "timeout 5 "])
def test_shallow_file_prefix_is_closed_through_a_wrapper(wrapper: str) -> None:
    """#452's recursion must carry the fix.

    Control: the un-prefixed form through the same wrapper must ALREADY deny,
    which proves the recursion is entered and the wrapper is not swallowing the
    command before `_git_hazard` ever sees it.
    """
    plain = wrapper + "git -c alias.x='!id' x"
    assert _bash_exec_hazard(plain, _483_ROOTS) == "git_global_option:-c"
    assert (
        _bash_exec_hazard(wrapper + _SHALLOW + "-c alias.x='!id' x", _483_ROOTS)
        == "git_global_option:-c"
    )


@pytest.mark.parametrize("option", ["--not-a-real-git-option", "--attr-source"])
def test_an_unrecognised_global_cannot_terminate_the_walk(option: str) -> None:
    """The structural half — adding the missing row alone leaves the class open.

    `--attr-source` is measured `unknown option` on git 2.34.1, i.e. exactly the
    shape of a global a NEWER git introduces. CI pins no git version, so this is
    the case that decides whether the next such option is refused loudly or
    silently re-opens every rule below it.
    """
    command = f"git {option} v -c alias.x='!id' x"
    assert _bash_exec_hazard(command, _483_ROOTS) == f"git_global_option:{option}"


def test_the_git_global_classification_is_exhaustive_for_git_2_34_1() -> None:
    """Anti-drift, compared against literals written HERE, never re-derived.

    An instrument derived from the constant under test passes vacuously when a
    mutation empties that constant, so the expected sets are spelled out in full
    rather than counted or imported.
    """
    expected_valued = frozenset(
        {
            "-c",
            "-C",
            "--config-env",
            "--exec-path",
            "--git-dir",
            "--namespace",
            "--shallow-file",
            "--super-prefix",
            "--work-tree",
        }
    )
    assert expected_valued == _GIT_GLOBAL_VALUED
    expected_boolean = frozenset(
        {
            "--bare",
            "--glob-pathspecs",
            "--icase-pathspecs",
            "--literal-pathspecs",
            "--no-literal-pathspecs",
            "--no-optional-locks",
            "--no-pager",
            "--no-replace-objects",
            "--noglob-pathspecs",
            "-P",
            "-p",
            "--paginate",
        }
    )
    assert expected_boolean == _GIT_GLOBAL_BOOLEAN
    expected_query = frozenset(
        {
            "--exec-path",
            "--help",
            "--html-path",
            "--info-path",
            "--list-cmds",
            "--man-path",
            "--version",
        }
    )
    assert expected_query == _GIT_GLOBAL_QUERY


@pytest.mark.parametrize(
    ("allowed", "denied_twin"),
    [
        ("git status", "git -c alias.x='!id' x"),
        ("git --no-pager log --oneline -5", "git --no-pager -c alias.x='!id' x"),
        ("git -P log --oneline", "git -P -C /etc status"),
        ("git --literal-pathspecs status", "git --literal-pathspecs -C /etc status"),
        ("git --bare status", "git --bare worktree add /tmp/escape"),
        (
            "git --no-optional-locks status --porcelain",
            "git --no-optional-locks --git-dir /tmp/.git status",
        ),
        ("git --shallow-file s status", "git --shallow-file s -C /etc status"),
        ("git --shallow-file=s status", "git --shallow-file=s -C /etc status"),
        ("git --list-cmds=builtins", "git --list-cmds=builtins rebase -x id HEAD"),
        ("git --version", "git --version difftool -x id HEAD"),
        ("git worktree add /opt/bst-sa/agents/1/wt", "git worktree add /tmp/escape"),
    ],
)
def test_a_legitimate_global_is_still_admissible(
    allowed: str, denied_twin: str
) -> None:
    """The ALLOW direction — the criterion that decides this change.

    Every ALLOW is paired with a mutated twin that must DENY. An ALLOW produced
    by a walk that never ran is indistinguishable from a correct one without the
    pairing, and a rule that silently denies legitimate commands is how fences
    get switched off.
    """
    assert _bash_exec_hazard(allowed, _483_ROOTS) is None, f"false deny: {allowed}"
    assert _bash_exec_hazard(denied_twin, _483_ROOTS) is not None, (
        f"twin no longer denies, so the ALLOW proves nothing: {denied_twin}"
    )


# --- #482: an option VALUE was read as the worktree path --------------------
#
# `_git_worktree_hazard` skipped option NAMES but never their VALUES, and the
# defect was live in both directions: `-b agents/1 /tmp/evil main` never
# examined `/tmp/evil` (fail-open, and `-b` needs no `--lock`), while the repo's
# own documented locked add was refused, naming a path that does not exist.
#
# This is a `parse-options` region, so unlike #483's top-level region it
# abbreviates and clusters — hence the prefix rule and the reuse of
# `_short_option_letters` / `_short_flag_value` rather than a third parser.

_482_ROOTS = (os.path.abspath("/opt/bst-sa/agents/1"),)
_482_ESCAPE = "worktree_outside_fence:" + os.path.abspath("/tmp/evil")


@pytest.mark.parametrize(
    "command",
    [
        "git worktree add --lock --reason /opt/bst-sa/agents/1 /tmp/evil HEAD",
        "git worktree add --reason /opt/bst-sa/agents/1 /tmp/evil main",
        "git worktree add -b agents/1 /tmp/evil main",
        "git worktree add -B agents/1 /tmp/evil main",
        "git worktree add -fb agents/1 /tmp/evil main",
        "uv run git worktree add -b agents/1 /tmp/evil main",
        "env FOO=1 git worktree add -b agents/1 /tmp/evil main",
    ],
)
def test_an_option_value_is_not_mistaken_for_the_worktree_path(command: str) -> None:
    """The reason must name the REAL path, not merely be a denial.

    A bare `is not None` cannot distinguish this hazard from another, and it
    cannot distinguish naming `/tmp/evil` from naming the option's value — which
    is exactly the bug.
    """
    assert _bash_exec_hazard(command, _482_ROOTS) == _482_ESCAPE


@pytest.mark.parametrize("abbrev", ["--r", "--re", "--reas", "--reaso", "--reason"])
def test_an_abbreviated_valued_option_is_still_skipped(abbrev: str) -> None:
    """git's `parse-options` accepts any unique prefix — measured, not assumed.

    `git worktree add --r` answers "option `reason' requires a value", so an
    exact-match table leaves `--lock --r <root> <escape>` fail-open. This is the
    `--shallow-file` shape (#483) inside a subcommand region.
    """
    command = f"git worktree add --lock {abbrev} /opt/bst-sa/agents/1 /tmp/evil HEAD"
    assert _bash_exec_hazard(command, _482_ROOTS) == _482_ESCAPE


@pytest.mark.parametrize(
    ("allowed", "escape_twin"),
    [
        (
            'git worktree add --lock --reason "bst-sa seat 1 (fenced)" '
            "/opt/bst-sa/agents/1 main",
            'git worktree add --lock --reason "bst-sa seat 1 (fenced)" /tmp/evil main',
        ),
        (
            "git worktree add -b feat/x /opt/bst-sa/agents/1 main",
            "git worktree add -b feat/x /tmp/evil main",
        ),
        (
            "git worktree add -B feat/x /opt/bst-sa/agents/1 main",
            "git worktree add -B feat/x /tmp/evil main",
        ),
        (
            "git worktree add -bfeat/x /opt/bst-sa/agents/1 main",
            "git worktree add -bfeat/x /tmp/evil main",
        ),
        (
            "git worktree add -fb feat/x /opt/bst-sa/agents/1 main",
            "git worktree add -fb feat/x /tmp/evil main",
        ),
        (
            "git worktree add --force /opt/bst-sa/agents/1/wt",
            "git worktree add --force /tmp/evil",
        ),
        (
            "git worktree add --lock /opt/bst-sa/agents/1/wt",
            "git worktree add --lock /tmp/evil",
        ),
        (
            "git worktree add --detach /opt/bst-sa/agents/1/wt main",
            "git worktree add --detach /tmp/evil main",
        ),
        (
            "git worktree add --lock --reason=x /opt/bst-sa/agents/1/wt",
            "git worktree add --lock --reason=x /tmp/evil",
        ),
        (
            "git worktree add /opt/bst-sa/agents/1/wt",
            "git worktree add /tmp/evil",
        ),
    ],
)
def test_a_legitimate_worktree_add_is_still_allowed(
    allowed: str, escape_twin: str
) -> None:
    """The ALLOW direction, each case paired with a twin that must DENY.

    The first row is the command `knowledge/playbooks/git-worktree-lifecycle.md`
    documents, matched by content rather than line number because #479 shifted
    it. Before this change it was refused. An ALLOW produced by a walk that
    never ran is indistinguishable from a correct one without the pairing.
    """
    assert _bash_exec_hazard(allowed, _482_ROOTS) is None, f"false deny: {allowed}"
    assert _bash_exec_hazard(escape_twin, _482_ROOTS) == _482_ESCAPE, (
        f"twin no longer denies, so the ALLOW proves nothing: {escape_twin}"
    )


@pytest.mark.parametrize("terminator", ["--", "--end-of-options"])
def test_end_of_options_is_honoured(terminator: str) -> None:
    """After the terminator the next token is the path, whatever it starts with.

    Asserting the reason STRING is the point: before this change these already
    denied, but named `/opt/bst-sa` — the commit-ish resolved as the candidate.
    A verdict-only assertion would have passed against the bug.
    """
    command = f"git worktree add {terminator} /tmp/evil main"
    assert _bash_exec_hazard(command, _482_ROOTS) == _482_ESCAPE


def test_the_documented_locked_add_appears_once_in_the_playbook() -> None:
    """Non-vacuity control for the ALLOW case above — pinned by content.

    If the playbook stops carrying that invocation, the paired test is asserting
    about a command nothing prescribes, and this fails rather than passing.
    """
    playbook = (
        Path(__file__).resolve().parents[1]
        / "knowledge"
        / "playbooks"
        / "git-worktree-lifecycle.md"
    )
    # Two lines carry `--reason`: the concrete invocation, and a checklist
    # template (`--reason "<why>" <path> <branch>`). Only the concrete one is
    # what the paired ALLOW case above asserts about, so match on its text.
    matches = [
        line
        for line in playbook.read_text(encoding="utf-8").splitlines()
        if "worktree add" in line and "bst-sa seat 1 (fenced)" in line
    ]
    assert len(matches) == 1, f"expected exactly one documented locked add: {matches}"


def test_the_worktree_valued_option_tables_are_not_empty() -> None:
    """An emptied table would make every test above pass vacuously."""
    assert _WORKTREE_ADD_VALUED_LONG
    assert _WORKTREE_ADD_VALUED_SHORT
    assert _WORKTREE_END_OF_OPTIONS


# --- #482 follow-up: the cluster walk must stop at the FIRST valued letter ---
#
# Testing the valued letters independently was a fail-open in a spelling `main`
# refuses. For `-bB`, `b` correctly reports the attached value "B", but the loop
# went on to test `B`, whose value is "", and skipped a token — landing the walk
# on the commit-ish, which for a seat resolves INSIDE its own fence. `-Bweb`,
# `-Blib`, `-bSUB` are the same shape, and they are ordinary branch names.
#
# The bug is cwd-dependent: the commit-ish only resolves inside the fence when
# the process cwd IS the seat worktree, which is what it is in deployment. Every
# test below therefore pins the cwd rather than inheriting the runner's.


@pytest.mark.parametrize(
    "command",
    [
        "git worktree add -bB /tmp/evil main",
        "git worktree add -Bweb /tmp/evil main",
        "git worktree add -Blib /tmp/evil main",
        "git worktree add -bSUB /tmp/evil main",
        "git worktree add -fbB2 /tmp/evil main",
    ],
)
def test_a_clustered_valued_letter_does_not_swallow_the_path(
    command: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An attached value must not be re-read as a second valued option.

    Control: the same command from a cwd OUTSIDE the fence must also deny, so a
    green result cannot come from the commit-ish happening to resolve outside.
    """
    root = tmp_path / "seat"
    root.mkdir()
    roots = (os.path.abspath(str(root)),)
    monkeypatch.chdir(root)
    assert _bash_exec_hazard(command, roots) == "worktree_outside_fence:" + (
        os.path.abspath("/tmp/evil")
    )
    monkeypatch.chdir(tmp_path)
    assert _bash_exec_hazard(command, roots) is not None


def test_the_documented_cluster_forms_are_still_allowed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The separated-value spellings the fix exists for must still work.

    Paired with escape twins so an ALLOW from a walk that never ran is
    distinguishable from a correct one.
    """
    root = tmp_path / "seat"
    root.mkdir()
    roots = (os.path.abspath(str(root)),)
    monkeypatch.chdir(root)
    for allowed, twin in [
        (
            f"git worktree add -b feat/x {root} main",
            "git worktree add -b feat/x /tmp/evil main",
        ),
        (
            f"git worktree add -B feat/x {root} main",
            "git worktree add -B feat/x /tmp/evil main",
        ),
        (
            f"git worktree add -bfeat/x {root} main",
            "git worktree add -bfeat/x /tmp/evil main",
        ),
        (
            f"git worktree add -fb feat/x {root} main",
            "git worktree add -fb feat/x /tmp/evil main",
        ),
    ]:
        assert _bash_exec_hazard(allowed, roots) is None, f"false deny: {allowed}"
        assert _bash_exec_hazard(twin, roots) is not None, f"twin allows: {twin}"


def _probe_worktree_add_valued_options(repo: Path) -> tuple[set[str], list[str]]:
    """Ask the SHIPPED git which `worktree add` options consume a value.

    The candidate domain is harvested from git's own advertised surface rather
    than hand-listed, so it widens as git grows: 8 long options on git 2.34.1,
    10 on git 2.54, against the 6 a fixed list carried.

    Two details are load-bearing and both were learned by getting them wrong:

    * **`--[no-]` rendering.** git >= 2.43 prints negatable long options as
      `--[no-]force`, so a pattern requiring a letter straight after the dashes
      matches none of them and silently falls back to the five names in the
      hand-written synopsis line. That is a domain which SHRINKS on newer git
      while still looking like it works — measured: 5 of 12 advertised options
      on git 2.54. The pattern accepts the `[no-]` infix explicitly.
    * **Locale.** "requires a value" is a gettext string and IS translated, so
      the probe pins `LC_ALL=C`. Without it a contributor on a non-English
      locale gets a red suite whose message blames the option table.

    Short candidates include the digits: git has an `OPTION_NUMBER` option type,
    so `-1` is a legal short-option shape even though `worktree add` has none.

    RESIDUE, stated rather than hidden: **an option git does not advertise is
    invisible here.** That is exactly the `--shallow-file` shape that let #483
    through, and this guard does not close it. The tables themselves were
    derived by probing the binary's own string table — 692 candidates — which
    does see unadvertised options; re-running that per build costs thousands of
    process spawns, so the build-time guard covers the advertised surface and
    the unadvertised residue stays with the derivation.

    Probing is side-effect free: every call passes one option and no path, so
    `parse-options` refuses before any worktree can be created. It runs in a
    throwaway repo because it must run inside SOME repository — outside one,
    git reports "not a git repository" before it reaches option parsing — and a
    scratch repo carries no blast radius.
    """
    env = {**os.environ, "LC_ALL": "C", "LC_MESSAGES": "C", "LANGUAGE": ""}

    def _probe(*args: str) -> str:
        run = subprocess.run(
            ["git", *args],
            capture_output=True,
            text=True,
            check=False,
            cwd=repo,
            env=env,
        )
        return run.stdout + run.stderr

    advertised = sorted(
        {
            f"--{name}"
            for name in re.findall(
                r"--(?:\[no-\])?([a-z][a-z0-9-]*)", _probe("worktree", "add", "-h")
            )
        }
    )
    candidates = advertised + [
        f"-{char}" for char in string.ascii_letters + string.digits
    ]
    valued: set[str] = set()
    for option in candidates:
        blob = _probe("worktree", "add", option)
        if "requires a value" in blob or "requires an argument" in blob:
            valued.add(option)
    return valued, candidates


@pytest.mark.skipif(shutil.which("git") is None, reason="git absent")
def test_the_worktree_valued_option_table_matches_the_shipped_git(
    tmp_path: Path,
) -> None:
    """Anti-drift: the tables were derived from git 2.34.1 by behavioural probe.

    CI pins no git version (`ci.yml` installs only `uv`), so the tables ship
    against a git they were not derived from. This re-probes git's advertised
    `worktree add` surface at BUILD time and fails there on disagreement —
    refusing at CI beats refusing a seat over a version nobody could probe.
    Verified against git 2.34.1 and git 2.54.0, which return the same answer:
    `--reason`, `-b`, `-B`.

    What it does not do is see an option git does not advertise; the helper's
    RESIDUE note says why, and #483 is the standing example of that shape.

    Both drift directions are asserted, because #482 measured that they fail in
    opposite and both-harmful ways. An OMITTED valued option leaves the walk
    reading that option's value as the worktree path — the #482 fail-open. A
    table entry this git does NOT treat as valued makes the walk over-skip onto
    the commit-ish, which in this repo is routinely a branch resolving inside
    the fence, and scored worse than no fix at all.
    """
    repo = tmp_path / "probe"
    repo.mkdir()
    subprocess.run(
        ["git", "init", "-q", "."], cwd=repo, check=True, capture_output=True
    )
    valued, candidates = _probe_worktree_add_valued_options(repo)

    expected_long = set(_WORKTREE_ADD_VALUED_LONG)
    expected = expected_long | {f"-{letter}" for letter in _WORKTREE_ADD_VALUED_SHORT}

    missing_from_domain = expected_long - set(candidates)
    assert not missing_from_domain, (
        f"this git does not advertise {sorted(missing_from_domain)} in "
        "`worktree add -h`, so the probe never put them to the binary — the "
        "harvest pattern no longer matches this git's help format, or this git "
        "predates the option"
    )

    assert valued, (
        "the probe classified no option as valued — this git's error wording is "
        "not `requires a value`/`requires an argument`, or the locale pin "
        "failed. This is not evidence that no option takes a value"
    )

    unconfirmed = expected - valued
    assert not unconfirmed, (
        f"this git does not treat {sorted(unconfirmed)} as valued, but the table "
        "says it does — the walk would over-skip that option's argument and land "
        "on the commit-ish, which for a seat resolves inside its own fence"
    )

    unexpected = valued - expected
    assert not unexpected, (
        f"this git reports valued options the table omits: {sorted(unexpected)} — "
        "the walk would read that option's value as the worktree path"
    )
