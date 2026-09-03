"""No playbook or mission fence may tell a seat to use a git form the gate denies.

`maw/templates.py:_GATE_BEHAVIOR` — the fence `render()` emits into every mission
preamble — read *"no leading cd — use absolute paths or `git -C <path>`"*, and
`git -C` is denied by `_GIT_GLOBAL_HAZARDS` (#430). A seat that followed the
fence was refused; a seat that reached for `cd` broke the same line's other half.
Neither branch was compliant, inside the loop's own operating procedure.
`mission-authoring.md` only *documents* that fence; the tuple **is** it.

**Why this module is a string check and not a gate call.** Six review rounds of
an earlier design coupled these assertions to `_bash_exec_hazard`, reaching it
through an extractor that split shell operators, joined continuations,
neutralised heredocs and substituted placeholders. The coupling was supposed to
inherit new gate rules for free. Measured, it did the opposite: the extractor
handed the gate spans that were not commands, and the gate answered `None` about
them. `git / gh / uv run / python3 / git -C <path>` classifies clean, because the
hazard stage reads `/` as the subcommand and stops walking before `-C` — so a
fence could prescribe the denied command under a green suite. Three separate
laundering paths were found this way, each inside the fix for the last.

A guard whose front end manufactures false negatives does not inherit its back
end's rigour. The regex below was measured against that machinery on fifteen
spellings: it catches four the machinery missed, misses none the machinery
caught, and produces no false positive on the shipped fence — at an eighth of
the surface, with no corpus counts, no floors and no extraction layer to be
wrong. What it deliberately gives up is automatic inheritance of future gate
rules; `_DENIED_GIT_FORM` must be extended by hand when `_GIT_GLOBAL_HAZARDS`
gains a relocating option, and `test_the_denied_form_list_still_matches_the_gate`
fails loudly when that is owed.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from bst_coffee.l0.shim import _GIT_GLOBAL_HAZARDS, _bash_exec_hazard

REPO_ROOT = Path(__file__).resolve().parents[1]
PLAYBOOKS = REPO_ROOT / "knowledge" / "playbooks"

#: Marks a fence as operator-run, from the root repo. A raw operator terminal has
#: no PreToolUse hook; an operator inside a Claude Code session in this repo IS
#: hooked, and is blocked when `BST_L0_ENFORCE=1` and `BST_MANIFEST_PATH` are
#: both set. The gate reads no marker — this is documentation for this module.
OPERATOR_MARKER = "<!-- context: operator -->"

#: The relocating git options the fence must never prescribe. These are the
#: members of `_GIT_GLOBAL_HAZARDS` that move git off the fenced worktree;
#: `test_the_denied_form_list_still_matches_the_gate` pins the correspondence.
_RELOCATING = ("-C", "--git-dir", "--work-tree")

#: Matched against whole LINES, never against a span an extractor invented.
_DENIED_GIT_FORM = re.compile(r"\bgit\s+(?:-C\b|--git-dir|--work-tree)")


def _seat_lines(text: str) -> list[str]:
    """Lines of every ```bash fence NOT marked operator-run."""
    lines = text.splitlines()
    found: list[str] = []
    index = 0
    while index < len(lines):
        if not lines[index].startswith("```bash"):
            index += 1
            continue
        # The marker binds to the fence it precedes. Scan back over blank lines
        # only, and require an exact match: a fixed lookback silently stopped
        # applying at three blank lines, and a substring test let ordinary prose
        # mentioning the phrase exempt the fence after it.
        look = index - 1
        while look >= 0 and not lines[look].strip():
            look -= 1
        operator = look >= 0 and lines[look].strip() == OPERATOR_MARKER
        index += 1
        body: list[str] = []
        while index < len(lines) and not lines[index].startswith("```"):
            body.append(lines[index])
            index += 1
        if not operator:
            found.extend(body)
    return found


def _all_seat_lines() -> list[tuple[str, str]]:
    return [
        (path.name, line)
        for path in sorted(PLAYBOOKS.glob("*.md"))
        for line in _seat_lines(path.read_text(encoding="utf-8"))
    ]


def test_no_seat_facing_playbook_line_prescribes_a_denied_git_form() -> None:
    """The regression #470 fixed: a playbook telling a seat to use `git -C`."""
    offenders = [
        f"{name}: {line.strip()}"
        for name, line in _all_seat_lines()
        if _DENIED_GIT_FORM.search(line)
    ]
    assert not offenders, "playbooks prescribe a denied git form:\n" + "\n".join(
        offenders
    )


def test_the_rendered_mission_fence_prescribes_no_denied_command() -> None:
    """The fence a seat actually RECEIVES — `templates.py`, not the doc for it.

    Asserts against `render()` output, invoking the renderer rather than reading
    the constant: AGENTS.md's rule that a shipped command is verified by invoking
    it. Every fence entry must reach the render, so emptying or dropping one
    fails here rather than quietly shrinking what the loop below inspects.
    """
    from bst_coffee.maw.templates import _GATE_BEHAVIOR, render, template_for

    assert _GATE_BEHAVIOR, "the fence is empty — nothing is being asserted"

    for role in ("architect", "engineer", "reviewer"):
        rendered = render(template_for(role, issue=470, pr=None))
        for entry in _GATE_BEHAVIOR:
            assert entry in rendered, f"{role} render is missing fence line {entry!r}"
            match = _DENIED_GIT_FORM.search(entry)
            assert match is None, (
                f"{role} mission fence prescribes {match.group(0)!r} in {entry!r}"
            )


def test_the_extractor_still_reads_the_fences() -> None:
    """Positive control — an empty sweep must not read as a clean one.

    Mirrors `test_roadmap_truthfulness.py::test_the_parser_still_finds_something
    _to_check`. Without it, breaking the parser turns both checks above vacuous.
    """
    lines = _all_seat_lines()
    assert len(lines) >= 60, f"extractor read only {len(lines)} lines"
    assert len({name for name, _ in lines}) >= 6, "extractor read too few playbooks"


def test_an_operator_marked_fence_is_skipped() -> None:
    """The marker must exempt at any blank-line gap, and only when exact."""
    fence = "```bash\ngit -C /opt/bst-sa/agents/1 fetch origin\n```\n"
    for gap in (0, 1, 2, 3, 5):
        assert _seat_lines(OPERATOR_MARKER + "\n" * (gap + 1) + fence) == []
    # Prose merely mentioning the phrase must NOT exempt the fence after it.
    prose = "the marker is spelled <!-- context: operator --> in these docs\n"
    assert _seat_lines(prose + fence) != []


def test_the_denied_form_list_still_matches_the_gate() -> None:
    """The regex is hand-maintained; fail loudly when the gate outgrows it.

    This module gave up automatic inheritance from `_bash_exec_hazard` because
    reaching it required an extractor that manufactured false negatives. The
    trade is only honest if divergence is loud, so every relocating option named
    here must still be a live gate hazard.
    """
    for option in _RELOCATING:
        assert option in _GIT_GLOBAL_HAZARDS, (
            f"{option} is no longer a gate hazard — this module is stale"
        )
        assert _DENIED_GIT_FORM.search(f"git {option} /etc status"), (
            f"{option} is a gate hazard the regex does not match"
        )


@pytest.mark.parametrize(
    "command",
    [
        "git -C /opt/bst-sa/agents/1 fetch origin",  # inside the seat's own root
        "git -C /etc status",
        "git -C ../.. status",
    ],
)
def test_git_dash_capital_c_is_still_denied(command: str) -> None:
    """#470 decided the gate stays fail-closed. Pin it, including the inside case.

    That is the one a later PR would be tempted to admit, and admitting it is the
    change #470 rejected.
    """
    assert _bash_exec_hazard(command, ("/opt/bst-sa/agents/1",)) == (
        "git_global_option:-C"
    )
