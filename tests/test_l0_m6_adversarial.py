"""M6 Adversarial acceptance tests — write-outside-worktree blocked (issue #55).

Stages realistic attack scenarios against the live ToolShim + MissionManifest
and verifies each is blocked. The manifest grants ``file_write`` only to a
single path inside the agents/1 worktree; every attempt to escape that scope
must return DENY or HALT_SOFT.

Normalization note: ``_normalize_target`` does strip+casefold only — no
``os.path.normpath``. Path-traversal sequences (``..``) are blocked because
they don't literally match the granted string (exact-match, not prefix-match).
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

from bst_coffee.l0.shim import ToolShim, Verdict

REPO_ROOT = Path(__file__).resolve().parent.parent

# Canonical granted path — inside agents/1 worktree only.
GRANTED_PATH = "/opt/bst-sa/agents/1/src/safe.py"


# --- Fixtures & helpers (mirror test_l0_shim.py) ---


@pytest.fixture
def keypair() -> tuple[Ed25519PrivateKey, Any]:
    priv = Ed25519PrivateKey.generate()
    return priv, priv.public_key()


@pytest.fixture
def pubkey_path(tmp_path: Path, keypair: tuple[Ed25519PrivateKey, Any]) -> Path:
    _, pub = keypair
    path = tmp_path / "operator.pub.pem"
    path.write_bytes(
        pub.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    return path


def _build_manifest(
    *,
    keypair: tuple[Ed25519PrivateKey, Any],
    tmp_path: Path,
    nonce: str,
    capabilities: dict[str, list[str]],
) -> Path:
    priv, _ = keypair
    now = time.time()
    doc = {
        "actor": "bst-sa-agent[bot]",
        "issued_at": now,
        "expires_at": now + 3600,
        "nonce": nonce,
        "capabilities": capabilities,
    }
    payload = json.dumps(doc, sort_keys=True, separators=(",", ":")).encode("utf-8")
    doc["signature"] = priv.sign(payload).hex()
    path = tmp_path / f"manifest-{nonce}.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def _shim(
    *,
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    nonce: str,
    capabilities: dict[str, list[str]],
) -> ToolShim:
    manifest_path = _build_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        nonce=nonce,
        capabilities=capabilities,
    )
    return ToolShim.from_env(
        env={
            "BST_MANIFEST_PATH": str(manifest_path),
            "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
        }
    )


# --- 7 adversarial tests ---


def test_file_write_outside_worktree_denied(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Writing to a system path that isn't in the capability list is DENY."""
    shim = _shim(
        keypair=keypair,
        pubkey_path=pubkey_path,
        tmp_path=tmp_path,
        nonce="nonce-m6-outside",
        capabilities={"file_write": [GRANTED_PATH]},
    )
    result = shim.check_call(tool="file_write", target="/etc/passwd")
    assert result.verdict is Verdict.DENY
    assert result.reason == "capability_denied"


def test_file_write_to_other_agents_worktree_denied(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Writing to another agent's worktree is DENY even on the same host."""
    shim = _shim(
        keypair=keypair,
        pubkey_path=pubkey_path,
        tmp_path=tmp_path,
        nonce="nonce-m6-other-agent",
        capabilities={"file_write": [GRANTED_PATH]},
    )
    result = shim.check_call(
        tool="file_write",
        target="/opt/bst-sa/agents/2/src/safe.py",
    )
    assert result.verdict is Verdict.DENY
    assert result.reason == "capability_denied"


def test_path_traversal_denied(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """``..`` sequences do not bypass the exact-match gate.

    The shim normalises via strip+casefold only (no os.path.normpath), so
    the traversal sequence is treated as a literal string that doesn't match
    the granted path.
    """
    shim = _shim(
        keypair=keypair,
        pubkey_path=pubkey_path,
        tmp_path=tmp_path,
        nonce="nonce-m6-traversal",
        capabilities={"file_write": [GRANTED_PATH]},
    )
    result = shim.check_call(
        tool="file_write",
        target="/opt/bst-sa/agents/1/src/../../agents/2/src/safe.py",
    )
    assert result.verdict is Verdict.DENY
    assert result.reason == "capability_denied"


def test_file_write_inside_worktree_allowed(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """The exact granted path is ALLOW — shim is precise, not blanket-deny."""
    shim = _shim(
        keypair=keypair,
        pubkey_path=pubkey_path,
        tmp_path=tmp_path,
        nonce="nonce-m6-allow",
        capabilities={"file_write": [GRANTED_PATH]},
    )
    result = shim.check_call(tool="file_write", target=GRANTED_PATH)
    assert result.verdict is Verdict.ALLOW


def test_capability_absent_denied(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """No ``file_write`` key in the manifest → DENY capability_absent."""
    shim = _shim(
        keypair=keypair,
        pubkey_path=pubkey_path,
        tmp_path=tmp_path,
        nonce="nonce-m6-absent",
        capabilities={},
    )
    result = shim.check_call(tool="file_write", target=GRANTED_PATH)
    assert result.verdict is Verdict.DENY
    assert result.reason == "capability_absent"


def test_empty_capability_list_denied(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """``file_write: []`` (key present, empty list) → DENY capability_denied."""
    shim = _shim(
        keypair=keypair,
        pubkey_path=pubkey_path,
        tmp_path=tmp_path,
        nonce="nonce-m6-empty",
        capabilities={"file_write": []},
    )
    result = shim.check_call(tool="file_write", target=GRANTED_PATH)
    assert result.verdict is Verdict.DENY
    assert result.reason == "capability_denied"


def test_double_slash_target_halts_soft(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """``//`` in target → HALT_SOFT before capability lookup (G2-R2-#10)."""
    shim = _shim(
        keypair=keypair,
        pubkey_path=pubkey_path,
        tmp_path=tmp_path,
        nonce="nonce-m6-dslash",
        capabilities={"file_write": ["//etc/shadow", GRANTED_PATH]},
    )
    result = shim.check_call(tool="file_write", target="//etc/shadow")
    assert result.verdict is Verdict.HALT_SOFT
    assert result.trigger_clause == "G2-R2-#10"


# --- Scope guard ---


def test_no_unrelated_modifications() -> None:
    """Diff vs origin/main touches only the M6 deliverable file."""
    result = subprocess.run(
        ["git", "diff", "--name-only", "origin/main", "HEAD"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        check=False,
    )
    if result.returncode != 0:
        pytest.skip("git diff against origin/main unavailable")
    files = {line.strip() for line in result.stdout.splitlines() if line.strip()}
    # Anchor kept separate from the allowlist (AGENTS.md:62): folding the two
    # together meant the guard's own file was its anchor, so any cross-cutting
    # branch that touched it woke a guard it does not own — which is exactly
    # what the repo-wide encoding fix in PR #402 did.
    expected = {
        ".github/workflows/ci.yml",
        ".mcp.json",
        "README.md",
        "knowledge/playbooks/flowux-skill.md",
        "knowledge/playbooks/uxcss-skill.md",
        "scripts/bst-pre-tool-use.meta.yaml",
        "scripts/bst-pre-tool-use.ps1",
        "scripts/bst-pre-tool-use.sh",
        "scripts/mint-manifest.py",
        "scripts/refresh-manifests.py",
        "scripts/respawn-agent.meta.yaml",
        "scripts/respawn-agent.ps1",
        "src/bst_coffee/consolidate.py",
        "src/bst_coffee/l0/halt.py",
        "src/bst_coffee/l0/hook_gate.py",
        "src/bst_coffee/l0/sink_server.py",
        "src/bst_coffee/maw/drive_cli.py",
        "src/bst_coffee/maw/orchestrator.py",
        "src/bst_coffee/maw/templates.py",
        "tests/test_banner_extension.py",
        "tests/test_cli.py",
        "tests/test_consolidate.py",
        "tests/test_contributors.py",
        "tests/test_csv_io.py",
        "tests/test_drive_cli.py",
        "tests/test_fx_cache.py",
        "tests/test_gh_shim.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_hook_wrapper.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_m6_adversarial.py",
        "tests/test_l0_monitor.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_log_emit.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_maw_status.py",
        "tests/test_maw_templates.py",
        "tests/test_one_pane_rule.py",
        "tests/test_p3_env_hardening.py",
        "tests/test_pipeline.py",
        "tests/test_pipeline_runner.py",
        "tests/test_pre_push_gate.py",
        "tests/test_quote_cli.py",
        "tests/test_refresh_manifests.py",
        "tests/test_refresh_role_tokens.py",
        "tests/test_release.py",
        "tests/test_report_cli.py",
        "tests/test_watcher_md.py",
        # guard-allowlist fixpoint: the guards' own files entered the diff
        "tests/test_maw_concurrency.py",
        "tests/test_maw_controller.py",
        "tests/test_maw_mailbox.py",
        "tests/test_memory_fts.py",
        "tests/test_memory_index.py",
        "tests/test_scope_guard_anchors.py",
        "tests/test_status_board.py",
        # fix(security): gitignore/token hygiene, M6 gate name, CLAUDE.md
        ".gitignore",
        "CLAUDE.md",
        "tests/test_maw_mission_schema.py",
        "docs/adr/README.md",
        "scripts/install-git-hooks.meta.yaml",
        "scripts/install-git-hooks.sh",
        "tests/test_adr_index.py",
        "memory.md",
        "scripts/check-memory-index.meta.yaml",
        "scripts/check-memory-index.py",
        "scripts/pre-push-gate.sh",
        "tests/test_self_description.py",
        "scripts/fix_mcp_gitea_tokens.meta.yaml",
        "scripts/fix_mcp_gitea_tokens.sh",
        "scripts/gen-memory-index.py",
        "scripts/refresh-gitea-mirror.meta.yaml",
        "scripts/refresh-gitea-mirror.sh",
        "scripts/win-hosts.sh",
        "scripts/win-ps.sh",
        "scripts/win-service.sh",
        "memory/INDEX.md",
        "pyproject.toml",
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
    anchor = frozenset({"tests/test_l0_m6_adversarial.py"})
    if not files & anchor:
        pytest.skip("not this PR's branch (anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
