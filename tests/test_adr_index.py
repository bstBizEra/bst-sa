"""The ADR index must agree with the ADRs.

`docs/adr/README.md` carries a status column. Nothing checked it against the
files, and it drifted: five of seven rows said `Proposed` for ADRs whose own
Status section said `Accepted` — including ADR-0007, whose "stay on GitHub"
decision is the reason the Gitea runner exists. A reader deciding what is
settled would have been wrong about most of the record.

This is the same defect shape as AGENTS.md naming a test that did not exist: a
document making a claim about another document, with nothing comparing the two.
The fix in both cases is to make the claim checkable rather than to correct the
instance and hope.

The parser is deliberately permissive about *format* and strict about
*agreement*: ADRs use either `**Status:** X` or a `## Status` section, and both
are read. A new ADR in a third format fails here loudly rather than being
silently skipped — a skipped ADR would recreate exactly the gap this closes.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
ADR_DIR = REPO_ROOT / "docs" / "adr"
INDEX = ADR_DIR / "README.md"

#: First word of a status line, e.g. "Accepted — Option C (doc-only fix)".
_VOCAB = ("Accepted", "Proposed", "Superseded")


def _adr_files() -> list[Path]:
    return sorted(p for p in ADR_DIR.glob("[0-9][0-9][0-9][0-9]-*.md"))


def _status_of(path: Path) -> str | None:
    """The ADR's own declared status, or None if it declares none."""
    text = path.read_text(encoding="utf-8")

    # Form 1: a bolded field, e.g. "**Status:** Accepted".
    field = re.search(r"^\*\*Status:?\*\*\s*(.+)$", text, re.M)
    if field:
        candidate = field.group(1)
    else:
        # Form 2: a "## Status" section — take its first non-blank line.
        section = re.search(r"^##+\s*Status\s*$\n((?:\s*\n)*)(.+)$", text, re.M)
        if not section:
            return None
        candidate = section.group(2)

    for word in _VOCAB:
        if candidate.strip().startswith(word):
            return word
    return None


def _index_rows() -> dict[str, str]:
    """Map ADR number -> the status the index claims for it."""
    rows: dict[str, str] = {}
    for number, status in re.findall(
        r"^\|\s*\[(\d{4})\]\([^)]+\)\s*\|[^|]*\|\s*([^|]+?)\s*\|",
        INDEX.read_text(encoding="utf-8"),
        re.M,
    ):
        rows[number] = status
    return rows


@pytest.mark.self_description
def test_every_adr_declares_a_recognised_status() -> None:
    """An ADR with no parseable status would be skipped by the agreement test."""
    unparseable = [p.name for p in _adr_files() if _status_of(p) is None]
    assert not unparseable, (
        f"ADRs with no recognised status: {unparseable}. Use '**Status:** X' or a "
        f"'## Status' section starting with one of {_VOCAB}, so the index check "
        f"cannot silently skip them."
    )


@pytest.mark.self_description
def test_every_adr_appears_in_the_index() -> None:
    on_disk = {p.name[:4] for p in _adr_files()}
    listed = set(_index_rows())
    missing = sorted(on_disk - listed)
    assert not missing, f"ADRs absent from docs/adr/README.md: {missing}"


@pytest.mark.self_description
def test_the_index_status_matches_each_adr() -> None:
    """The column is a claim about the files; it must be true."""
    rows = _index_rows()
    disagreements = []
    for path in _adr_files():
        number = path.name[:4]
        claimed = rows.get(number)
        actual = _status_of(path)
        if claimed is None or actual is None:
            continue  # covered by the two tests above
        if not claimed.startswith(actual):
            disagreements.append(
                f"{path.name}: index says {claimed!r}, file says {actual!r}"
            )

    assert not disagreements, "ADR index disagrees with the ADRs:\n  " + "\n  ".join(
        disagreements
    )


@pytest.mark.self_description
def test_the_index_lists_no_adr_that_does_not_exist() -> None:
    on_disk = {p.name[:4] for p in _adr_files()}
    phantom = sorted(set(_index_rows()) - on_disk)
    assert not phantom, f"index lists ADRs with no file: {phantom}"


@pytest.mark.self_description
@pytest.mark.parametrize("number", [p.name[:4] for p in _adr_files()])
def test_each_adr_link_in_the_index_resolves(number: str) -> None:
    text = INDEX.read_text(encoding="utf-8")
    match = re.search(rf"\|\s*\[{number}\]\(([^)]+)\)", text)
    assert match, f"ADR {number} has no link row in the index"
    assert (ADR_DIR / match.group(1)).exists(), (
        f"index links {match.group(1)!r} for ADR {number}, which does not exist"
    )
