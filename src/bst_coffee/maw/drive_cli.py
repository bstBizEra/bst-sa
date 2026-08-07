"""``bst-maw-drive`` — the supervised-per-cycle entry to the self-driving loop (#234).

OS-2 graduates the team from hand-routing every cycle (coach send-keys to each
pane) to the orchestrator routing plan→build→CI→review from GitHub state. The
coach (the ``BizEraERP`` delegate, governance model B) kicks ``bst-maw-drive
<issue>``; :func:`~bst_coffee.maw.orchestrator.drive` advances the issue to the
next gate, **HALTS**, and this CLI prints ONE structured halt line + exit code.
The coach then reviews the plan/PR and posts the +1 / merges as the delegate, then
re-kicks — only the mechanical seat-routing is automated, the quality gate stays.

There is **no operator-identity pre-flight** (model B): the coach legitimately
drives as the BizEraERP delegate. Reader / dispatcher / drive are injectable so the
halt-line mapping is unit-tested with no live ``gh`` / tmux.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable

from bst_coffee.maw.orchestrator import (
    RETRY_ATTEMPTS,
    DriveResult,
    GitHubReader,
    drive,
    make_dispatcher,
)

# The tmux window the dispatcher targets, overridable for the pilot (#237). The
# real team runs in ``ai-bst-sa:0`` (panes ``.{1,2,3}``); ``brain`` stays the
# default so nothing changes for an unset environment.
_DEFAULT_TMUX_WINDOW = "brain"

# Bounded total loop length per kick — the routing / CI poll caps are the real
# bounds; this is the hard ceiling (never `while True`).
_MAX_ITERATIONS = 60

_USAGE = "usage: bst-maw-drive <issue>"

# Explicit `--help`, because the argument handling below is hand-rolled: `--help`
# is not a run of digits, so it fell into the usage-error branch and exited 2.
# #442 restored this module's `[project.scripts]` line, and a console script that
# cannot answer `--help` is not one a user can discover.
_HELP = f"""{_USAGE}

Drive one GitHub issue to its next human gate in the self-driving loop.

The orchestrator routes plan -> build -> CI -> review from GitHub state,
HALTS at the next gate, and one structured halt line is printed here.

Exit codes:
  0  a human gate was reached (await_approval / await_merge / done)
  1  halted without reaching a gate (network / stalled / exhausted) - re-runnable
  2  bad usage

Environment:
  BST_TMUX_WINDOW    tmux window the dispatcher targets (default: {_DEFAULT_TMUX_WINDOW})
  BST_MAW_TRANSPORT  transport override; unset follows the platform
"""


def _report(result: DriveResult, issue: int) -> int:
    """Map a :class:`DriveResult` to one structured halt line + an exit code."""
    halt = result.halt
    if halt == "await_approval":
        print(f"HALTED: await_approval — founder/delegate posts the +1 on #{issue}")
        return 0
    if halt == "await_merge":
        print(f"HALTED: await_merge — merge PR #{result.pr}")
        return 0
    if halt == "done":
        print(f"DONE: #{issue}")
        return 0
    if halt == "network":
        print(
            f"HALTED: network — transient gh failure after {RETRY_ATTEMPTS} retries; "
            "safe to re-run"
        )
        return 1
    if halt == "stalled":
        kind = result.actions[-1].kind if result.actions else "?"
        print(f"HALTED: stalled at {kind} on #{issue} — likely operator-push needed")
        return 1
    # exhausted / halted (kill-switch) / any other non-terminal stop.
    print(f"HALTED: {halt} on #{issue} — no gate reached; safe to re-run")
    return 1


def main(
    argv: list[str] | None = None,
    *,
    reader: object | None = None,
    dispatcher: object | None = None,
    drive_fn: Callable[..., DriveResult] | None = None,
) -> int:
    """Drive one issue to its next gate and print the halt line; return the exit code.

    ``reader`` / ``dispatcher`` / ``drive_fn`` default to the real
    :class:`GitHubReader` / the platform's transport (see
    :func:`~bst_coffee.maw.orchestrator.make_dispatcher`) / :func:`drive`, and are
    injected in tests (so the halt-line mapping runs with no live ``gh`` / tmux).
    """
    args = sys.argv[1:] if argv is None else argv
    if args and args[0] in ("-h", "--help"):
        print(_HELP, end="")
        return 0
    if len(args) != 1 or not args[0].lstrip("+-").isdigit():
        print(_USAGE, file=sys.stderr)
        return 2
    issue = int(args[0])

    reader = reader if reader is not None else GitHubReader()
    if dispatcher is None:
        window = os.environ.get("BST_TMUX_WINDOW", _DEFAULT_TMUX_WINDOW)
        # BST_MAW_TRANSPORT picks the transport; unset follows the platform, so a
        # Windows seat gets the subprocess dispatcher instead of a tmux call that
        # cannot succeed. See orchestrator.make_dispatcher.
        dispatcher = make_dispatcher(window=window)
    run = drive_fn if drive_fn is not None else drive

    result = run(
        issue,
        reader=reader,
        dispatcher=dispatcher,
        max_iterations=_MAX_ITERATIONS,
        dry_run=False,
    )
    return _report(result, issue)


if __name__ == "__main__":
    raise SystemExit(main())
