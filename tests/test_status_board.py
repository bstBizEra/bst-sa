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
    }
    anchor = frozenset({"tests/test_status_board.py"})
    if not files & anchor:
        pytest.skip("not on the P4 status-board PR branch (anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
