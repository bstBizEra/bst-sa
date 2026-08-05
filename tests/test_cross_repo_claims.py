"""A volatile fact about another repository must not be written into this one.

Phase 0 of #417. The exercise's own framing was wrong about the same two numbers
three times: the issue body said SecB had 10 open PRs, a later comment said 9,
and a live read on 2026-08-05 returned **16**. `roadmap.html` still carried the
10, inside the region explicitly marked LIVE.

The obvious fix — a test that fetches the real number and compares — **cannot be
built.** `.github/workflows/ci.yml` grants `secrets.GITHUB_TOKEN`, the per-job
installation token, scoped to `bstBizEra/bst-sa` alone; SecB, bstAH and bOPEN are
private. A CI test calling `gh pr list --repo bstBizEra/SecB` receives a 404, and
any fetch helper that swallows errors turns that into an empty list and a vacuous
pass. That is exactly the shape `test_roadmap_truthfulness.py` exists to prevent.

**Verification is impossible in CI; prohibition is not.** So the enforceable rule
is the inverse: do not write a number you cannot check. `scripts/cross-repo-facts.py`
fetches them live, so leaving them out of the prose costs nothing.

Scope is deliberately narrow — the LIVE region of `roadmap.html` and nothing
else. `memory.md` and `Progress_Log.md` also contain sibling-repo counts, and
those are **records**: "bstAH now at 0 open PRs" was true on the day it was
written, and rewriting history to keep a log accurate would be the extend-only
violation. A record states what was; the roadmap states what *is*.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.self_description

REPO_ROOT = Path(__file__).resolve().parents[1]
ROADMAP = REPO_ROOT / "roadmap.html"

#: Sibling repositories whose state this repo has historically asserted.
_SIBLINGS = ("SecB", "bstAH", "bOPEN", "bMAW", "bstGitea")

#: A count attached to a countable, volatile noun. Matches "10 open PRs",
#: "0 open issues", "16 PRs", "5 open issues" — the shape that rots. Deliberately
#: NOT matching bare numbers: "Stage 4", "v0.42.0" and "3 agents" are stable
#: facts and flagging them would make the check noise.
_VOLATILE_COUNT = re.compile(
    r"\b\d+\s+(?:open\s+)?(?:PRs?|pull requests?|issues?|commits?\s+(?:ahead|behind))\b",
    re.IGNORECASE,
)


def _live_region(text: str) -> str:
    """The block the page marks as its live forward backlog.

    Same bare-marker pattern as `test_roadmap_truthfulness._LIVE_REGION`, on
    purpose: `LIVE:BEGIN` is written inside a multi-line HTML comment while
    `LIVE:END` is its own comment, so a symmetric `<!-- … -->` regex matches
    nothing. Two readers of one region must not disagree about where it starts.
    """
    match = re.search(r"LIVE:BEGIN(.*?)LIVE:END", text, re.S)
    return match.group(1) if match else ""


def _sentences_naming_a_sibling(region: str) -> list[str]:
    """Sentences in the region that name a sibling repo."""
    plain = re.sub(r"<[^>]+>", " ", region)
    out = []
    for sentence in re.split(r"(?<=[.!?])\s+", plain):
        if any(name.lower() in sentence.lower() for name in _SIBLINGS):
            out.append(" ".join(sentence.split()))
    return out


def test_the_live_region_states_no_sibling_repo_count() -> None:
    """No fetchable-and-rotting number about another repo, in the live section.

    Fix by deleting the number and pointing at
    `scripts/cross-repo-facts.py`, which answers it on demand. Do not
    "just update it" — that is what was done three times, and it rotted three
    times.
    """
    region = _live_region(ROADMAP.read_text(encoding="utf-8"))
    assert region, (
        "roadmap.html has no LIVE:BEGIN/LIVE:END markers — this check has nothing "
        "to read and would pass by testing nothing."
    )
    offending = [
        sentence
        for sentence in _sentences_naming_a_sibling(region)
        if _VOLATILE_COUNT.search(sentence)
    ]
    assert not offending, (
        "the live section states a count about another repository, which cannot "
        "be verified from this repo (CI's token is scoped to bst-sa; the siblings "
        "are private) and has already rotted three times:\n  "
        + "\n  ".join(offending)
        + "\n\nDelete the number. `uv run python scripts/cross-repo-facts.py` "
        "answers it live."
    )


def test_the_pattern_still_matches_the_shape_it_is_for() -> None:
    """A tripwire, so a narrowed pattern cannot pass by matching nothing.

    The check above is satisfied by an empty match set, so a regex that stopped
    matching would look identical to a clean page. This pins the exact sentence
    that was live on 2026-08-05.
    """
    was_live = (
        "SecB has none of that — and 10 open PRs against 0 open issues, which "
        "asks directly whether issue-native planning is a portable principle"
    )
    assert _VOLATILE_COUNT.search(was_live), (
        "the pattern no longer matches #417's own claim"
    )
    assert _sentences_naming_a_sibling(f"<p>{was_live}</p>"), "sibling detection broke"

    # And it must NOT fire on the stable facts that share the page.
    for stable in ("Stage 4 of 14", "v0.42.0", "the 3-agent loop", "27 guards"):
        assert not _VOLATILE_COUNT.search(stable), f"false positive on {stable!r}"
