"""Pure decision core of the MAW Controller.

Given the GitHub state of an issue plus its PR (:class:`MawState`), return the
single next loop action (:class:`Action`). This module is PURE: no IO, no
shelling out, no network, no clock. It is a total function from state to action,
which makes the whole control spine deterministic and unit-testable, and means
it can never misfire on the unauthenticated dispatch channel — it does not have
one. The thin IO shell that reads state and dispatches actions is a separate
layer (separate issue); it is deliberately not imported here.

Two human gates are sacred and NEVER auto-resolve:
  * ``await_approval`` — a posted plan waits for a human +1 before any build.
  * ``await_merge``    — an approved PR waits for a human to merge.

Fail-safe: any state the decision table does not explicitly match collapses to
``await_approval`` — surface to a human, never a routing action.
"""

from __future__ import annotations

from dataclasses import dataclass

# Agent seats in the workflow (matches the AGENTS roster):
#   1 = ARCHI (plans, retros)   2 = ENGIN (builds, fixes)   3 = REV (reviews)
_ARCHI = 1
_ENGIN = 2
_REV = 3


@dataclass
class MawState:
    """The GitHub-derived state of one issue and its PR.

    Every field is a plain snapshot the IO shell can read without interpretation.
    ``ci`` is one of ``"none" | "pending" | "green" | "red"``.
    ``rev_verdict`` is one of ``"none" | "approved" | "changes"``.
    """

    issue_open: bool
    archi_plan_posted: bool
    human_approved: bool
    pr_open: bool
    ci: str
    rev_verdict: str
    merged: bool


@dataclass(frozen=True)
class Action:
    """The single next action for the loop to take.

    ``kind`` is one of the nine action kinds. ``agent`` names the seat a routing
    action targets (``None`` for the human-gate / terminal kinds). ``target`` is
    a reserved free-form slot the IO shell may use for dispatch detail; the pure
    core leaves it ``None``.
    """

    kind: str
    agent: int | None = None
    target: str | None = None


def next_action(state: MawState) -> Action:
    """Map a :class:`MawState` to the single next :class:`Action`.

    The branches read top to bottom in lifecycle order; each one assumes the
    earlier stages already resolved. Anything not caught by the table is a
    state we did not anticipate, so it fails safe to ``await_approval``.
    """
    # Terminal stage: a merged (terminal) issue is done — full stop.
    # Retrospective (rrr) is a MANUAL coach stage, intentionally OUTSIDE this
    # automated state machine. The #172/#175 invariant pair makes `merged` mean
    # `not issue_open` (terminality is the issue's own closed state, never a
    # loosely-linked PR), so the old `merged AND issue_open` route_retro guard
    # is unsatisfiable for every reachable MawState (#177). The dead branch is
    # removed rather than left in place so next_action stays honest about what
    # the loop can actually do.
    if state.merged:
        return Action("done")

    # Stage 1: an open issue with no plan yet -> route ARCHI to plan it.
    if state.issue_open and not state.archi_plan_posted:
        return Action("route_plan", agent=_ARCHI)

    # Stage 2: a plan is posted but not yet approved -> hold for the human +1.
    if state.archi_plan_posted and not state.human_approved:
        return Action("await_approval")

    # Stages 3+ require an approved plan.
    if state.human_approved:
        # Stage 3: approved but no PR yet -> route ENGIN to build.
        if not state.pr_open:
            return Action("route_build", agent=_ENGIN)

        # PR is open: drive on CI, then on the review verdict.
        if state.ci in ("none", "pending"):
            return Action("await_ci")
        if state.ci == "red":
            return Action("route_fix", agent=_ENGIN)
        if state.ci == "green":
            if state.rev_verdict == "none":
                return Action("route_review", agent=_REV)
            if state.rev_verdict == "changes":
                return Action("route_fix", agent=_ENGIN)
            if state.rev_verdict == "approved":
                return Action("await_merge")

    # Fail-safe default: an unmodelled state surfaces to a human, never routes.
    return Action("await_approval")
