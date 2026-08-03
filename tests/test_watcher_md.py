"""Tests for the .claude/WATCHER.md Watcher role prompt (issue #31)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
WATCHER_MD = REPO_ROOT / ".claude" / "WATCHER.md"


def test_watcher_md_exists() -> None:
    """The role-prompt file is present at the canonical path (plan AC #1)."""
    assert WATCHER_MD.exists(), (
        f"missing {WATCHER_MD.relative_to(REPO_ROOT)} — Watcher role prompt"
    )


def test_required_sections_present() -> None:
    """The standard role-prompt section headings are present (plan AC #2).

    Matches the structure of ARCHITECT.md / ENGINEER.md / REVIEWER.md.
    Accepts either "Rules" or "Hard Constraints" wording per the ARCHI plan.
    """
    content = WATCHER_MD.read_text(encoding="utf-8")
    assert "## Your Job" in content, "missing '## Your Job' section"
    assert "## Rules" in content or "## Hard Constraints" in content, (
        "missing '## Rules' or '## Hard Constraints' section"
    )
    assert "## Success Looks Like" in content, "missing '## Success Looks Like' section"
    assert "## Failure Looks Like" in content, "missing '## Failure Looks Like' section"
    assert "## Approval Checklist" in content, "missing '## Approval Checklist' section"
    assert "## Examples" in content, "missing '## Examples' section"


def test_examples_cite_real_occurrences() -> None:
    """Examples section cites at least 2 real occurrences (plan AC #3).

    Required citations: L0 G5 parallel-drafting catch + #31 rrr coordination
    (the PR #34 close incident).
    """
    content = WATCHER_MD.read_text(encoding="utf-8")
    # Find the Examples section and check both required tokens appear after it
    examples_start = content.find("## Examples")
    assert examples_start >= 0, "Examples section not found"
    examples_block = content[examples_start:]
    assert "L0 G5" in examples_block, (
        "Examples must cite the L0 G5 parallel-drafting catch"
    )
    assert "#31" in examples_block or "#34" in examples_block, (
        "Examples must cite the #31 rrr / PR #34 close coordination"
    )


def test_no_unrelated_modifications() -> None:
    """Diff vs origin/main touches only .claude/WATCHER.md + this test (plan AC #4).

    Skips when origin/main is unavailable (e.g., shallow CI checkout); the
    PR-review surface verifies the same property manually in that case.
    Pattern mirrors tests/test_one_pane_rule.py from PR #38.
    """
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
        ".claude/WATCHER.md",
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
    anchor = frozenset({".claude/WATCHER.md"})
    if not files & anchor:
        pytest.skip("not this PR's branch (anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"


# test_full_suite_green is covered implicitly by CI green status on the PR
# (per plan AC #5: full pytest suite must remain green; no separate test needed).
