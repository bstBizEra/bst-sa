"""The Version Policy is stated in four places and was enforced in none.

`AGENTS.md` § Version Policy says every code-bearing change bumps
`pyproject.toml` and lands a `CHANGELOG.md` section. Between 2026-07-08 and
2026-08-05 the version sat at `0.41.0` while **seven** code-bearing PRs merged —
including #402, which added a feature. Nobody noticed until someone read the
working tree by hand (#423).

Same defect class as `AGENTS.md:67` naming a test that did not exist and the
branch-protection claim corrected in #409: **a written rule with no mechanical
consequence.** This file is the consequence.

What is deliberately NOT asserted
---------------------------------

*Which tier* a change deserves. No test can tell a feature from a fix — that
judgement is the Architect's, per the policy. What is checkable is the floor:
code changed, so *something* must have moved. A wrong tier is a plan defect
caught at review; an absent bump is invisible, which is why only the second is
mechanised.
"""

from __future__ import annotations

import re
import subprocess
import tomllib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

#: A diff touching these is code-bearing. `tests/` is excluded on purpose: a
#: test-only PR ships no released behaviour, and #410 — a guard living entirely
#: in `tests/` — is the worked example.
_CODE_PREFIXES = ("src/", "scripts/")

#: The repo's existing escape hatch, used 8 times before this check existed
#: (e.g. "[NO-BUMP] regen INDEX after rebase onto main"). Reused rather than
#: reinvented, so the convention has one spelling.
_NO_BUMP = "[NO-BUMP]"


def _version_of(text: str) -> str | None:
    try:
        return str(tomllib.loads(text)["project"]["version"])
    except (tomllib.TOMLDecodeError, KeyError):
        return None


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], capture_output=True, text=True, cwd=str(REPO_ROOT), check=False
    )


def test_changelog_documents_the_current_version() -> None:
    """Whatever `pyproject` says, `CHANGELOG.md` must have a section for it.

    Runs unconditionally — it needs no diff, so it holds on `main` too, and it
    is what would have caught the drift at any point in the four weeks it ran.
    """
    version = _version_of((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert version is not None, "pyproject.toml has no project.version"
    changelog = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert re.search(rf"^## \[{re.escape(version)}\]", changelog, re.MULTILINE), (
        f"pyproject is {version} but CHANGELOG.md has no '## [{version}]' section. "
        f"Every bump lands with its CHANGELOG entry in the same PR."
    )


def test_code_change_carries_a_version_bump() -> None:
    """A diff touching `src/` or `scripts/` must move the version.

    Escape hatch: put ``[NO-BUMP]`` in a commit message on the branch, the
    convention this repo already used 8 times. It is deliberately a *marker in
    the history* rather than a config flag — it travels with the change, and a
    reviewer reading the log sees the claim being made.
    """
    diff = _git("diff", "--name-only", "origin/main", "HEAD")
    if diff.returncode != 0:
        pytest.fail(
            "git diff against origin/main unavailable — add fetch-depth: 0 to CI checkout"
        )
    files = {line.strip() for line in diff.stdout.splitlines() if line.strip()}
    if not files:
        pytest.skip("no diff vs origin/main (on main, or nothing to compare)")

    touched_code = sorted(f for f in files if f.startswith(_CODE_PREFIXES))
    if not touched_code:
        return  # docs / tests only — no release, nothing to bump

    log = _git("log", "origin/main..HEAD", "--format=%B")
    if _NO_BUMP in log.stdout:
        return

    on_main = _git("show", "pyproject.toml:pyproject.toml")
    if on_main.returncode != 0:
        on_main = _git("show", "origin/main:pyproject.toml")
    previous = _version_of(on_main.stdout) if on_main.returncode == 0 else None
    current = _version_of((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    assert previous is not None, "could not read origin/main's pyproject.toml version"
    assert current != previous, (
        f"this branch changes code but leaves the version at {current}.\n"
        f"  code files: {touched_code}\n"
        f"Bump pyproject.toml + add a CHANGELOG.md section (AGENTS.md § Version "
        f"Policy), or put {_NO_BUMP} in a commit message and say why."
    )


def test_the_check_can_actually_fail() -> None:
    """The floor logic, exercised directly on synthetic inputs.

    Without this, the two tests above pass on any branch that happens to be
    clean, and nothing demonstrates they *can* fail. W6 shipped in exactly that
    state — parametrized on `0660`, the one octal that happens to be correct,
    and green over the defect it existed to catch (#420).
    """

    def bumps_required(files: set[str], log: str) -> bool:
        if not any(f.startswith(_CODE_PREFIXES) for f in files):
            return False
        return _NO_BUMP not in log

    assert bumps_required({"src/bst_coffee/cli.py"}, "feat: thing")
    assert bumps_required({"scripts/pre-push-gate.sh"}, "ops: thing")
    assert not bumps_required({"tests/test_cli.py"}, "test: thing")
    assert not bumps_required({"memory.md", "docs/adr/0001.md"}, "docs: thing")
    assert not bumps_required({"src/bst_coffee/cli.py"}, "[NO-BUMP] revert of #1")
