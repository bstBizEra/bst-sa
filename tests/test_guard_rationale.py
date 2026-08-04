"""A scope-guard allowlist entry added on this branch must carry a reason.

The guards worked. On the PR #402/#406 branch `test_no_unrelated_modifications`
fired **nine times** and caught a real problem every time — including
`fix_mcp_gitea_tokens.sh`, a `one_time_fix: true` script the triage had said to
delete, swept in by `git add -A -- scripts tests`. Each time, the response was a
script that appended the whole diff to every intersecting `expected` set without
reading it. That is what let the bad file through: not a missing check, but an
automated answer to a check that was working.

Widening an allowlist is the act the guard exists to make deliberate. **The
friction is the check.** Automating it kept the ceremony and removed the
property.

So this asserts the one thing that cannot be automated away: an entry that is new
relative to `origin/main` must be preceded by a comment. A human — or an agent —
adding a path has to say why, in the file, next to it. A 276-line bulk append
becomes 276 lines of rationale, which nobody writes by accident.

Deliberately NOT asserted: that every existing entry is commented. Hundreds
predate this and many sit under group comments that cover a run of related paths.
That style is fine and is preserved — a comment covers the contiguous block of
new entries beneath it, exactly as the existing ones do.

Filed as #404. This is option 2 of the four sketched there; the others (leaving
it, anchoring on diff shape, replacing enumeration with a rule) remain open for
the rrr, and this does not foreclose them.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
GUARD_FN = "def test_no_unrelated_modifications"

#: Matches an allowlist line: leading indent, a quoted path, a comma, and
#: optionally a trailing comment.
#:
#: The trailing part is not cosmetic. The first version anchored on ``,\s*$``, so
#: ``"src/x.py",  # anything`` did not parse as an entry AT ALL — invisible to
#: the rationale check below *and* to the non-empty tripwire at the bottom. A
#: bulk-append script emitting one trailing token per line would have defeated
#: both at once, which is the exact adversary #404 describes.
_ENTRY = re.compile(r'^\s*"([^"]+)",\s*(?:#.*)?$')
_COMMENT = re.compile(r"^\s*#")


def _defines_guard(text: str) -> bool:
    """True only for a real definition, not a mention.

    This file names the function in a constant; matching on substring would make
    the checker consider itself a guard and then report its own empty allowlist.
    """
    return any(line.startswith(GUARD_FN) for line in text.splitlines())


def _guard_files() -> list[Path]:
    return sorted(
        p
        for p in (REPO_ROOT / "tests").glob("test_*.py")
        if _defines_guard(p.read_text(encoding="utf-8"))
    )


def _expected_block(text: str) -> list[str]:
    """The lines of the guard's ``expected = { … }`` literal, or []."""
    lines = text.splitlines()
    # Anchor on the guard function, not the first "expected = {" in the file:
    # test_maw_templates.py has an unrelated role->banner dict by that name
    # earlier on, and taking it would silently check the wrong literal.
    try:
        guard_at = next(i for i, line in enumerate(lines) if line.startswith(GUARD_FN))
        start = next(
            i
            for i, line in enumerate(lines[guard_at:], start=guard_at)
            if line.strip().startswith("expected = {")
        )
    except StopIteration:
        return []
    for offset, line in enumerate(lines[start + 1 :], start=start + 1):
        if line.strip() == "}":
            return lines[start + 1 : offset]
    return []


def _entries(block: list[str]) -> set[str]:
    return {m.group(1) for line in block if (m := _ENTRY.match(line))}


def _on_main(path: Path) -> str:
    """The file as `origin/main` has it; '' if absent there."""
    result = subprocess.run(
        ["git", "show", f"origin/main:{path.relative_to(REPO_ROOT)}"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    return result.stdout if result.returncode == 0 else ""


def _uncommented_new_entries(path: Path) -> list[str]:
    """New-vs-main entries not covered by a comment that is ALSO new.

    A comment covers every consecutive new entry beneath it, matching the group
    style the guards already use. Two things do NOT count as cover:

    * a pre-existing entry — it cannot lend its comment to something added
      later, because that comment was written about something else;
    * a **pre-existing comment**. The first version stopped at any comment at
      all, so appending under an existing one passed silently. Verified: five
      uncommented paths appended at the end were caught; the same five inserted
      directly beneath an existing comment line returned ``[]``. Choosing the
      insertion point defeated the whole check, and a bulk-append script picks
      its insertion point for free.

    Copying an existing comment's text verbatim would still pass. That is
    forgery rather than momentum, and this check is aimed at momentum.
    """
    current = path.read_text(encoding="utf-8")
    block = _expected_block(current)
    if not block:
        return []
    on_main = _expected_block(_on_main(path))
    new = _entries(block) - _entries(on_main)
    if not new:
        return []
    old_comments = {line.strip() for line in on_main if _COMMENT.match(line)}

    offending: list[str] = []
    for index, line in enumerate(block):
        match = _ENTRY.match(line)
        if not match or match.group(1) not in new:
            continue
        for above in reversed(block[:index]):
            if not above.strip():
                continue
            if _COMMENT.match(above):
                if above.strip() not in old_comments:
                    break  # covered by a comment written for this change
                offending.append(match.group(1))  # pre-existing comment
                break
            prior = _ENTRY.match(above)
            if prior and prior.group(1) in new:
                continue  # same new group; keep looking for its comment
            offending.append(match.group(1))
            break
        else:
            offending.append(match.group(1))  # nothing above it at all
    return offending


@pytest.mark.skipif(not _guard_files(), reason="no scope guards in this checkout")
@pytest.mark.parametrize("guard", _guard_files(), ids=lambda p: p.name)
def test_new_allowlist_entries_carry_a_reason(guard: Path) -> None:
    """Adding a path to a guard must be a sentence someone wrote, not a diff dump."""
    if not _on_main(guard):
        pytest.skip("guard is new on this branch; nothing to compare against")

    offending = _uncommented_new_entries(guard)
    assert not offending, (
        f"{guard.name} gained allowlist entries with no comment explaining them:\n  "
        + "\n  ".join(offending)
        + "\n\nA guard allowlist entry that carries no reason cannot be reviewed, and "
        "an entry nobody reviews is not a guard. Add a comment above the new "
        "path(s) saying what they are and why this branch adds them. See #404."
    )


def test_the_parser_finds_the_guard_allowlists() -> None:
    """Guards against this whole check silently degrading into a no-op.

    If the guard files are ever restructured so `expected = {` no longer parses,
    every check above would pass by finding nothing — the vacuous-pass failure
    this repository has now hit twice (AGENTS.md:67's missing test, and W4's
    unsatisfiable proxy). Assert the parser still sees real data.
    """
    guards = _guard_files()
    assert guards, "no scope guards found — has test_no_unrelated_modifications moved?"
    parsed = {
        g.name: len(_entries(_expected_block(g.read_text(encoding="utf-8"))))
        for g in guards
    }
    empty = [name for name, count in parsed.items() if count == 0]
    assert not empty, (
        f"these guards parsed to an EMPTY allowlist, so the rationale check would "
        f"never fire for them: {empty}"
    )


# ── Regression cases from the #419-era REV audit ────────────────────────────────
# An independent reviewer drove this parser against synthetic diffs and found two
# ways past it. Both are pinned here because each was invisible to the suite: the
# check reported success while doing nothing.


def _offenders(block: list[str], on_main: list[str]) -> list[str]:
    """Run the cover rule over explicit blocks — no file, no git."""
    new = _entries(block) - _entries(on_main)
    old_comments = {line.strip() for line in on_main if _COMMENT.match(line)}
    found: list[str] = []
    for index, line in enumerate(block):
        match = _ENTRY.match(line)
        if not match or match.group(1) not in new:
            continue
        for above in reversed(block[:index]):
            if not above.strip():
                continue
            if _COMMENT.match(above):
                if above.strip() not in old_comments:
                    break
                found.append(match.group(1))
                break
            prior = _ENTRY.match(above)
            if prior and prior.group(1) in new:
                continue
            found.append(match.group(1))
            break
        else:
            found.append(match.group(1))
    return found


_ON_MAIN = [
    "    # the L0 fence files",
    '    "src/l0/shim.py",',
    '    "src/l0/halt.py",',
]


def test_an_existing_comment_does_not_cover_an_entry_added_under_it() -> None:
    """Choosing the insertion point used to defeat the check entirely."""
    tampered = [
        "    # the L0 fence files",
        '    "src/sneaked_in.py",',  # slipped under a comment about something else
        '    "src/l0/shim.py",',
        '    "src/l0/halt.py",',
    ]
    assert _offenders(tampered, _ON_MAIN) == ["src/sneaked_in.py"]


def test_a_new_comment_still_covers_the_block_beneath_it() -> None:
    """The fix must not break the legitimate group style the guards use."""
    honest = _ON_MAIN + [
        "    # W7: the new warden's files, added deliberately",
        '    "scripts/w7.py",',
        '    "tests/test_w7.py",',
    ]
    assert _offenders(honest, _ON_MAIN) == []


def test_an_entry_with_a_trailing_token_is_still_seen() -> None:
    """Invisible entries are worse than uncommented ones — they defeat the tripwire too.

    `"path",  # anything` failed to parse as an entry at all, so it counted
    neither as something needing a reason nor toward the non-empty assertion
    that stops this whole file degrading into a no-op.
    """
    assert _ENTRY.match('    "src/x.py",  # trailing') is not None
    assert _ENTRY.match('    "src/x.py",').group(1) == "src/x.py"
    sneaky = _ON_MAIN + ['    "src/sneaked_in.py",  # noqa']
    assert _offenders(sneaky, _ON_MAIN) == ["src/sneaked_in.py"]
