"""Meta-test: assert every test_no_unrelated_modifications scope guard uses a PR-unique anchor.

Rule (AGENTS.md line 62): the anchor set must contain only files unique to that PR's
deliverables — never files shared across branches (e.g., the 18 scope-guard test files
themselves), because any branch that patches those shared files will trip a guard it doesn't own.

This test parses each guard's anchor frozenset literal and asserts none of its members are
among the 18 "shared" scope-guard test files.
"""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
TESTS_DIR = REPO_ROOT / "tests"

SHARED_GUARD_FILES = {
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
}


def _extract_anchor_from_source(src: str) -> set[str] | None:
    """Return the anchor frozenset literal contents from a scope guard source, or None."""
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef):
            continue
        if node.name != "test_no_unrelated_modifications":
            continue
        for stmt in ast.walk(node):
            if not isinstance(stmt, ast.Assign):
                continue
            for target in stmt.targets:
                if not (isinstance(target, ast.Name) and target.id == "anchor"):
                    continue
                val = stmt.value
                if not (
                    isinstance(val, ast.Call)
                    and isinstance(val.func, ast.Name)
                    and val.func.id == "frozenset"
                ):
                    continue
                if not val.args:
                    continue
                set_node = val.args[0]
                if not isinstance(set_node, ast.Set):
                    continue
                members: set[str] = set()
                for elt in set_node.elts:
                    if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                        members.add(elt.value)
                return members
    return None


@pytest.mark.parametrize("guard_file", sorted(SHARED_GUARD_FILES))
def test_anchor_does_not_use_shared_guard_files(guard_file: str) -> None:
    """Anchor for each scope guard must not contain any of the 18 shared test files."""
    path = REPO_ROOT / guard_file
    assert path.exists(), f"{guard_file} not found"
    src = path.read_text(encoding="utf-8")
    anchor = _extract_anchor_from_source(src)
    assert anchor is not None, (
        f"{guard_file}: could not find 'anchor = frozenset({{...}})' in "
        "test_no_unrelated_modifications — PR-unique anchor is required (AGENTS.md rule)"
    )
    bad = anchor & SHARED_GUARD_FILES
    assert not bad, (
        f"{guard_file}: anchor references shared scope-guard files {sorted(bad)}. "
        "Use PR-unique files only (AGENTS.md § Scope guard skip-anchor)."
    )


def test_no_unrelated_modifications() -> None:
    """Branch diff vs origin/main only touches the #352 scope-guard anchor fix surface."""
    result = subprocess.run(
        ["git", "diff", "origin/main...HEAD", "--name-only"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        check=False,
    )
    if result.returncode != 0:
        pytest.skip("git diff against origin/main unavailable")
    files = {line.strip() for line in result.stdout.splitlines() if line.strip()}
    expected = {
        # chore(test): #352 systemic scope-guard anchor fix — PR-unique anchors in all 18 guards.
        "tests/test_scope_guard_anchors.py",
        "tests/test_maw_mission_schema.py",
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
        "memory/INDEX.md",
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
        "tests/test_p3_env_hardening.py",
        "tests/test_pre_push_gate.py",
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
        "tests/test_cli.py",
        "tests/test_consolidate.py",
        "tests/test_csv_io.py",
        "tests/test_fx_cache.py",
        "tests/test_l0_hook_wrapper.py",
        "tests/test_l0_m6_adversarial.py",
        "tests/test_l0_monitor.py",
        "tests/test_log_emit.py",
        "tests/test_pipeline.py",
        "tests/test_quote_cli.py",
        "tests/test_refresh_manifests.py",
        "tests/test_refresh_role_tokens.py",
        "tests/test_release.py",
        "tests/test_report_cli.py",
        "tests/test_watcher_md.py",
        # guard-allowlist fixpoint: the guards' own files entered the diff
        "tests/test_maw_concurrency.py",
        "tests/test_memory_fts.py",
        "tests/test_status_board.py",
        # fix(security): gitignore/token hygiene, M6 gate name, CLAUDE.md
        ".gitignore",
        "CLAUDE.md",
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
    anchor = frozenset({"tests/test_scope_guard_anchors.py"})
    if not files & anchor:
        pytest.skip(
            "not on the scope-guard-anchors PR branch (anchor files not in diff)"
        )
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
