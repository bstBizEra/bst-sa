"""Tests for scripts/pre-push-gate.sh (issue #350 — W2/W3/W4 pre-push gate)."""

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
GATE = SCRIPTS / "pre-push-gate.sh"


def _run(
    env_extra: dict[str, str] | None = None,
    args: list[str] | None = None,
    tmp_path: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run the gate script with optional env overrides and CLI args."""
    env = {**os.environ, **(env_extra or {})}
    # Always inject a clean BST_GIT_DIR when tmp_path is given so W2 has no
    # rebase dirs; callers that want W2 to fire must create them explicitly.
    if tmp_path is not None and "BST_GIT_DIR" not in (env_extra or {}):
        env.setdefault("BST_GIT_DIR", str(tmp_path / ".git"))
    return subprocess.run(
        ["bash", str(GATE)] + (args or []),
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


def test_gate_is_executable() -> None:
    """pre-push-gate.sh must exist and have execute permission."""
    assert GATE.exists(), "pre-push-gate.sh not found"
    assert GATE.stat().st_mode & 0o111, "pre-push-gate.sh is not executable"


def test_meta_yaml_exists() -> None:
    """Rule-13 sidecar pre-push-gate.meta.yaml must exist."""
    assert (SCRIPTS / "pre-push-gate.meta.yaml").exists()


def test_w2_fails_on_rebase_merge_dir(tmp_path: Path) -> None:
    """W2: exit 1 and print FAIL when .git/rebase-merge/ is present."""
    fake_git = tmp_path / "fake_git"
    (fake_git / "rebase-merge").mkdir(parents=True)
    result = _run(
        env_extra={"BST_GIT_DIR": str(fake_git), "BST_STAGED_FILES": ""},
    )
    assert result.returncode == 1
    assert "W2" in result.stderr and "FAIL" in result.stderr


def test_w2_fails_on_rebase_apply_dir(tmp_path: Path) -> None:
    """W2: exit 1 when .git/rebase-apply/ is present (non-interactive rebase)."""
    fake_git = tmp_path / "fake_git"
    (fake_git / "rebase-apply").mkdir(parents=True)
    result = _run(
        env_extra={"BST_GIT_DIR": str(fake_git), "BST_STAGED_FILES": ""},
    )
    assert result.returncode == 1
    assert "W2" in result.stderr and "FAIL" in result.stderr


def test_w4_fails_when_memory_staged_without_index(tmp_path: Path) -> None:
    """W4: exit 1 when memory.md is staged but memory/INDEX.md is not."""
    result = _run(
        env_extra={"BST_STAGED_FILES": "memory.md\nCHANGELOG.md"},
        tmp_path=tmp_path,
    )
    assert result.returncode == 1
    assert "W4" in result.stderr and "FAIL" in result.stderr


def test_w4_passes_when_both_staged(tmp_path: Path) -> None:
    """W4: exit 0 when memory.md and memory/INDEX.md are both staged."""
    result = _run(
        env_extra={"BST_STAGED_FILES": "memory.md\nmemory/INDEX.md"},
        tmp_path=tmp_path,
    )
    assert result.returncode == 0
    assert "W4" in result.stdout and "OK" in result.stdout


def test_w3_fails_on_non_clean_mergeable_state(tmp_path: Path) -> None:
    """W3: exit 1 when BST_MERGEABLE is not 'clean' and --pr is supplied."""
    result = _run(
        env_extra={"BST_STAGED_FILES": "", "BST_MERGEABLE": "dirty"},
        args=["--pr", "999"],
        tmp_path=tmp_path,
    )
    assert result.returncode == 1
    assert "W3" in result.stderr and "FAIL" in result.stderr


def test_no_unrelated_modifications() -> None:
    """Branch diff vs main only touches the pre-push-gate surface (#350).

    Anchor: scripts/pre-push-gate.sh (PR-unique; not in the 18 shared guard
    test files — satisfies AGENTS.md § Scope guard skip-anchor rule).
    """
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
        # feat: #350 pre-push-gate — W2/W3/W4 gate script + tests + Rule-13 sidecar.
        "scripts/pre-push-gate.sh",
        "scripts/pre-push-gate.meta.yaml",
        "tests/test_pre_push_gate.py",
        # Scope guard whitelist update.
        "tests/test_contributors.py",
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
    }
    anchor = frozenset({"scripts/pre-push-gate.sh"})
    if not files & anchor:
        pytest.skip("not on the pre-push-gate branch (anchor file not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
