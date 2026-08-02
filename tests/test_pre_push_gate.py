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
    }
    anchor = frozenset({"scripts/pre-push-gate.sh"})
    if not files & anchor:
        pytest.skip("not on the pre-push-gate branch (anchor file not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
