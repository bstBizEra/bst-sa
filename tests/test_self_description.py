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
import subprocess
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


# ── The frozen Progress_Log (DEC-PROGRESS-LOG-001) ──────────────────────────────
# docs/governance/Progress_Log.md is a legacy changelog bstSA declined to adopt.
# It is kept for its history and frozen. "Frozen" is a claim the file makes about
# itself, so by this file's own thesis it needs a consequence: the marker must
# still be there, and the file must not have quietly grown new entries.

#: The last entry written before the log was frozen.
FREEZE_DATE = "2026-07-08"
PROGRESS_LOG = "docs/governance/Progress_Log.md"

#: The log uses TWO entry formats, and the bracket form is the majority one:
#:      '## 2026-07-08 — …'            section heading      (6 entries)
#:      '[2026-06-28T00:17Z] …'        timestamp line      (15 entries)
#: some of the latter bold-wrapped ('**[2026-06-27T16:15Z] …'). Anchored at line
#: start so inline mentions inside an entry *body* — "expires 2026-06-27T18:57Z"
#: on a '- ' bullet — are not miscounted as entries. `[ \t]*` rather than `\s*`
#: so the pattern cannot run across a newline and merge two lines into one match.
_LOG_ENTRY = re.compile(r"^[ \t]*(?:## |\*{0,2}\[)(\d{4}-\d{2}-\d{2})", re.M)

#: Entries present at the freeze: 6 headings + 15 timestamps. Pinned as a FLOOR,
#: not as "some dates parsed". The first version of this check matched only the
#: '## ' form, so it found 6 of 21 — non-empty, green, and blind to the format
#: most of the file is written in. An append in the house style would have sailed
#: through. A floor makes any future narrowing of the pattern fail loudly instead
#: of quietly guarding less, which is the failure mode this whole file exists for.
FROZEN_ENTRY_COUNT = 21

#: A tracked file citing a doc that no clone contained is the defect that got
#: these three files committed. Keep the citations resolving. (path -> cited doc)
_CITATIONS = {
    "scripts/refresh-gitea-mirror.meta.yaml": PROGRESS_LOG,
    "knowledge/playbooks/spec-delta-steering.md": (
        "docs/research/loop-engineering-ng-2026-07.md"
    ),
}


@pytest.mark.self_description
def test_the_progress_log_still_declares_itself_frozen() -> None:
    """Strip the header and the file reads as an official, current log again.

    It sits in docs/governance/ next to the authoritative standards, so the
    header is the only thing distinguishing "preserved history" from "the record
    of what we do". That makes it worth a check rather than trust.
    """
    text = _read(PROGRESS_LOG)
    assert "FROZEN" in text.split("\n\n")[0], (
        f"{PROGRESS_LOG} no longer opens with its FROZEN marker. Without it the "
        f"file reads as a current, official log of bstSA work, which it is not — "
        f"see DEC-PROGRESS-LOG-001."
    )
    assert "memory.md" in text[:2000], (
        f"{PROGRESS_LOG}'s header must name memory.md as the canonical record. "
        f"Saying a file is not canonical without saying what is leaves a reader "
        f"nowhere to go."
    )


@pytest.mark.self_description
def test_the_progress_log_gained_no_entries_after_the_freeze() -> None:
    """ "Do not append" is only true until someone appends.

    Checks the dates rather than a content hash: a hash would fail on a typo fix
    and catch nothing this misses. A new dated entry is the actual violation.

    Both entry formats are matched. Covering only the '## ' headings — as the
    first version of this did — enforced the freeze against 6 of 21 entries and
    left the log's dominant '[…T…]' style unguarded, so an append written the way
    the file is mostly written would have passed in silence.
    """
    dates = _LOG_ENTRY.findall(_read(PROGRESS_LOG))
    assert len(dates) >= FROZEN_ENTRY_COUNT, (
        f"parsed {len(dates)} dated entries from {PROGRESS_LOG}, but it held "
        f"{FROZEN_ENTRY_COUNT} when frozen. Entries cannot go down in a frozen "
        f"file, so the pattern has stopped seeing some of them and this check is "
        f"now guarding less than it claims. Fix the pattern, not the number."
    )
    after = sorted({d for d in dates if d > FREEZE_DATE})
    assert not after, (
        f"{PROGRESS_LOG} is frozen at {FREEZE_DATE} but carries entries dated "
        f"{after}. New work is recorded in memory.md (an `rrr` entry) and the "
        f"issue trail, not here — see DEC-PROGRESS-LOG-001."
    )


@pytest.mark.self_description
@pytest.mark.parametrize(("citing", "cited"), sorted(_CITATIONS.items()))
def test_docs_cited_by_tracked_files_exist(citing: str, cited: str) -> None:
    """These three docs were untracked for a month while tracked files cited them.

    So the citations pointed at nothing in any clone, and nothing said so. This
    is that gap closed for the two known citations.
    """
    assert cited in _read(citing), (
        f"{citing} no longer cites {cited}; drop the pair from _CITATIONS rather "
        f"than leaving a check that passes by testing nothing."
    )
    assert (REPO_ROOT / cited).exists(), (
        f"{citing} cites {cited}, which does not exist. A tracked file pointing "
        f"at an absent doc is how these records went a month unnoticed."
    )


# --- The general form of the same rule (#421) ---
#
# The two pairs above are hardcoded, which is the right scope for one PR and the
# wrong scope for the problem: the general form is "any tracked file citing a
# repo-relative doc path that is not in the index."
#
# The general form was MEASURED before being built, because #421 asked for that
# explicitly. Scanning every tracked file for every path-shaped string finds 6802
# candidates and 160 apparent breaks — of which **160 are false positives**:
# 86% are synthetic filenames in pytest fixtures, the rest are placeholders
# (`docs/adr/NNNN-kebab-title.md`), deliberate anti-examples, retired prototypes
# described AS retired, and gitignored `keys/` scripts. A checker shipping with a
# 160-entry suppression list would be maintained into meaninglessness long before
# its first true positive.
#
# So the scope is the narrow variant that actually pays: **`.md` paths cited from
# `.md` or `.meta.yaml` files, excluding `tests/`.** Measured: 157 occurrences,
# 8 apparent breaks, all from 2 causes → a 2-entry allowlist. It is also the only
# variant that catches the original bug, which was a BARE path in a `.meta.yaml`
# — a markdown-link-only rule provably misses it.

#: Directories a repo-relative citation can start with.
_CITE_ROOTS = (
    "docs/",
    "knowledge/",
    "scripts/",
    "src/",
    "con_agents/",
    "spikes/",
    ".github/",
)

_CITE_PATTERN = re.compile(
    r"(?<![\w/.-])((?:"
    + "|".join(re.escape(r) for r in _CITE_ROOTS)
    + r")[\w./-]+\.md)"
)

#: Paths that are cited on purpose and are not expected to resolve. Each needs a
#: reason — an unexplained entry here turns the check back into decoration.
_CITE_ALLOWED = {
    # The ADR filename convention, quoted as a template in every ADR header and
    # in the index. There is no file called NNNN and there should not be.
    "docs/adr/NNNN-kebab-title.md",
    # DEC-STAGE-020 documents a RENAME. Naming the pre-rename path is the point
    # of the sentence; if it resolved, the rename would not have happened.
    "docs/governance/stage-17-19-optional-extensions.md",
    # URE-Loop v0.9 §7's own filename template, inside a vendored mermaid block.
    # Same class as the NNNN entry above: a convention quoted as a convention.
    # It is upstream text, so it is allowlisted rather than edited — a vendored
    # source that has been "fixed" to satisfy a local check is no longer a source.
    "docs/adr/000X-short-slug.md",
}


def _tracked_files() -> list[str]:
    result = subprocess.run(
        ["git", "ls-files"], capture_output=True, text=True, cwd=str(REPO_ROOT)
    )
    return result.stdout.split() if result.returncode == 0 else []


@pytest.mark.self_description
def test_every_md_path_cited_from_docs_resolves() -> None:
    """A doc citing a doc that no clone contains, generalised past the two pairs.

    `tests/` is excluded because that is where 86% of the false positives live:
    guard allowlists and fixture data are full of path-shaped strings that were
    never citations. Excluding it is not laziness — including it is what makes
    the general form unusable.
    """
    citers = [
        f
        for f in _tracked_files()
        if not f.startswith("tests/")
        and (f.endswith(".md") or f.endswith(".meta.yaml"))
    ]
    assert citers, "no citing files found — the scan is testing nothing"

    broken: list[str] = []
    scanned = 0
    for path in citers:
        try:
            text = (REPO_ROOT / path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for number, line in enumerate(text.splitlines(), 1):
            for match in _CITE_PATTERN.finditer(line):
                cited = match.group(1)
                scanned += 1
                if cited in _CITE_ALLOWED:
                    continue
                if not (REPO_ROOT / cited).exists():
                    broken.append(f"{path}:{number} cites {cited}")

    assert scanned >= 100, (
        f"only {scanned} citations scanned; the pattern has narrowed to near-nothing "
        f"and would pass by checking almost none of the repo (measured 157 at "
        f"the time of writing)."
    )
    assert not broken, (
        "these tracked docs cite paths that do not exist:\n  "
        + "\n  ".join(sorted(broken))
        + "\n\nEither the doc moved and the citation should follow it, or the "
        "citation is deliberate — in which case add it to _CITE_ALLOWED with a "
        "reason, the way the two existing entries carry theirs."
    )
