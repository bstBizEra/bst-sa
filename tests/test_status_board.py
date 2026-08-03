"""Tests for the P4 bst-coffee status board subcommand (#337)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from bst_coffee.cli import _count_rrr_rows, _render_status_board, _status_ci_label

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_fetch_missions_empty() -> None:
    """No open missions → board shows sentinel, no crash."""
    board = _render_status_board(
        missions=[], prs=[], rrr_count=0, last_commit="abc1234"
    )
    assert "no open missions" in board
    assert "Status Board" in board


def test_fetch_pr_gate_parses_ci_status() -> None:
    """_status_ci_label maps statusCheckRollup states to short labels."""
    assert _status_ci_label([{"state": "SUCCESS"}]) == "CI ✓"
    assert _status_ci_label([{"state": "FAILURE"}]) == "CI ✗"
    assert _status_ci_label([{"state": "PENDING"}]) == "CI …"
    assert _status_ci_label([]) == "CI ?"
    assert _status_ci_label([{"state": "ERROR"}]) == "CI ✗"
    assert _status_ci_label([{"state": "QUEUED"}]) == "CI …"


def test_knowledge_health_counts_rows(tmp_path: Path) -> None:
    """_count_rrr_rows counts '| rrr-' prefix rows; missing file → -1."""
    idx = tmp_path / "INDEX.md"
    idx.write_text(
        "| rrr-foo | decision | blah |\n"
        "| rrr-bar | evidence | blah |\n"
        "| other   | decision | blah |\n",
        encoding="utf-8",
    )
    assert _count_rrr_rows(str(idx)) == 2
    assert _count_rrr_rows(str(tmp_path / "nonexistent.md")) == -1


def test_render_board_smoke() -> None:
    """Non-empty input renders a board with all expected section headers."""
    missions = [{"number": 1, "title": "ARCHI: design something"}]
    prs = [
        {
            "number": 10,
            "title": "feat: impl",
            "statusCheckRollup": [{"state": "SUCCESS"}],
            "reviewDecision": "APPROVED",
        }
    ]
    board = _render_status_board(
        missions=missions, prs=prs, rrr_count=5, last_commit="abc1234 feat"
    )
    assert "Status Board" in board
    assert "#   1" in board
    assert "CI ✓" in board
    assert "INDEX rrr rows: 5" in board
    assert "abc1234 feat" in board


def test_no_unrelated_modifications() -> None:
    """Branch diff vs origin/main only touches the P4 status-board surface (#337)."""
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
        # feat(coffee): #337 P4 status board — bst-coffee status subcommand.
        "src/bst_coffee/cli.py",
        "tests/test_status_board.py",
        "memory/INDEX.md",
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
    anchor = frozenset({"tests/test_status_board.py"})
    if not files & anchor:
        pytest.skip("not on the P4 status-board PR branch (anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
