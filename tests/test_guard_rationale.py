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
relative to `origin/main` must carry a written reason — above it, or trailing on
its own line. A 276-line bulk append becomes 276 lines of rationale, which nobody
writes by accident.

"A reason" is not decidable, so what is actually enforced is a floor a script
does not clear: prose of at least six words that is not a near-copy of a comment
already on `origin/main`. Three earlier versions each accepted something no human
would type — any comment at all, then any *new* comment, then any comment one
byte from an existing one — and every one of those was found by a reviewer who
had not written it, never by the author.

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


#: A covering comment must clear this much prose. The point is not that six
#: words are meaningful — it is that a bare hash, a lint-suppression token, or a
#: bare digit are not, and those are what a bulk-append script emits when a
#: check demands "a comment".
_MIN_WORDS = 6
_MIN_CHARS = 30


def _normalise(text: str) -> str:
    """Comment text reduced to what a near-copy cannot vary.

    Adding a full stop, doubling a space or changing case turns a pre-existing
    comment into a "new" one under naive equality — which reduced the whole rule
    to *differ from an existing comment by one byte*, free for a script.

    ``\\w`` rather than ``[a-z0-9]``: the ASCII-only form collapsed every
    non-Latin comment to the empty string, so any two of them compared equal to
    each other and to nothing else — a Cyrillic or Thai comment could never
    collide with an existing one and always passed.
    """
    return re.sub(r"[^\w]", "", text.lower(), flags=re.UNICODE)


def _comment_forms(block: list[str]) -> set[str]:
    """Every normalised shape a pre-existing comment can be reused in.

    Three of them, because the rule has been bypassed through each:

    * each comment **line** on its own;
    * each contiguous **run** of comment lines, joined. Storing only lines meant
      a two-line pre-existing block never matched the joined prose it produced,
      so it lent cover to anything pasted beneath it. That reopened the bypass on
      **27 of 27** guards — every real guard has a multi-line comment block;
    * each **trailing** comment on an entry line. Those never matched the
      leading-hash pattern, so copying one verbatim onto a new entry passed.
    """
    forms: set[str] = set()
    run: list[str] = []
    for line in [*block, ""]:
        if _COMMENT.match(line):
            run.append(line)
            forms.add(_normalise(re.sub(r"^\s*#+", "", line)))
            continue
        if run:
            forms.add(
                _normalise(" ".join(re.sub(r"^\s*#+", "", x).strip() for x in run))
            )
            run = []
        trailing = re.search(r"#(.*)$", line) if _ENTRY.match(line) else None
        if trailing:
            forms.add(_normalise(trailing.group(1)))
    forms.discard("")
    return forms


def _all_guard_comment_forms() -> set[str]:
    """Pre-existing comment shapes across EVERY guard, not just this one.

    27 guards share a house style, so a per-file set let a bulk-append script
    lift a ready-made "reason" from the guard next door. Computed once.
    """
    global _ALL_FORMS
    if _ALL_FORMS is None:
        _ALL_FORMS = set()
        for guard in _guard_files():
            _ALL_FORMS |= _comment_forms(_expected_block(_on_main(guard)))
    return _ALL_FORMS


_ALL_FORMS: set[str] | None = None


def _rationale_ok(comment_lines: list[str], old_normalised: set[str]) -> bool:
    """Does this contiguous comment block read as a reason written for this change?"""
    prose = " ".join(
        re.sub(r"^\s*#+", "", line).strip() for line in comment_lines
    ).strip()
    if len(prose) < _MIN_CHARS or len(prose.split()) < _MIN_WORDS:
        return False
    return _normalise(prose) not in old_normalised


def _uncommented_new_entries(path: Path) -> list[str]:
    """New-vs-main entries not covered by a reason written for this change.

    A comment covers every consecutive new entry beneath it, matching the group
    style the guards already use. A trailing comment on the entry line covers
    that entry alone. To count as cover, the text must:

    * not be a **pre-existing comment**, nor a near-copy of one. Naive equality
      let ``existing text.`` — one added full stop — pass;
    * clear a prose floor. Requiring merely "a comment" was satisfied by ``#``,
      ``# noqa``, and a script emitting ``# 0``, ``# 1``, … above each path.

    A **pre-existing entry** never lends its comment to something added later,
    because that comment was written about something else.

    What this does NOT do, stated so the next reader does not over-trust it:
    it cannot tell a reason from six plausible words. Someone determined to
    forge one will. The target is **momentum** — the automated bulk append that
    put a `one_time_fix` script into #402 — and momentum does not compose
    sentences. Every loosening found so far (any comment; any *new* comment;
    any comment one byte off) was a version of this check accepting something
    no human would have typed.
    """
    current = path.read_text(encoding="utf-8")
    block = _expected_block(current)
    if not block:
        return []
    on_main = _expected_block(_on_main(path))
    new = _entries(block) - _entries(on_main)
    if not new:
        return []
    old_normalised = _comment_forms(on_main) | _all_guard_comment_forms()

    offending: list[str] = []
    for index, line in enumerate(block):
        match = _ENTRY.match(line)
        if not match or match.group(1) not in new:
            continue
        trailing = re.search(r"#(.*)$", line)
        if trailing and _rationale_ok(["#" + trailing.group(1)], old_normalised):
            continue  # the entry carries its own reason
        run: list[str] = []
        for above in reversed(block[:index]):
            if not above.strip():
                if run:
                    break  # a blank line ENDS the covering block
                continue
            if _COMMENT.match(above):
                run.insert(0, above)
                continue  # keep gathering a multi-line rationale block
            if run:
                break
            prior = _ENTRY.match(above)
            if prior and prior.group(1) in new:
                continue  # same new group; keep looking for its comment
            break
        if not run or not _rationale_ok(run, old_normalised):
            offending.append(match.group(1))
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
    """Run the shipped cover rule over explicit blocks — no file, no git.

    This is a SECOND implementation of `_uncommented_new_entries`, and it drifted
    once already: when the shipped rule started collecting multi-line and trailing
    comment forms, this still built a per-line set, so the new regression cases
    failed here while the real code was correct. A helper that disagrees with the
    code it stands in for makes the tests prove nothing about what ships.
    `test_the_helper_matches_the_shipped_rule` below pins them together.
    """
    new = _entries(block) - _entries(on_main)
    old_normalised = _comment_forms(on_main)
    found: list[str] = []
    for index, line in enumerate(block):
        match = _ENTRY.match(line)
        if not match or match.group(1) not in new:
            continue
        trailing = re.search(r"#(.*)$", line)
        if trailing and _rationale_ok(["#" + trailing.group(1)], old_normalised):
            continue
        run: list[str] = []
        for above in reversed(block[:index]):
            if not above.strip():
                if run:
                    break  # a blank line ENDS the covering block
                continue
            if _COMMENT.match(above):
                run.insert(0, above)
                continue
            if run:
                break
            prior = _ENTRY.match(above)
            if prior and prior.group(1) in new:
                continue
            break
        if not run or not _rationale_ok(run, old_normalised):
            found.append(match.group(1))
    return found


_ON_MAIN = [
    "    # the L0 fence files, kept together because they move as a unit",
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


@pytest.mark.parametrize(
    ("cover", "caught"),
    [
        ("    #", True),  # a bare hash satisfied "has a comment above it"
        ("    # noqa", True),
        ("    # 0", True),  # what a script emits when told to write one per line
        (_ON_MAIN[0], True),  # verbatim copy of an existing comment
        (_ON_MAIN[0] + ".", True),  # …one full stop away
        (_ON_MAIN[0].replace("files", "files "), True),  # …one space away
        ("    # W7 warden: its checker and regression cases land together", False),
    ],
)
def test_the_cover_must_be_prose_written_for_this_change(
    cover: str, caught: bool
) -> None:
    """Every one of these passed some earlier version of this check.

    The rule went: any comment → any *new* comment → any comment one byte off.
    Each loosening was found by someone other than the author, and each accepted
    something no human would have typed. Six words and thirty characters is not
    a definition of "a reason"; it is the floor a bulk-append script does not
    clear.
    """
    block = _ON_MAIN + [cover, '    "src/sneaked_in.py",']
    assert (_offenders(block, _ON_MAIN) == ["src/sneaked_in.py"]) is caught


def test_a_trailing_comment_can_itself_be_the_reason() -> None:
    """Teaching the parser that trailing comments exist, then rejecting them as
    rationale, would make the most compact honest form a guaranteed failure."""
    block = _ON_MAIN + [
        '    "src/w7.py",  # W7 warden checker, arrives with its regression cases'
    ]
    assert _offenders(block, _ON_MAIN) == []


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


# ── Regression cases from the third REV pass ────────────────────────────────────
# Every one of these passed the version of the rule that was written to close the
# previous reviewer's finding. The rule has now been bypassed three times by the
# same move — choose where to paste, or what to paste — so each shape is pinned.

_MULTILINE_MAIN = [
    "    # the L0 fence files, kept together because they",
    "    # move as a single unit and are reviewed together",
    '    "src/l0/shim.py",',
    '    "src/l0/halt.py",  # the SIGKILL path, called out for review',
]


def test_a_pre_existing_multiline_comment_block_does_not_cover() -> None:
    """This reopened the bypass on 27 of 27 guards — every real one is multi-line.

    Pre-existing comments were stored per LINE while the cover test joined the
    run into one string, so a two-line block could never match itself and lent
    its cover to anything pasted beneath it. No new comment required at all.
    """
    block = _MULTILINE_MAIN[:2] + ['    "src/EVIL.py",'] + _MULTILINE_MAIN[2:]
    assert _offenders(block, _MULTILINE_MAIN) == ["src/EVIL.py"]


def test_a_trailing_comment_copied_from_an_existing_entry_does_not_cover() -> None:
    """Trailing comments never matched `^\\s*#`, so they were never collected."""
    block = _MULTILINE_MAIN + [
        '    "src/EVIL.py",  # the SIGKILL path, called out for review'
    ]
    assert _offenders(block, _MULTILINE_MAIN) == ["src/EVIL.py"]


def test_a_comment_lifted_from_another_guard_does_not_cover() -> None:
    """27 guards share a house style; the reason next door is free to copy."""
    borrowed = "    # the L0 fence files, kept together because they"
    on_main = [
        "    # unrelated grouping for this particular guard file entirely",
        '    "src/other.py",',
    ]
    forms = _comment_forms(on_main) | _comment_forms(_MULTILINE_MAIN)
    block = on_main + [borrowed, '    "src/EVIL.py",']
    assert not _rationale_ok([borrowed], forms)
    assert _entries(block) - _entries(on_main) == {"src/EVIL.py"}


def test_a_non_ascii_comment_is_compared_not_erased() -> None:
    """Stripping to [a-z0-9] collapsed every non-Latin comment to the empty
    string, so any two compared equal to each other and to nothing else — one
    could never collide with an existing comment, and always passed."""
    cyrillic = "    # это причина написанная для этого конкретного изменения здесь"
    other = "    # совершенно другой комментарий про совсем иные файлы тут"
    assert _normalise(cyrillic) != ""
    assert _normalise(cyrillic) != _normalise(other)
    on_main = [cyrillic, '    "src/a.py",']
    # …and a verbatim reuse of it is now caught like any other copy.
    assert not _rationale_ok([cyrillic], _comment_forms(on_main))


def test_the_helper_matches_the_shipped_rule(tmp_path: Path) -> None:
    """`_offenders` is a second implementation; keep it honest against the first.

    It drifted the moment the shipped rule learned about multi-line and trailing
    comment forms — the regression cases above failed against the helper while
    the real code was already right. A stand-in that disagrees with the code it
    stands in for turns every test using it into decoration.
    """
    guard = tmp_path / "test_stand_in.py"
    body = [
        GUARD_FN + "() -> None:",
        "    expected = {",
        *_MULTILINE_MAIN[:2],
        '        "src/EVIL.py",',
        *_MULTILINE_MAIN[2:],
        "    }",
    ]
    guard.write_text("\n".join(body) + "\n", encoding="utf-8")

    block = _expected_block(guard.read_text(encoding="utf-8"))
    via_helper = _offenders(block, _MULTILINE_MAIN)
    assert via_helper == ["src/EVIL.py"], (
        "the helper no longer reproduces the shipped rule's verdict; the "
        "regression cases above are testing something that does not ship"
    )
