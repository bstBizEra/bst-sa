"""``roadmap.html`` must not describe a repository that no longer exists (#408).

The page had drifted six releases: it announced **v0.35.0** against a v0.41.0
`pyproject.toml`, claimed *629 tests* and *~300 PRs*, said nothing about running
natively on Windows — and, worst, its section headed **LIVE / Forward Roadmap**
listed four issues as open (#280, #230, #207, #243) when **all four were
closed**. The forward plan consisted entirely of finished work.

Nothing was wrong with the writing. The page was accurate the day it was
written. It rotted because no mechanism connected it to the repository, which is
the same failure the 2026-08-02 audit found in the README, the ADR index and
AGENTS.md — a claim with no mechanical consequence decays silently and keeps
being quoted. So the fix is not "rewrite the numbers"; the numbers would rot
again by v0.47. The fix is to make the volatile claims checkable and to write the
rest so it cannot go stale.

Three claims are asserted here:

1. the version the page prints is the version in ``pyproject.toml``;
2. every issue headlined inside the ``LIVE:`` markers is genuinely open;
3. the parser still finds both, so the checks cannot pass by finding nothing.

Deliberately NOT asserted — the *floor* counts ("240+ PRs", "800+ tests"). A
floor can only be falsified by deleting fifty tests, which is a deliberate act
that shows up in review, not the silent drift this file exists to catch. They are
written as floors precisely so they need no check; an exact count would need one,
and would fail on every PR that adds a test until somebody automated the update —
which is how a check becomes ceremony (see #404).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
ROADMAP = REPO_ROOT / "roadmap.html"

#: The page brackets its two checkable regions with HTML comments. An explicit
#: anchor, not a guessed one: matching "the first <h2>" or "the timeline after
#: the LIVE badge" would silently follow any restyling of the page and start
#: checking the wrong text.
_VERSION_REGION = re.compile(r"VERSION:BEGIN(.*?)VERSION:END", re.DOTALL)
_LIVE_REGION = re.compile(r"LIVE:BEGIN(.*?)LIVE:END", re.DOTALL)
_VERSION = re.compile(r"v(\d+\.\d+\.\d+)")

#: The issue an entry TRACKS is the one in its <strong> headline. Body prose may
#: legitimately cite anything — a merged PR, a closed predecessor — and the first
#: run of this test proved it: the #400 entry mentions PR #399, which a blanket
#: `#(\d+)` sweep flagged as a closed issue. Headline-only keeps the rule to the
#: claim actually being made, which is "this is live work".
_ISSUE = re.compile(r"<strong>#(\d+)")

pytestmark = pytest.mark.self_description


def _region(pattern: re.Pattern[str], label: str) -> str:
    text = ROADMAP.read_text(encoding="utf-8")
    match = pattern.search(text)
    assert match, (
        f"roadmap.html no longer contains the {label} markers. They delimit what "
        "this test checks; without them every assertion below would pass by "
        "examining nothing. Restore them or delete this test — do not leave it "
        "green and blind."
    )
    return match.group(1)


def _declared_version() -> str | None:
    match = _VERSION.search(_region(_VERSION_REGION, "VERSION"))
    return match.group(1) if match else None


def _cited_issues() -> list[int]:
    return sorted({int(n) for n in _ISSUE.findall(_region(_LIVE_REGION, "LIVE"))})


def _open_issues() -> set[int] | None:
    """Issue numbers GitHub reports as open, or None if it cannot be asked.

    Returns None rather than failing when ``gh`` is missing or unauthenticated:
    an offline checkout is not evidence that the page is wrong. The caller skips.
    """
    if shutil.which("gh") is None:
        return None
    result = subprocess.run(
        [
            "gh",
            "issue",
            "list",
            "--state",
            "open",
            "--limit",
            "500",
            "--json",
            "number",
        ],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        timeout=60,
    )
    if result.returncode != 0:
        return None
    try:
        return {int(row["number"]) for row in json.loads(result.stdout)}
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        return None


def test_the_page_prints_the_current_version() -> None:
    """A version banner six releases behind is worse than none — it is quoted."""
    with (REPO_ROOT / "pyproject.toml").open("rb") as handle:
        actual = tomllib.load(handle)["project"]["version"]

    declared = _declared_version()
    assert declared == actual, (
        f"roadmap.html announces v{declared}; pyproject.toml says v{actual}.\n"
        "Update the heading between the VERSION markers. This drifted to six "
        "releases stale once because nothing connected the two files (#408)."
    )


def test_every_issue_the_page_calls_open_is_open() -> None:
    """The failure that opened #408: a section headed LIVE, listing only closed work."""
    cited = _cited_issues()
    open_now = _open_issues()
    if open_now is None:
        # Locally a skip is right: an offline checkout is not evidence the page
        # is wrong. In CI it is NOT right. The workflow hands this step a
        # GH_TOKEN precisely so the check runs there, and a skip would mean the
        # enforcement silently reverted to developer-machine-only — which is the
        # hole #408 is about. A green build that proved nothing is worse than a
        # red one, so CI fails loudly instead.
        if os.environ.get("GITHUB_ACTIONS") == "true":
            pytest.fail(
                "running in CI but `gh` could not read issue state, so the "
                "open-issue check did not actually run. Check that the pytest "
                "step still sets GH_TOKEN and that the token may read issues. "
                "Do not convert this back to a skip: a skip here means the page "
                "is unenforced and the build says nothing about it."
            )
        pytest.skip("gh unavailable or unauthenticated — cannot read issue state")

    closed = [number for number in cited if number not in open_now]
    assert not closed, (
        "roadmap.html presents these as the live forward backlog, but GitHub does "
        f"not list them as open: {closed}\n\n"
        "Either they shipped — in which case move them into the shipped sections "
        "above, where past tense is the point — or the page is describing a plan "
        "that no longer exists. The previous version of this page had four such "
        "entries and every one of them was closed (#408)."
    )


def test_the_parser_still_finds_something_to_check() -> None:
    """Without this, the two tests above pass loudest exactly when they see nothing.

    Both read a region delimited by HTML comments. If the page is restructured and
    a region ends up empty, `_declared_version()` returns None and `_cited_issues()`
    returns [] — and every assertion above becomes vacuously true while reporting
    green. That specific shape of failure has now bitten this repository three
    times (AGENTS.md's missing test, W4's unsatisfiable proxy, the #404 guard
    parser), so it gets an explicit tripwire rather than a comment saying be careful.
    """
    assert _declared_version() is not None, (
        "the VERSION region no longer contains a vN.N.N string, so the version "
        "check can never fail"
    )
    cited = _cited_issues()
    assert cited, (
        "the LIVE region cites no issues, so the open-issue check can never fail. "
        "If the backlog is genuinely empty, say so in prose and delete that test — "
        "do not leave an empty region that reports success."
    )
