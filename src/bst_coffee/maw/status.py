"""Read-only status board over the MAW loop cores — P4 (#169).

A *pure* status layer: given the same combined issue+PR ``gh`` JSON that
:func:`~bst_coffee.maw.orchestrator.build_state` consumes, it reports what
loop-phase each tracked issue is in and what the orchestrator would do next —
so a human can SEE at a glance where a ``+1``/merge gate is owed. It adds **zero
new decision logic**: :func:`summarize` reuses ``build_state`` + ``next_action``
verbatim, and :func:`render_board` is a deterministic pure function of its input.

The only impure seam is :func:`main` (the thin CLI), which reads live state via
the existing :class:`~bst_coffee.maw.orchestrator.GitHubReader` and **prints** —
it never dispatches and never writes. That seam stays uncovered (no live ``gh``
in tests), consistent with the existing ``build_state`` manual-verify gap.
"""

from __future__ import annotations

from dataclasses import dataclass

from bst_coffee.maw.controller import MawState, next_action
from bst_coffee.maw.orchestrator import HUMAN_GATES, build_state


@dataclass(frozen=True)
class IssueStatus:
    """A flat, deterministic snapshot of one issue's place in the MAW loop.

    ``state`` is a short presentation phase label (e.g. ``"plan-review"``,
    ``"building"``) describing where the issue sits — it names the phase for a
    human, it does **not** decide routing. ``next_kind``/``next_seat`` come
    straight off the pure :func:`next_action` (``Action.kind`` / ``Action.agent``).
    ``gate`` is ``True`` only for the two human gates (``await_approval`` /
    ``await_merge``); ``await_ci`` is a machine wait and is **not** flagged.
    """

    issue: int
    title: str
    state: str
    next_kind: str
    next_seat: int | None
    gate: bool


def _phase_of(state: MawState) -> str:
    """Name the lifecycle phase of a :class:`MawState` — presentation only.

    This is a descriptive label for the board, read top-to-bottom in lifecycle
    order like the controller's table, but it makes **no** routing decision (it
    chooses no seat and triggers no dispatch). All routing stays in
    :func:`next_action`; this only gives the human a word for the current phase.
    """
    if state.merged:
        return "merged" if state.issue_open else "closed"
    if not state.issue_open:
        return "closed"
    if not state.archi_plan_posted:
        return "planning"
    if not state.human_approved:
        return "plan-review"
    if not state.pr_open:
        return "building"
    if state.ci in ("none", "pending"):
        return "ci"
    if state.ci == "red":
        return "ci-failed"
    if state.rev_verdict == "none":
        return "code-review"
    if state.rev_verdict == "changes":
        return "changes"
    if state.rev_verdict == "approved":
        return "approved"
    return "unknown"


def summarize(raw: dict) -> IssueStatus:
    """Map one combined issue+PR ``gh`` JSON dict to an :class:`IssueStatus`.

    Reuses the pure cores with no duplicated decision logic: it builds the same
    :class:`MawState` via ``build_state`` then asks ``next_action`` for the next
    move. ``issue``/``title`` are read straight off ``raw["issue"]`` (surfaced by
    the reader). ``gate`` flags the human gates only (``HUMAN_GATES`` from the
    orchestrator) — ``await_ci`` is a machine wait and stays unflagged.
    """
    issue = raw.get("issue") or {}
    state = build_state(raw)
    action = next_action(state)
    number = issue.get("number")
    return IssueStatus(
        issue=int(number) if number is not None else 0,
        title=str(issue.get("title", "")),
        state=_phase_of(state),
        next_kind=action.kind,
        next_seat=action.agent,
        gate=action.kind in HUMAN_GATES,
    )


# Fixed column widths — the board is byte-deterministic, so the widths are
# constants and over-long cells are clipped, never wrapped.
_W_FLAG = 2
_W_ISSUE = 7
_W_TITLE = 32
_W_STATE = 13
_W_NEXT = 22
_TOTAL = _W_FLAG + _W_ISSUE + _W_TITLE + _W_STATE + _W_NEXT

# The unmissable human-gate marker; non-gate rows carry a blank flag cell.
_GATE_MARK = "⚑"
_LEGEND = (
    f"legend: {_GATE_MARK} = human gate (a +1 or merge is owed, never auto-resolved); "
    "seat @N = tmux pane / agent; await_ci is a machine wait and is NOT a gate."
)


def _clip(text: str, width: int) -> str:
    """Clip ``text`` to ``width`` chars (trailing ``…``), so rows never wrap."""
    return text if len(text) <= width else text[: width - 1] + "…"


def _row(flag: str, issue: str, title: str, state: str, nxt: str) -> str:
    """Format one fixed-width board row from already-stringified cells."""
    return (
        f"{_clip(flag, _W_FLAG):<{_W_FLAG}}"
        f"{_clip(issue, _W_ISSUE):<{_W_ISSUE}}"
        f"{_clip(title, _W_TITLE):<{_W_TITLE}}"
        f"{_clip(state, _W_STATE):<{_W_STATE}}"
        f"{_clip(nxt, _W_NEXT):<{_W_NEXT}}"
    )


def render_board(statuses: list[IssueStatus]) -> str:
    """Render a deterministic fixed-width board of issue statuses.

    Pure function of its input: the same list in yields a byte-identical string
    out. Rows keep input order (no sorting). Human-gate rows carry a distinct
    leading ``⚑`` flag that non-gate rows never show, so where a ``+1``/merge is
    owed is unmissable. A trailing legend explains the markers.
    """
    sep = "-" * _TOTAL
    lines = [
        _row("", "ISSUE", "TITLE", "STATE", "NEXT → SEAT"),
        sep,
    ]
    for s in statuses:
        seat = f"@{s.next_seat}" if s.next_seat is not None else "—"
        flag = _GATE_MARK if s.gate else ""
        lines.append(
            _row(flag, f"#{s.issue}", s.title, s.state, f"{s.next_kind} → {seat}")
        )
    lines.append(sep)
    lines.append(_LEGEND)
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Thin, read-only CLI: print the board for a list of issue numbers.

    The single impure seam. It reads each issue's live state via the existing
    :class:`~bst_coffee.maw.orchestrator.GitHubReader`, summarizes, and prints
    the board. It **never** dispatches and **never** writes — a dashboard only.
    Uncovered by design (no live ``gh`` in tests), like ``build_state``.
    """
    import sys

    from bst_coffee.maw.orchestrator import GitHubReader

    args = sys.argv[1:] if argv is None else argv
    if not args:
        print("usage: python -m bst_coffee.maw.status <issue> [<issue> ...]")
        return 2
    reader = GitHubReader()
    statuses = [summarize(reader.fetch(int(a))) for a in args]
    print(render_board(statuses), end="")
    return 0


if __name__ == "__main__":  # pragma: no cover - thin CLI seam
    raise SystemExit(main())
