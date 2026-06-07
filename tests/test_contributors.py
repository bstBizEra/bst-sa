"""Tests for CONTRIBUTORS.md (issue #31 governance plan)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

CONTRIBUTORS = Path(__file__).resolve().parent.parent / "CONTRIBUTORS.md"


def test_contributors_file_exists() -> None:
    """CONTRIBUTORS.md is present at repo root (plan AC #1)."""
    assert CONTRIBUTORS.exists(), f"missing {CONTRIBUTORS}"


def test_three_agent_entries() -> None:
    """File contains entries for agent-1 / agent-2 / agent-3 (plan AC #2)."""
    content = CONTRIBUTORS.read_text()
    for alias in ("agent-1", "agent-2", "agent-3"):
        assert f"## {alias}" in content, f"missing entry for {alias}"


def test_role_and_banner_per_entry() -> None:
    """Each entry includes role label + banner emoji + pane number (plan AC #3)."""
    content = CONTRIBUTORS.read_text()
    for alias in ("agent-1", "agent-2", "agent-3"):
        start = content.find(f"## {alias}")
        nxt = content.find("\n## ", start + 1)
        section = content[start:nxt if nxt >= 0 else len(content)]
        assert "Pane:" in section, f"{alias} missing pane line"
        assert any(role in section for role in ("ARCHI", "ENGIN", "REV", "WATCH")), (
            f"{alias} missing role label"
        )
        assert any(em in section for em in ("🧠", "🔧", "🔎", "👁")), (
            f"{alias} missing banner emoji"
        )


def test_caveat_block_present() -> None:
    """Caveat about labels-vs-authorization is present (plan AC #4)."""
    content = CONTRIBUTORS.read_text()
    assert "Labels, not authorization" in content


def test_no_unrelated_modifications() -> None:
    """Branch diff vs main only adds CONTRIBUTORS.md + its test (plan AC #5).

    Skips when origin/main is unavailable (e.g., shallow CI checkout); the
    PR-review surface verifies the same property manually in that case.
    """
    result = subprocess.run(
        ["git", "diff", "--name-only", "origin/main", "HEAD"],
        capture_output=True,
        text=True,
        cwd=str(CONTRIBUTORS.parent),
        check=False,
    )
    if result.returncode != 0:
        pytest.skip("git diff against origin/main unavailable")
    files = {line.strip() for line in result.stdout.splitlines() if line.strip()}
    expected = {"CONTRIBUTORS.md", "tests/test_contributors.py"}
    if not files & expected:
        pytest.skip("not on the CONTRIBUTORS.md PR branch (expected files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
