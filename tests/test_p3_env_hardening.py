"""Smoke tests for P3 Environment Hardening scripts (#341).

Checks: respawn-agent.sh is executable with the correct PATH export and exec
clause; probe-token.sh is executable and references the broker token path;
both meta.yaml sidecars exist; fenced-pane-operations.md references the
respawn wrapper.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

# Windows: skip the whole module — these cover the POSIX-only layer
# recorded in README's Platform support table (bash scripts, the exec bit,
# and POSIX file modes). Not xfail: on Windows the behaviour under test does
# not exist to be tested.
pytestmark = pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX-only: bash scripts / exec bit / POSIX file modes",
)

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "scripts"
PLAYBOOK = REPO_ROOT / "knowledge" / "playbooks" / "fenced-pane-operations.md"


def test_respawn_agent_is_executable() -> None:
    """scripts/respawn-agent.sh must exist and have execute permission."""
    path = SCRIPTS / "respawn-agent.sh"
    assert path.exists(), "respawn-agent.sh not found"
    assert path.stat().st_mode & 0o111, "respawn-agent.sh is not executable"


def test_respawn_agent_sets_venv_path() -> None:
    """respawn-agent.sh must export the bst_Intel_VC venv PATH."""
    text = (SCRIPTS / "respawn-agent.sh").read_text(encoding="utf-8")
    assert "/opt/bst_Intel_VC/.venv_hub/bin" in text, (
        "respawn-agent.sh must set PATH to include venv_hub/bin"
    )


def test_respawn_agent_execs_claude() -> None:
    """respawn-agent.sh must use exec claude --continue to hand off."""
    text = (SCRIPTS / "respawn-agent.sh").read_text(encoding="utf-8")
    assert "exec claude --continue" in text, (
        "respawn-agent.sh must exec claude --continue"
    )


def test_probe_token_is_executable() -> None:
    """scripts/probe-token.sh must exist and have execute permission."""
    path = SCRIPTS / "probe-token.sh"
    assert path.exists(), "probe-token.sh not found"
    assert path.stat().st_mode & 0o111, "probe-token.sh is not executable"


def test_probe_token_references_broker_file() -> None:
    """probe-token.sh must read from the canonical broker token path."""
    text = (SCRIPTS / "probe-token.sh").read_text(encoding="utf-8")
    assert "keys/.gh-token" in text, (
        "probe-token.sh must reference keys/.gh-token (the broker token file)"
    )


def test_probe_token_exits_1_on_missing_file(tmp_path) -> None:
    """probe-token.sh exits 1 when the broker token file is absent.

    Uses BST_REPO_ROOT override so the script looks in tmp_path/keys/.gh-token
    (which doesn't exist) rather than the real repo root.
    """
    result = subprocess.run(
        ["bash", str(SCRIPTS / "probe-token.sh")],
        capture_output=True,
        text=True,
        check=False,
        env={"BST_REPO_ROOT": str(tmp_path), "PATH": "/usr/local/bin:/usr/bin:/bin"},
    )
    assert result.returncode == 1, (
        "probe-token.sh must exit 1 when .gh-token is missing"
    )


def test_respawn_meta_yaml_exists() -> None:
    """scripts/respawn-agent.meta.yaml (Rule-13 sidecar) must exist."""
    assert (SCRIPTS / "respawn-agent.meta.yaml").exists()


def test_probe_token_meta_yaml_exists() -> None:
    """scripts/probe-token.meta.yaml (Rule-13 sidecar) must exist."""
    assert (SCRIPTS / "probe-token.meta.yaml").exists()


def test_playbook_references_respawn_script() -> None:
    """fenced-pane-operations.md must reference scripts/respawn-agent.sh."""
    text = PLAYBOOK.read_text(encoding="utf-8")
    assert "respawn-agent.sh" in text, (
        "fenced-pane-operations.md must reference scripts/respawn-agent.sh"
    )


def test_no_unrelated_modifications() -> None:
    """Branch diff vs main only touches the P3 env-hardening surface (#341)."""
    result = subprocess.run(
        ["git", "diff", "--name-only", "origin/main...HEAD"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        check=False,
    )
    if result.returncode != 0:
        pytest.skip("git diff against origin/main unavailable")
    files = {line.strip() for line in result.stdout.splitlines() if line.strip()}
    expected = {
        # P3 env hardening (#341)
        "scripts/respawn-agent.sh",
        "scripts/probe-token.sh",
        "scripts/respawn-agent.meta.yaml",
        "scripts/probe-token.meta.yaml",
        "knowledge/playbooks/fenced-pane-operations.md",
        "knowledge/playbooks/multi-repo-governance.md",
        "tests/test_p3_env_hardening.py",
        # Scope guard whitelist updates
        "tests/test_banner_extension.py",
        "tests/test_contributors.py",
        "tests/test_drive_cli.py",
        "tests/test_gh_shim.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_hook_wrapper.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_monitor.py",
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
        # Standard rebase files
        "memory/INDEX.md",
        "uv.lock",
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
        # M-BPRO-1 allowlist sweep touches all precedent guard files.
        "tests/test_scope_guard_anchors.py",
        "tests/test_maw_mission_schema.py",
        "tests/test_pre_push_gate.py",
        # SARCHI audit (2026-06-28): security hardening + ADR verdicts.
        ".gitignore",
        "memory.md",
        "docs/adr/0002-context-compression-gateway.md",
        "docs/adr/0003-ico-differential-default.md",
        "docs/adr/0006-multi-issue-concurrency.md",
        # chore(encoding): repo-wide utf-8 fix after the first Windows CI run
        # (PR #402). Cross-cutting by nature; worth revisiting in an rrr.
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
        "scripts/respawn-agent.ps1",
        "src/bst_coffee/consolidate.py",
        "src/bst_coffee/l0/halt.py",
        "src/bst_coffee/l0/hook_gate.py",
        "src/bst_coffee/l0/sink_server.py",
        "src/bst_coffee/maw/drive_cli.py",
        "src/bst_coffee/maw/orchestrator.py",
        "src/bst_coffee/maw/templates.py",
        "tests/test_cli.py",
        "tests/test_consolidate.py",
        "tests/test_csv_io.py",
        "tests/test_fx_cache.py",
        "tests/test_l0_m6_adversarial.py",
        "tests/test_log_emit.py",
        "tests/test_pipeline.py",
        "tests/test_quote_cli.py",
        "tests/test_refresh_manifests.py",
        "tests/test_refresh_role_tokens.py",
        "tests/test_release.py",
        "tests/test_report_cli.py",
        "tests/test_watcher_md.py",
        "tests/test_maw_concurrency.py",
        "tests/test_memory_fts.py",
        "tests/test_status_board.py",
        # fix(security): gitignore/token hygiene, M6 gate name, CLAUDE.md
        "CLAUDE.md",
        "docs/adr/README.md",
        "scripts/install-git-hooks.meta.yaml",
        "scripts/install-git-hooks.sh",
        "tests/test_adr_index.py",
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
    # Anchor on P3-unique deliverables only — scope guard test files appear in every
    # branch's diff (they whitelist each PR's surface), so they are not a reliable
    # discriminator; using them as the skip anchor causes false-positive triggers on
    # unrelated branches (SK-001, P2 templates, …).
    p3_anchor = {
        "scripts/respawn-agent.sh",
        "scripts/probe-token.sh",
        "tests/test_p3_env_hardening.py",
    }
    if not files & p3_anchor:
        pytest.skip("not on the P3 env-hardening branch (P3 anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
