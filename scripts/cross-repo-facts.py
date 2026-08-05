#!/usr/bin/env python3
"""Fetch live facts about sibling repositories, so nobody transcribes them.

Phase 0 of #417. The exercise's own framing has now been wrong three times about
the same two numbers — the issue body said SecB had 10 open PRs, a later comment
said 9, and a live read on 2026-08-05 returned 16. `roadmap.html` still carried
the 10. Nobody was careless; a human copied a number into prose, and prose has
no mechanism.

**This script does not check anything.** It fetches and prints, so the number a
document would have quoted can be read at the moment it is needed instead of
being frozen into a sentence. The companion check —
`tests/test_cross_repo_claims.py` — enforces the other half: that the volatile
numbers are not written into the page at all.

Why the split, and why no CI test fetches these
-----------------------------------------------

CI cannot verify a sibling-repo claim. `.github/workflows/ci.yml` grants
`secrets.GITHUB_TOKEN`, the per-job installation token, scoped to
**bstBizEra/bst-sa only** — and SecB, bstAH and bOPEN are all private. A test
calling `gh pr list --repo bstBizEra/SecB` in CI gets a 404, and a fetch helper
that swallows errors (as `cli.py:_run_status` does) would turn that 404 into an
empty list and a vacuous pass. That is the precise failure
`test_roadmap_truthfulness.py` was written to avoid.

So verification is impossible in CI and prohibition is not. The rule that can be
enforced everywhere is *do not write a number you cannot check*, and this script
exists so that not-writing-it costs nothing.

Usage
-----
    uv run python scripts/cross-repo-facts.py
    uv run python scripts/cross-repo-facts.py --repo bstBizEra/SecB

Exit: 0 if every repo answered; 1 if any did not. An unreachable repo is a
failure, not a blank row — "I could not ask" must never render as "the answer
is zero".
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys

#: Siblings this repo's documents have made claims about. `bMAW` is deliberately
#: absent: it does not exist on GitHub (verified 2026-08-05), and listing a repo
#: that cannot answer would make the failure row permanent and therefore ignored.
DEFAULT_REPOS = (
    "bstBizEra/SecB",
    "bstBizEra/bstAH",
    "bstBizEra/bOPEN",
)


def _gh_count(repo: str, kind: str) -> int | None:
    """Open `kind` ("pr" | "issue") in `repo`, or None if GitHub did not answer.

    None is not zero. Every caller must keep them distinct — collapsing them is
    how a credential failure becomes a confident "0 open PRs".
    """
    result = subprocess.run(
        [
            "gh",
            kind,
            "list",
            "--repo",
            repo,
            "--state",
            "open",
            "--limit",
            "500",
            "--json",
            "number",
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    if result.returncode != 0:
        return None
    try:
        return len(json.loads(result.stdout))
    except (json.JSONDecodeError, TypeError):
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--repo",
        action="append",
        dest="repos",
        help="repo slug; repeatable. Defaults to the known siblings.",
    )
    args = parser.parse_args(argv)
    repos = tuple(args.repos) if args.repos else DEFAULT_REPOS

    print(f"{'repo':<24} {'open PRs':>9} {'open issues':>12}")
    unreachable = []
    for repo in repos:
        prs = _gh_count(repo, "pr")
        issues = _gh_count(repo, "issue")
        if prs is None or issues is None:
            unreachable.append(repo)
            print(f"{repo:<24} {'UNREACHABLE':>9} {'—':>12}")
            continue
        print(f"{repo:<24} {prs:>9} {issues:>12}")

    if unreachable:
        print(
            f"\ncould not read: {', '.join(unreachable)} — these are private, so "
            "this needs an account with access. Nothing above is a zero for them.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
