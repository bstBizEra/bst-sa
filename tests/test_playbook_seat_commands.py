"""No playbook may prescribe a git form the L0 gate refuses a seat (#470).

`maw/templates.py:_GATE_BEHAVIOR` — the fence `render()` emits into every mission
preamble — read *"no leading cd (use git -C)"*, and `git -C` is denied by
`_GIT_GLOBAL_HAZARDS` (#430). `mission-authoring.md` only documents that fence. A seat that
followed the playbook was refused; a seat that reached for `cd` instead broke the
same line's other half. Neither branch was compliant, and the rule sat in the
loop's own operating procedure.

The resolution was **not** to loosen the gate. A dispatched seat's cwd is already
its own worktree — `maw/orchestrator.py:_default_seat_cwd` returns
``<repo>/agents/<pane>`` and passes it as ``cwd=`` — so `git -C <own worktree>` was
only ever a longer spelling of `git`. The advice was wrong, not the enforcement.

**What this module checks, precisely.** It extracts commands from ```bash fences in
`knowledge/playbooks/`, skips any fence marked ``<!-- context: operator -->``, and
asserts none of the rest trips a **git** rule. It deliberately ignores
``shell_operator`` and ``unparseable_command``: a documentation line carrying a
heredoc, a trailing-backslash continuation or a `<placeholder>` (which `shlex`
reads as a redirect) says nothing about whether a seat may run the real command. Filtering to
``git_*`` reasons keeps every assertion about the thing under test.

**What it does NOT check.** #461's shape — `AGENTS.md:64` mandating `gh api`, which
no seat is *granted* — is a capability-lookup question, not a hazard question, and
it lives in inline-backtick prose rather than a fence. Neither half is covered
here. That remains #461's own AC-4, and this module is not evidence for it.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from bst_coffee.l0.shim import _bash_exec_hazard, _write_roots_of

REPO_ROOT = Path(__file__).resolve().parents[1]
PLAYBOOKS = REPO_ROOT / "knowledge" / "playbooks"

#: Marks a fence as operator-run, from the root repo, outside the L0 hook.
OPERATOR_MARKER = "<!-- context: operator -->"

#: A line is a candidate only if it STARTS with a granted prefix — the same
#: prefixes the FENCE line names. Prose mentioning `git` mid-sentence is not a
#: prescribed command.
#: The playbooks are UTF-8 (em dashes, arrows). Windows defaults to cp1252,
#: so every read here is explicit — CI runs `windows-latest` too.
GRANTED_PREFIX = re.compile(r"^(git|gh|uv run|python3)\b")

#: Stand-ins a seat substitutes before typing. `$N` is the pane number.
PLACEHOLDERS = {"$N": "1", "<N>": "1", "<n>": "1"}

#: A seat fenced to pane 1, mirroring the shipped manifests.
WRITE_ROOTS = _write_roots_of({"file_write": ["/opt/bst-sa/agents/1/*"]})


def _seat_commands(text: str) -> list[str]:
    """Commands from every ```bash fence NOT marked operator-run."""
    lines = text.splitlines()
    found: list[str] = []
    index = 0
    while index < len(lines):
        if not lines[index].startswith("```bash"):
            index += 1
            continue
        # The marker binds to the fence it precedes. Scan back over blank lines
        # only: a fixed 3-line lookback silently stopped applying once a third
        # blank line appeared, turning an operator block into a seat-facing one
        # and reddening CI for a reformat.
        look = index - 1
        while look >= 0 and not lines[look].strip():
            look -= 1
        # Exact match, not a substring: prose merely mentioning the phrase must
        # not exempt the fence that follows it.
        operator = look >= 0 and lines[look].strip() == OPERATOR_MARKER
        index += 1
        body: list[str] = []
        while index < len(lines) and not lines[index].startswith("```"):
            body.append(lines[index])
            index += 1
        if operator:
            continue
        # Join `\`-continuations first. A trailing backslash left the command
        # truncated mid-quote, `shlex` returned `unparseable_command`, and the
        # denied form on the joined line was never classified.
        joined: list[str] = []
        for raw in body:
            line = raw.strip()
            if (
                joined
                and joined[-1].endswith("\\")
                and not joined[-1].lstrip().startswith("#")
            ):
                joined[-1] = joined[-1][:-1].rstrip() + " " + line
            else:
                joined.append(line)
        for line in joined:
            if line and not line.startswith("#") and GRANTED_PREFIX.match(line):
                found.append(line)
    return found


#: `<branch-name>` in a doc is a stand-in a human fills in — but `shlex` reads
#: `<` as a redirect, so the whole command classified as `shell_operator` and
#: was dropped. Same for heredoc openers.
_PLACEHOLDER = re.compile(r"<[^<>\s]{1,40}>")
_HEREDOC = re.compile(r"<<-?\s*'?[A-Za-z_][A-Za-z_0-9]*'?")

#: Shell separators a documentation line may chain commands with. Each side is
#: its own command and must be classified on its own; before this split,
#: `git -C /etc status && echo done` was dropped as `shell_operator` and the
#: denied `git -C` was never reached.
_SEPARATORS = re.compile(r"(?:&&|\|\||\||;)")


def _substituted(command: str) -> str:
    for token, value in PLACEHOLDERS.items():
        command = command.replace(token, value)
    command = _HEREDOC.sub("", command)
    return _PLACEHOLDER.sub("PLACEHOLDER", command)


def _segments(command: str) -> list[str]:
    """The command and any commands chained onto it, each stripped."""
    return [part.strip() for part in _SEPARATORS.split(command) if part.strip()]


def _inadmissible_reason(command: str) -> str | None:
    """The reason a seat may not run this command, or None.

    Asks the admissibility question directly — `_bash_exec_hazard(...) is not
    None` — rather than a string proxy for it. The previous revision tested
    `hazard.startswith("git_")`, which silently excluded `worktree_outside_fence`:
    that reason is returned by `_git_hazard` itself and IS a git rule, it just
    lacks the prefix. A live corpus offender passed because of it.

    Every chained segment is classified separately, and the separators carry no
    whitespace requirement — `git status; git -C /etc status` and
    `git -C /etc status&&echo done` both escaped a `\\s`-anchored pattern.
    """
    for segment in _segments(_substituted(command)):
        if not GRANTED_PREFIX.match(segment):
            continue
        hazard = _bash_exec_hazard(segment, WRITE_ROOTS)
        if hazard is not None:
            return hazard
    return None


def _all_seat_commands() -> list[tuple[str, str]]:
    return [
        (path.name, command)
        for path in sorted(PLAYBOOKS.glob("*.md"))
        for command in _seat_commands(path.read_text(encoding="utf-8"))
    ]


def test_no_seat_facing_playbook_command_uses_a_denied_git_form() -> None:
    """The regression #470 fixed: a playbook prescribing a refused git form."""
    offenders = [
        f"{name}: {command}  ->  {reason}"
        for name, command in _all_seat_commands()
        if (reason := _inadmissible_reason(command)) is not None
    ]
    assert not offenders, (
        "playbooks prescribe git forms a seat may not run:\n" + "\n".join(offenders)
    )


def test_the_extractor_finds_the_known_commands() -> None:
    """Positive control — an empty sweep must not read as a clean one.

    Mirrors `test_roadmap_truthfulness.py::test_the_parser_still_finds_something
    _to_check`. Without this, deleting the fences or breaking the parser would
    turn the check above into a vacuous pass.
    """
    commands = _all_seat_commands()
    # 25 commands across 7 files at the time of writing. A `>= 15` floor let the
    # corpus lose 44% of itself and still read as clean — a partial measurement
    # that looks complete. Both floors sit just under the measured values, so a
    # real regression trips them while an ordinary playbook edit does not.
    assert len(commands) >= 22, f"extractor found only {len(commands)} commands"
    files = {name for name, _ in commands}
    assert len(files) >= 6, f"extractor read only {sorted(files)}"
    assert any(command.startswith("git ") for _, command in commands), (
        "no git command found — the parser is not reading the fences"
    )


def test_the_check_catches_a_reintroduced_git_dash_c() -> None:
    """Mutation control — prove the check above CAN fail.

    A guard never seen red is indistinguishable from one that cannot fire.
    """
    document = "```bash\ngit -C /opt/bst-sa/agents/1 fetch origin\n```\n"
    commands = _seat_commands(document)
    assert commands, "the synthetic fence was not parsed"
    assert _inadmissible_reason(commands[0]) == "git_global_option:-C"


@pytest.mark.parametrize("blank_lines", [0, 1, 2, 3, 5])
def test_an_operator_marked_fence_is_skipped(blank_lines: int) -> None:
    """The marker must exempt at ANY blank-line gap, or the operator blocks fail above.

    The first revision looked back a fixed three lines, so a third blank line
    between the marker and its fence silently un-exempted the block — CI would
    have gone red on a pure reformat, pointing at a playbook nobody had changed
    in substance. Parametrised because the bug was invisible at gap 0.
    """
    document = (
        "<!-- context: operator -->"
        + "\n" * (blank_lines + 1)
        + "```bash\ngit -C /opt/bst-sa/agents/1 fetch origin\n```\n"
    )
    assert _seat_commands(document) == []


@pytest.mark.parametrize(
    "command",
    [
        "git -C /opt/bst-sa/agents/1 fetch origin",  # inside the seat's own root
        "git -C /etc status",
        "git -C ../.. status",
    ],
)
def test_git_dash_capital_c_is_still_denied(command: str) -> None:
    """#470 decided the gate stays fail-closed. Pin it.

    Including the inside-the-fence case: that is the one a later PR would be
    tempted to admit, and admitting it is the change #470 rejected.
    """
    assert _bash_exec_hazard(command, WRITE_ROOTS) == "git_global_option:-C"


def test_the_rendered_mission_fence_prescribes_no_denied_command() -> None:
    """The fence a seat actually receives must not name a command the gate denies.

    This is the surface the first revision of #470 missed. `mission-authoring.md`
    *documents* the fence; `maw/templates.py:_GATE_BEHAVIOR` **is** the fence —
    `render()` emits it into every mission preamble for all three roles, and
    `bst-maw-drive` dispatches it. Rewriting the playbook while leaving the tuple
    alone left every dispatched seat still reading "use `git -C <path>`", with the
    playbook and the code then contradicting each other.

    So this asserts against `render()` output, invoking the renderer rather than
    reading the constant — the AGENTS.md rule that a shipped command is verified
    by invoking it.
    """
    from bst_coffee.maw.templates import render, template_for

    checked = 0
    for role in ("architect", "engineer", "reviewer"):
        rendered = render(template_for(role, issue=470, pr=None))
        spans = re.findall(r"`([^`\n]+)`", rendered)
        # Raw lines too. Backticks are typography: the same denied advice
        # written without them was invisible to a backtick-only scan.
        raw = [ln.strip().lstrip("-*").strip() for ln in rendered.splitlines()]
        for candidate in (s.strip() for s in spans + raw):
            if not GRANTED_PREFIX.match(candidate):
                continue
            checked += 1
            reason = _inadmissible_reason(candidate)
            assert reason is None, (
                f"{role} mission fence prescribes {candidate!r} -> {reason}"
            )
    # Positive control: an empty sweep must not read as a clean one.
    assert checked >= 3, f"only {checked} commands read out of the rendered fences"
