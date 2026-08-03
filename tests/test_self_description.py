"""BST-SA's descriptions of itself must be true.

The repo invests heavily in *rules* — 30 hard rules, an objective promotion bar,
provenance citations naming the issues each rule came from. It invests almost
nothing in *perception*. Nothing checked whether what the repo says about itself
is still the case, and on 2026-08-02 an audit found that essentially none of it
was:

    README Status        said v0.35.0      · pyproject said 0.41.0
    docs/adr/README.md   said 5/7 Proposed · all seven ADRs said Accepted
    AGENTS.md:67         required a test that did not exist
    memory.md Status     described the Phase 1/2 era
    memory.md ledger     listed 11 rules   · AGENTS.md cites 16 promotions
    roadmap.html         listed four open issues, all four closed
    AGENTS.md:141        said main is protected · GitHub returns 403

Each of those was individually cheap to fix and individually invisible. The
common cause is not carelessness; it is that a written claim about the system
had no mechanical consequence, so nothing made it fail when it went stale.

These tests give the claims consequences. They are deliberately about the
repository's own account of itself rather than about behaviour — the suite
already covers behaviour well. Nothing here needs the network, so the checks
run everywhere the suite runs rather than only where a token happens to exist.

Companions elsewhere, same idea: `test_agents_md_only_names_tests_that_exist`
in test_l0_hook_gate.py, and tests/test_adr_index.py.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

_SEMVER = r"(\d+\.\d+\.\d+)"


def _read(name: str) -> str:
    return (REPO_ROOT / name).read_text(encoding="utf-8")


def _pyproject_version() -> str:
    match = re.search(rf'^version\s*=\s*"{_SEMVER}"', _read("pyproject.toml"), re.M)
    assert match, "pyproject.toml has no version — the other checks anchor on it"
    return match.group(1)


def _changelog_latest() -> str:
    """The newest version heading in CHANGELOG.md (Keep a Changelog format)."""
    match = re.search(rf"^## \[{_SEMVER}\]", _read("CHANGELOG.md"), re.M)
    assert match, "CHANGELOG.md has no '## [x.y.z]' heading"
    return match.group(1)


@pytest.mark.self_description
def test_changelog_and_pyproject_agree_on_the_current_version() -> None:
    """A release that bumps one and not the other leaves two answers to 'what version is this'."""
    assert _changelog_latest() == _pyproject_version(), (
        f"CHANGELOG's newest entry is {_changelog_latest()} but pyproject says "
        f"{_pyproject_version()}. One of them is wrong about what shipped."
    )


@pytest.mark.self_description
def test_the_readme_status_names_the_current_version() -> None:
    """README is the entry point; a stale version there misleads first.

    It sat at v0.35.0 for six releases — through the entire M-mission era —
    because nothing tied the sentence to the number it was describing.
    """
    status = re.search(
        r"^## Status\s*$(.+?)(?=^## |\Z)", _read("README.md"), re.M | re.S
    )
    assert status, "README.md has no '## Status' section"
    versions = set(re.findall(_SEMVER, status.group(1)))
    current = _pyproject_version()
    assert current in versions, (
        f"README's Status section names {sorted(versions) or 'no version'}, but the "
        f"project is at {current}. Update the section, or the first thing a reader "
        f"learns about this repo will be wrong."
    )


@pytest.mark.self_description
def test_the_memory_status_names_the_current_version() -> None:
    """memory.md's Status is what an agent reads to learn 'where are we'.

    It described Phase 1/2 and 'L0 enforcement in progress' long after both were
    done — so an agent orienting itself started from a state the project had left
    months earlier. That is the most expensive place in the repo to be stale.
    """
    status = re.search(
        r"^## Status\s*$(.+?)(?=^## |\Z)", _read("memory.md"), re.M | re.S
    )
    assert status, "memory.md has no '## Status' section"
    versions = set(re.findall(_SEMVER, status.group(1)))
    current = _pyproject_version()
    assert current in versions, (
        f"memory.md's Status names {sorted(versions) or 'no version'}, but the project "
        f"is at {current}. An agent reading this to orient itself would start from the "
        f"wrong place."
    )


def _promoted_rule_titles() -> list[str]:
    """Bolded titles of AGENTS.md rules that cite a promotion trigger."""
    return re.findall(
        r"^- (?:\S+ )?\*\*(.+?)\*\*.*?Promoted (?:under|from)", _read("AGENTS.md"), re.M
    )


def _ledger_rows() -> list[str]:
    """Rule names listed in memory.md's 'Promoted rules ledger' table."""
    rows: list[str] = []
    inside = False
    for line in _read("memory.md").splitlines():
        if line.startswith("## Promoted rules ledger"):
            inside = True
            continue
        if inside and line.startswith("## "):
            break
        if (
            inside
            and line.startswith("| ")
            and "---" not in line
            and not line.startswith("| Rule")
        ):
            rows.append(line.split("|")[1].strip())
    return rows


@pytest.mark.self_description
def test_the_promoted_rules_ledger_covers_every_promotion() -> None:
    """The ledger claims to mirror AGENTS.md — "all in AGENTS.md" is its own heading.

    It drifted to 11 rows against 16 promotions, so the record of *why* five rules
    exist lived only in the rule text. The bar (>=3 applications, 2 recurrences,
    1 revert) is only auditable if every promotion is actually written down.

    Counts rather than titles: the ledger abbreviates names, and a fuzzy title
    match would fail for cosmetic edits and pass for a genuinely missing row —
    exactly backwards. The message carries both lists so a mismatch is actionable.
    """
    promotions = _promoted_rule_titles()
    rows = _ledger_rows()
    assert len(rows) == len(promotions), (
        f"memory.md's ledger has {len(rows)} rows but AGENTS.md cites "
        f"{len(promotions)} promotions.\n"
        f"  AGENTS.md: {[t[:60] for t in promotions]}\n"
        f"  ledger:    {rows}"
    )
