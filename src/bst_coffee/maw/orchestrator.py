"""The supervised loop driver of the MAW spine — P-BRAIN v1 (the keystone).

Today a human is the message bus: each mission is hand-carried pane-to-pane.
This module closes the loop with a *thin, impure* shell. It reads GitHub state,
asks the pure P1 core (:func:`~bst_coffee.maw.controller.next_action`) what to
do, renders the mission with the pure P2 core
(:func:`~bst_coffee.maw.templates.render` / ``template_for``), and dispatches via
tmux. It owns **no decision logic and no content** — only IO and safety rails.

**v1 is UNSIGNED.** P0 signing/verification
(:mod:`bst_coffee.maw.mission`) is deliberately *not* wired here so the new
driver and the new key-holding path never land together; signing is v2.

The two human gates are structurally un-bypassable
---------------------------------------------------
Dispatch fires **only** for kinds in :data:`ROUTING_KINDS`. The gate/terminal
kinds (``await_approval``, ``await_merge``, ``await_ci``, ``done``) carry
``agent=None`` in the controller and are **absent from that set**, so they have
no code path to the :class:`Dispatcher` at all — not a runtime check that could
be skipped, but a *structural* exclusion. Gates emit a ``WAITING-FOR-HUMAN``
notice and halt that issue's progression.

Hard safety requirements
------------------------
1. **Gates never auto-resolve** — structural (the allow-list above).
2. **Kill-switch** — a ``.maw/HALT`` sentinel is checked at the **top** of every
   :func:`drive` iteration, so a HALT dropped mid-run stops before any further
   dispatch.
3. **Bounded** — :func:`drive` runs a ``for _ in range(max_iterations)`` loop
   (never ``while True``), one issue at a time (constitution).
4. **Dry-run default** — :func:`drive` defaults ``dry_run=True``; the caller must
   pass ``dry_run=False`` to actually send keys.
"""

from __future__ import annotations

import logging
import os
import re
import secrets
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NamedTuple, Protocol, cast

from bst_coffee.maw.controller import Action, MawState, next_action
from bst_coffee.maw.interrupts import (
    RESOLUTION_MARKER_RE,
    GateContext,
    InterruptParseError,
    apply_resolution,
    interrupt_for,
    parse_interrupt,
    parse_resolution,
    render_comment,
)
from bst_coffee.maw.mailbox import Message, format_message, parse_inbox
from bst_coffee.maw.mission import MissionEnvelope, sign_mission
from bst_coffee.maw.signing import sign_dispatch
from bst_coffee.maw.templates import render, render_signed, template_for

#: Distinguishes "argument omitted" from an explicit None, where None is a
#: meaningful value in its own right (transcripts disabled).
_UNSET: object = object()

# The only action kinds that may reach the Dispatcher — exactly the routing
# kinds next_action can emit. The controller's gate/terminal kinds
# (await_approval, await_merge, await_ci, done) are deliberately ABSENT, so they
# have no structural path to dispatch — this set is the safety primitive, not a
# runtime guard that could be skipped. (route_retro removed in #177: its branch
# is unreachable under the #172/#175 invariant, so an allow-list entry for it
# would be vestigial.)
ROUTING_KINDS: frozenset[str] = frozenset(
    {"route_plan", "route_build", "route_review", "route_fix"}
)

# The human gates the loop must NEVER auto-resolve; reaching one halts drive().
# (await_ci is a non-human wait — drive keeps polling for CI to flip — so it is
# intentionally not here.)
HUMAN_GATES: frozenset[str] = frozenset({"await_approval", "await_merge"})

# Seat number -> P2 role name. Seat == tmux pane: 1=ARCHI, 2=ENGIN, 3=REV.
_ROLE_OF: dict[int, str] = {1: "architect", 2: "engineer", 3: "reviewer"}

# Default kill-switch sentinel; presence halts drive() at the next iteration top.
HALT_PATH = Path(".maw/HALT")

# P6 (#205) — identity-gated authority. Each authority signal requires the
# expected *author identity*, not merely the self-asserted marker text.
#
# BL-2 (pre-publication review): identity is the immutable numeric GitHub
# account id plus the account type, never the login. Logins are reusable:
# `gh … --json` returns bot logins WITHOUT `[bot]`, so a person who registers
# the user account `bst-sa-rev` was indistinguishable from the App bot, and the
# old operator login `BizEraERP` no longer existed at all. An author with no
# integer id (a login-only payload) matches nothing — fail closed.


class Identity(NamedTuple):
    """A trusted GitHub account. ``id``/``type`` are the authority; ``login`` is a label."""

    login: str
    id: int
    type: str  # "User" | "Bot", as REST `user.type` reports it


# The operator account whose comment alone counts as the human +1.
OPERATOR = Identity("bstBizEra", 230689381, "User")
OPERATOR_LOGIN = OPERATOR.login  # display only; never compared
# Per-role App bots whose authorship validates each role's authority signal.
# Engineer is intentionally ABSENT: its work is detected structurally (the PR it
# opens), never by a marker, so it has no authority signal to gate.
ROLE_BOTS: dict[str, Identity] = {
    "architect": Identity("bst-sa-archi[bot]", 293273031, "Bot"),
    "reviewer": Identity("bst-sa-rev[bot]", 293419281, "Bot"),
}


# M-GATE-1 (bstGitea issue 2): operator allowlist of logins whose TYPED
# resolutions carry authority. FAIL-CLOSED at the config layer (binding +1):
# a missing/unreadable/empty allowlist means NO resolution applies to a typed
# interrupt — and the legacy untyped +1 fallback NEVER applies to a gate that
# emitted a typed interrupt (see _typed_approval).
_TRUSTED_RESOLVERS_ENV = "BST_TRUSTED_RESOLVERS"
_DEFAULT_TRUSTED_RESOLVERS_PATH = ".maw/trusted-resolvers"


def load_trusted_resolvers(path: str | Path | None = None) -> frozenset[str]:
    """Load the allowlist (one login per line, ``#`` comments) — fail-closed.

    Any failure (missing/unreadable file) or an empty list yields
    ``frozenset()``, under which :func:`_typed_approval` refuses every typed
    resolution with a loud notice — never a silent downgrade to comment text.
    """
    resolved = Path(
        path
        if path is not None
        else os.environ.get(_TRUSTED_RESOLVERS_ENV, _DEFAULT_TRUSTED_RESOLVERS_PATH)
    )
    try:
        lines = resolved.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        _log.warning("trusted_resolvers unreadable (%s) — failing closed", exc)
        return frozenset()
    logins = frozenset(
        line.strip().removesuffix("[bot]")
        for line in lines
        if line.strip() and not line.strip().startswith("#")
    )
    if not logins:
        _log.warning("trusted_resolvers empty at %s — failing closed", resolved)
    return logins


def _author_of(item: dict) -> str:
    """The normalized login of a comment/review's author; ``''`` if absent.

    Fail-safe (never raises): a missing/``None`` ``author`` or ``login`` yields
    ``""``, which equals no expected login → the signal does NOT count. The login
    is normalized by stripping a trailing ``[bot]`` so it matches whether the API
    returned the suffix (REST) or not (GraphQL ``--json``, which GitHubReader uses).
    """
    login = str(((item.get("author") or {}).get("login")) or "")
    return login.removesuffix("[bot]")


def _is_author(item: dict, who: Identity) -> bool:
    """True only when the item's author has ``who``'s numeric id AND account type.

    Fail closed (never raises): a missing author, a login-only author, a
    non-integer id (``bool`` included, since ``True == 1``) or a type mismatch
    is not ``who``.
    """
    author = item.get("author") or {}
    author_id = author.get("id")
    return (
        type(author_id) is int
        and author_id == who.id
        and author.get("type") == who.type
    )


# --- OS-2 (#234): network-retry resilience + drive() fail-safe halts ---------

# Default bounded retry attempts for a transient gh failure (the drive CLI quotes
# this in its "after N retries" network-halt line).
RETRY_ATTEMPTS = 4
_RETRY_MAX_DELAY = 4.0  # cap the exponential backoff (1, 2, 4s)


def _is_transient_network_error(exc: BaseException) -> bool:
    """True only for a NETWORK-shaped ``gh`` failure that is worth retrying — pure.

    Retry only on the connectivity stderr the overnight outage produced ("could not
    resolve host", "connection timed out", "temporary failure in name resolution").
    A 404 / auth / parse error is **fatal** (the state is wrong, not the network) →
    returns False so :func:`_with_retry` propagates immediately. Anything that is not
    a :class:`subprocess.CalledProcessError` (e.g. a JSON ``ValueError``) is fatal.
    """
    if not isinstance(exc, subprocess.CalledProcessError):
        return False
    stderr = exc.stderr
    if isinstance(stderr, bytes):
        stderr = stderr.decode("utf-8", "replace")
    text = str(stderr or "").lower()
    return any(
        pattern in text
        for pattern in (
            "could not resolve host",
            "connection timed out",
            "temporary failure in name resolution",
        )
    )


def _with_retry(
    fn: Callable[[], object],
    *,
    attempts: int = RETRY_ATTEMPTS,
    base_delay: float = 1.0,
    sleep: Callable[[float], None] = time.sleep,
    retry_on: Callable[[BaseException], bool] = _is_transient_network_error,
) -> object:
    """Call ``fn`` with bounded exponential backoff on a transient error — impure.

    Retries only when ``retry_on(exc)`` is True (default: a transient network
    ``gh`` failure); a fatal error (or the final attempt) re-raises immediately.
    Backoff is ``base_delay * 2**attempt`` capped at 4s (so 1, 2, 4…). ``sleep`` is
    **injected** so tests pass a no-op recorder — no real sleep, same discipline as
    ``fx_cache.resolve_rate``.
    """
    for attempt in range(attempts):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 — re-raised below unless retryable
            if attempt == attempts - 1 or not retry_on(exc):
                raise
            sleep(min(base_delay * (2**attempt), _RETRY_MAX_DELAY))
    raise AssertionError("unreachable")  # pragma: no cover


class DriveResult(NamedTuple):
    """The outcome of one :func:`drive` run — the action trace + the halt reason.

    ``halt`` is the reason the loop stopped: ``await_approval`` / ``await_merge`` /
    ``done`` (the normal terminals), ``network`` (a gh fetch failed after retries —
    safe to re-run), ``stalled`` (no state advance / CI stuck — surfaces the
    operator-push case), ``halted`` (the kill-switch), or ``exhausted``
    (``max_iterations`` reached without a terminal). ``pr`` is the linked PR number
    at halt, if any (for the ``await_merge`` line).
    """

    actions: list[Action]
    halt: str
    pr: int | None


class Reader(Protocol):
    """Reads the raw GitHub state of one issue (and its PR) as a ``gh`` JSON dict."""

    def fetch(self, issue: int) -> dict: ...


class Dispatcher(Protocol):
    """Sends a rendered mission to a tmux pane (seat number == pane number).

    ``issue`` is keyword-only (P-BRAIN v2, #166): the real dispatcher needs it to
    assemble the signed :class:`MissionEnvelope`, so it is threaded through from
    :func:`run_once` rather than embedded in ``text``.
    """

    def dispatch(self, pane: int, text: str, *, issue: int) -> None: ...


def role_of(agent: int | None) -> str:
    """Map a controller seat number to its P2 role name.

    Only routing actions carry a seat; the gate/terminal kinds carry
    ``agent=None`` and never reach this function (they are excluded from
    :data:`ROUTING_KINDS`). Raises on an unknown seat — a defensive assertion,
    not a reachable branch under the allow-list.
    """
    try:
        return _ROLE_OF[agent]  # type: ignore[index]
    except KeyError as exc:
        raise ValueError(f"no role for seat {agent!r}") from exc


def _typed_approval(
    comments: list[dict[str, Any]], *, trusted_resolvers: frozenset[str]
) -> bool | None:
    """Derive ``human_approved`` from typed interrupt/resolution comments.

    ``None`` => no typed interrupt was ever emitted for ``await_approval``, so
    the legacy untyped +1 may apply. ``True``/``False`` => a typed interrupt
    exists and OWNS the gate (binding +1 on bstGitea issue 2): the legacy
    fallback is forbidden, and the bool is the answer. The latest interrupt
    comment for the gate is the open one; the first valid resolution by comment
    order wins; malformed / untrusted-author / stale-hash resolutions are loud
    notices and leave the gate open. With an empty ``trusted_resolvers`` the
    identity floor fails closed: no resolution is applicable at all.
    """
    open_interrupt = None
    for comment in comments:
        try:
            parsed = parse_interrupt(str(comment.get("body", "")))
        except InterruptParseError as exc:
            print(f"NOTICE: malformed interrupt comment ignored ({exc})")
            continue
        if parsed is not None and parsed.gate == "await_approval":
            open_interrupt = parsed
    if open_interrupt is None:
        return None
    if not trusted_resolvers:
        print(
            "NOTICE: trusted_resolvers is empty/missing — failing closed; "
            "no resolution applies, typed gate stays open"
        )
        return False
    for index, comment in enumerate(comments):
        body = str(comment.get("body", ""))
        if RESOLUTION_MARKER_RE.search(body) is None:
            continue
        if _author_of(comment) not in trusted_resolvers:
            print("NOTICE: resolution by untrusted author ignored (gate stays open)")
            continue
        try:
            resolution = parse_resolution(body)
        except InterruptParseError as exc:
            print(f"NOTICE: malformed resolution comment ignored ({exc})")
            continue
        if resolution is None:  # pragma: no cover — marker matched above
            continue
        if resolution.interrupt_id != open_interrupt.id:
            print("NOTICE: stale resolution ignored (the action changed)")
            continue
        try:
            outcome = apply_resolution(open_interrupt, resolution)
        except ValueError as exc:
            print(f"NOTICE: resolution not applicable ({exc})")
            continue
        later = sum(
            1
            for c in comments[index + 1 :]
            if RESOLUTION_MARKER_RE.search(str(c.get("body", "")))
        )
        if later:
            print(f"NOTICE: {later} later resolution comment(s) superseded")
        return outcome in ("approved", "approved_amended")
    return False


def build_state(
    raw: dict,
    *,
    operator: Identity = OPERATOR,
    role_bots: Mapping[str, Identity] | None = None,
    trusted_resolvers: frozenset[str] | None = None,
) -> MawState:
    """Map raw ``gh`` JSON (:class:`Reader` output) into a P1 :class:`MawState`.

    The expected ``raw`` shape is the combined issue+PR view::

        {
          "issue": {"state": "OPEN"|"CLOSED",
                    "comments": [{"body": str, "author": AUTHOR}, ...]},
          "pr": None | {"number": int, "state": "OPEN"|"MERGED"|"CLOSED",
                        "statusCheckRollup": [{"conclusion"|"state": str}, ...],
                        "reviews": [{"state": ..., "author": AUTHOR}, ...]},
        }

    where ``AUTHOR`` is ``{"login": str, "id": int, "type": "User"|"Bot"}``.

    **P6 identity-gating (#205), by numeric id (BL-2):** each authority signal
    requires both the marker text AND the expected author identity, matched by
    :func:`_is_author` (numeric id + account type, never the login). Wrong,
    unknown, missing or login-only author → the signal does NOT count.
    ``operator`` / ``role_bots`` are keyword-only with the module defaults
    (:data:`OPERATOR` / :data:`ROLE_BOTS`); a ``None`` ``role_bots`` sentinel
    resolves to :data:`ROLE_BOTS` (no mutable default). Tests inject custom
    identities to prove the gating follows them.

    *Manual-verify gap (v1):* the live ``gh`` IO around this mapping is **not**
    unit-covered (no live ``gh`` in tests) — acceptable for a supervised,
    dry-run-default driver, flagged honestly per the plan. The pure mapping
    itself (including the new identity gating) IS unit-covered.
    """
    role_bots = role_bots if role_bots is not None else ROLE_BOTS
    architect = role_bots["architect"]
    reviewer = role_bots["reviewer"]

    issue = raw.get("issue") or {}
    pr = raw.get("pr") or {}
    comments = issue.get("comments") or []

    issue_open = str(issue.get("state", "")).upper() == "OPEN"
    # Text AND identity (#205): the marker must be present AND the comment must be
    # authored by the expected role/operator. Fail-safe — any other author → False.
    archi_plan_posted = any(
        "<!-- agent: architect -->" in str(c.get("body", ""))
        and _is_author(c, architect)
        for c in comments
    )
    # M-GATE-1: a typed interrupt, once emitted, OWNS the gate — the legacy
    # untyped +1 below applies ONLY when no typed interrupt exists (binding +1).
    typed = _typed_approval(
        comments, trusted_resolvers=trusted_resolvers or frozenset()
    )
    if typed is not None:
        human_approved = typed
    else:
        human_approved = any(
            "<!-- founder/operator approval -->" in str(c.get("body", ""))
            and _is_author(c, operator)
            for c in comments
        )

    pr_state = str(pr.get("state", "")).upper()
    pr_open = pr_state == "OPEN"
    # #172/#175 invariant pair: terminality is the issue's own open/closed state,
    # never a loosely-linked PR. #158's reader returned no closing-PR ref → pr=None;
    # closure, not PR state, decides. next_action: closed → done; open → never merged.
    # (#172 already forced merged=False for every open issue, so the PR-merge terms
    # were dead for this value; this is their symmetric collapse. `pr` stays in use
    # below for ci/rev_verdict/pr_open.)
    merged = not issue_open

    return MawState(
        issue_open=issue_open,
        archi_plan_posted=archi_plan_posted,
        human_approved=human_approved,
        pr_open=pr_open,
        ci=_ci_of(pr),
        rev_verdict=_verdict_of(pr, reviewer=reviewer),
        merged=merged,
    )


def _ci_of(pr: dict) -> str:
    """Reduce a PR's ``statusCheckRollup`` to one of none/pending/green/red."""
    checks = pr.get("statusCheckRollup") or []
    if not checks:
        return "none"
    outcomes = [
        str(c.get("conclusion") or c.get("state") or "").upper() for c in checks
    ]
    if any(o in ("FAILURE", "ERROR", "CANCELLED", "TIMED_OUT") for o in outcomes):
        return "red"
    if any(o in ("", "PENDING", "IN_PROGRESS", "QUEUED", "EXPECTED") for o in outcomes):
        return "pending"
    return "green"


_REVIEWER_MARKER = "<!-- agent: reviewer -->"
# Verdict tokens anchored at LINE START, after optional markdown emphasis/quote
# chars (``*``/``_``/``>``/whitespace) — a *leading* token only, whole-word
# (``\b``), case-insensitive. A mid-sentence prose mention ("this isn't an LGTM
# yet") never matches, which is what makes the soft-mention case fail safe.
_APPROVE_LINE = re.compile(r"^\s*[*_>\s]*LGTM\b", re.IGNORECASE)
_CHANGES_LINE = re.compile(
    r"^\s*[*_>\s]*(REQUEST[ -]CHANGES|CHANGES[ -]REQUESTED)\b", re.IGNORECASE
)


def _comment_verdict(body: str) -> str | None:
    """Map a REV-authored review *body* to ``"approved"``/``"changes"``/``None``.

    Fail-safe by construction: returns ``None`` unless the body carries the literal
    reviewer marker ``<!-- agent: reviewer -->`` (marker **required**) AND exactly
    one verdict polarity appears as a leading line token. Both polarities present,
    or neither, → ``None`` — an ambiguous review or a soft prose mention never
    auto-approves.

    The marker is used here only as a *label* (its sanctioned grep-provenance role,
    mirroring ``archi_plan_posted``) to **surface the ``await_merge`` halt** for the
    operator. It does **not** authorize merge: a forged marker can at most make
    ``drive()`` halt at ``await_merge``, where the operator still merges by hand —
    the irreducible human gate ("labels, not authorization"). Identity-gating the
    verdict on the reviewer's own identity is the forward hardening once P6 lands
    per-role identities; out of scope here.
    """
    if _REVIEWER_MARKER not in body:
        return None
    lines = body.splitlines()
    approve = any(_APPROVE_LINE.match(line) for line in lines)
    changes = any(_CHANGES_LINE.match(line) for line in lines)
    if approve and not changes:
        return "approved"
    if changes and not approve:
        return "changes"
    return None


def _verdict_of(pr: dict, *, reviewer: Identity = ROLE_BOTS["reviewer"]) -> str:
    """Reduce a PR's ``reviews`` to one of none/approved/changes (latest wins).

    **P6 identity-gating (#205), by numeric id (BL-2):** only reviews authored by
    ``reviewer`` (the REV bot, matched on id + type via :func:`_is_author`) carry
    authority — any other author, including a user account that took the bot's
    login, is skipped (fail-safe). With REV now a *distinct*
    actor from the ENGIN PR-author (#205 Part 2), its real ``--approve`` /
    ``--request-changes`` review fires the explicit-``state`` path below.

    A review's explicit *decisive* ``state`` (``APPROVED``/``CHANGES_REQUESTED``)
    is authoritative and wins over its body. Otherwise (``COMMENTED``/``PENDING``/…)
    the body is consulted via :func:`_comment_verdict`, so a REV ``COMMENTED`` review
    carrying the reviewer marker + a leading ``LGTM``/``REQUEST-CHANGES`` token
    contributes a verdict — the #199 comment-marker fallback, kept intact. A
    non-contributing review (``None``) is skipped, so marker-less or token-less
    reviews change nothing (no regression vs the prior state-only behavior). Across
    the REV-authored reviews, the latest *contributing* one wins.
    """
    reviews = pr.get("reviews") or []
    verdict = "none"
    for review in reviews:
        if not _is_author(review, reviewer):
            continue  # fail-safe: only the REV bot's reviews carry authority (#205)
        state = str(review.get("state", "")).upper()
        if state == "APPROVED":
            contribution: str | None = "approved"  # explicit state wins over body
        elif state == "CHANGES_REQUESTED":
            contribution = "changes"
        else:
            contribution = _comment_verdict(str(review.get("body", "")))
        if contribution is not None:
            verdict = contribution
    return verdict


def _gate_notice(action: Action, issue: int, pr: int | None) -> str:
    """The human-readable line a non-routing action emits (never dispatches).

    M-GATE-1: the two human gates append the rendered typed-interrupt comment
    (canonical JSON + machine marker) after the legacy header line, so the
    operator/driver output carries the exact comment to post. Posting stays
    operator-relayed in v1 — the shell still performs no gate IO here.
    """
    if action.kind in HUMAN_GATES:
        header = (
            f"WAITING-FOR-HUMAN: +1 on #{issue}"
            if action.kind == "await_approval"
            else f"WAITING-FOR-HUMAN: merge PR #{pr}"
        )
        interrupt = interrupt_for(action, GateContext(issue=issue, pr=pr))
        assert interrupt is not None  # human gates always map (totality-tested)
        return header + "\n" + render_comment(interrupt)
    if action.kind == "await_ci":
        return f"WAITING-FOR-CI: #{issue} (PR #{pr})"
    if action.kind == "done":
        return f"DONE: #{issue} fully wound down"
    return f"NOTICE: {action.kind} on #{issue}"


def _dispatch_or_notice(
    action: Action,
    *,
    dispatcher: Dispatcher,
    dry_run: bool,
    issue: int,
    pr: int | None,
) -> None:
    """Dispatch a routing *action* (unless ``dry_run``) or print its gate notice.

    The dispatch half of :func:`run_once`, factored out so :func:`drive` can
    decide once (via :func:`next_action`) and dispatch **at most once** per
    routing need — re-deciding inside the poll-wait would risk a second dispatch
    to an agent that is still mid-work (#239). Dispatch fires **only** when
    ``action.kind in ROUTING_KINDS and not dry_run``; the gate/terminal kinds
    emit a notice, so they have no path to the dispatcher (the structural
    human-gate guarantee).
    """
    if action.kind in ROUTING_KINDS:
        role = role_of(action.agent)
        if dry_run:
            print(
                f"DRY-RUN: would dispatch {action.kind} -> {role} "
                f"(pane {action.agent}) on #{issue}"
            )
        else:
            text = render(template_for(role, issue, pr))
            dispatcher.dispatch(action.agent, text, issue=issue)  # type: ignore[arg-type]
            print(
                f"DISPATCH: {action.kind} -> {role} (pane {action.agent}) on #{issue}"
            )
    else:
        print(_gate_notice(action, issue, pr))


def run_once(
    state: MawState,
    *,
    dispatcher: Dispatcher,
    dry_run: bool,
    issue: int,
    pr: int | None,
) -> Action:
    """Decide and (maybe) dispatch the single next action for one issue.

    Delegates the decision entirely to :func:`next_action` — no branching logic
    is re-implemented here. Mission text comes only from
    ``render(template_for(...))``. Dispatch fires **only** when
    ``action.kind in ROUTING_KINDS and not dry_run``; the gate/terminal kinds
    take the notice branch, so they have no path to the dispatcher. Returns the
    :class:`Action` either way.
    """
    action = next_action(state)
    _dispatch_or_notice(
        action, dispatcher=dispatcher, dry_run=dry_run, issue=issue, pr=pr
    )
    return action


def drive(
    issue: int,
    *,
    reader: Reader,
    dispatcher: Dispatcher,
    max_iterations: int,
    dry_run: bool = True,
    halt_path: Path = HALT_PATH,
    routing_poll_interval: float = 30.0,
    max_routing_polls: int = 20,
    ci_poll_interval: float = 30.0,
    max_ci_polls: int = 20,
    sleep: Callable[[float], None] = time.sleep,
) -> DriveResult:
    """Run the bounded supervised loop for one issue; return a :class:`DriveResult`.

    Each iteration, **in order**: (1) if ``halt_path`` exists -> stop cleanly
    (kill-switch checked at the iteration TOP, so a HALT dropped mid-run stops
    before any further dispatch); (2) ``build_state(reader.fetch(issue))``;
    (3) decide via :func:`next_action`; (4) dispatch a *new* routing need exactly
    once, or poll-wait for an already-dispatched one. The loop is bounded by
    ``max_iterations`` (never ``while True``) and drives one issue at a time
    (constitution).

    Routing poll-wait (#239) — a dispatched agent takes **minutes** to advance the
    state. When the controller returns the **same** routing action over an
    unchanged state, the dispatched agent is still mid-work: ``drive`` poll-waits
    (``sleep(routing_poll_interval)``, injected, capped at ``max_routing_polls``)
    and re-reads **without re-dispatching** — re-sending the mission to a busy pane
    both disrupts the agent and false-stalls in seconds (the bug this closes). A
    routing need is dispatched **once**; subsequent identical reads are polls, not
    re-dispatches. Mirrors the ``await_ci`` poll.

    OS-2 (#234) hardening — the loop halts cleanly (never corrupts) on:
      - a **human gate** (``await_approval``/``await_merge``) or ``done`` — the
        existing behavior, now also surfaced as the :class:`DriveResult` halt reason;
      - **network** — ``reader.fetch`` raised (its own ``_with_retry`` exhausted) →
        no dispatch, no partial action, halt ``network`` (re-runnable);
      - **stalled** — a dispatched routing action makes no state progress after
        ``max_routing_polls`` polls (the operator-push case: a build the bots can't
        push never advances), or CI stays pending past ``max_ci_polls``;
      - ``await_ci`` / routing poll-waits are BOUNDED ``sleep`` (injected) between
        re-fetches — no tight ``gh``-hammering loop.
    """
    actions: list[Action] = []
    # M-GATE-1: load the typed-resolution identity floor once per run
    # (fail-closed: empty/missing/unreadable => no typed resolution applies).
    resolvers = load_trusted_resolvers()
    dispatched_state: MawState | None = None
    routing_polls = 0
    ci_polls = 0
    last_pr: int | None = None
    for _ in range(max_iterations):
        if halt_path.exists():
            print(f"HALT: kill-switch present at {halt_path}; stopping cleanly.")
            return DriveResult(actions, "halted", last_pr)
        try:
            raw = reader.fetch(issue)
        except subprocess.CalledProcessError as exc:
            # GitHubReader.fetch's own _with_retry exhausted → a (transient) gh
            # failure. Fail SAFE: no dispatch, no partial action — halt re-runnably.
            print(f"HALT: network — gh fetch failed after retries on #{issue}: {exc}")
            return DriveResult(actions, "network", last_pr)
        state = build_state(raw, trusted_resolvers=resolvers)
        pr = _pr_number(raw)
        last_pr = pr if pr is not None else last_pr
        action = next_action(state)

        # #239 — a routing action over a state unchanged since we dispatched it:
        # the dispatched agent is still working. Poll-wait (bounded), do NOT
        # re-dispatch. This is the routing analogue of the await_ci poll.
        if (
            action.kind in ROUTING_KINDS
            and dispatched_state is not None
            and state == dispatched_state
        ):
            actions.append(action)
            routing_polls += 1
            if routing_polls > max_routing_polls:
                print(
                    f"HALT: stalled — {action.kind} on #{issue} made no progress "
                    f"after {max_routing_polls} polls"
                )
                return DriveResult(actions, "stalled", last_pr)
            sleep(routing_poll_interval)  # wait for the dispatched agent to advance
            continue

        # A new routing need, a human gate, await_ci, or done: decide + dispatch
        # (a routing kind) or emit the notice (a gate/terminal kind) — exactly once.
        _dispatch_or_notice(
            action, dispatcher=dispatcher, dry_run=dry_run, issue=issue, pr=pr
        )
        actions.append(action)

        if action.kind in HUMAN_GATES:
            return DriveResult(actions, action.kind, last_pr)
        if action.kind == "done":
            return DriveResult(actions, "done", last_pr)

        if action.kind == "await_ci":
            ci_polls += 1
            if ci_polls > max_ci_polls:
                print(
                    f"HALT: stalled — CI still pending after {max_ci_polls} polls on #{issue}"
                )
                return DriveResult(actions, "stalled", last_pr)
            sleep(ci_poll_interval)  # bounded poll — not a tight gh loop
            continue

        # A freshly-dispatched routing action — arm the poll-wait for its pickup.
        dispatched_state = state
        routing_polls = 0

    return DriveResult(actions, "exhausted", last_pr)


def _pr_number(raw: dict) -> int | None:
    """Pull the PR number out of raw ``gh`` JSON, if a PR exists."""
    pr = raw.get("pr") or {}
    number = pr.get("number")
    return int(number) if number is not None else None


def _parse_owner_repo(remote_url: str) -> tuple[str, str]:
    """Parse ``(owner, repo)`` from a git ``origin`` remote URL — pure.

    Handles both forms git emits, with or without a trailing ``.git``:

    - SSH (scp-like): ``git@github.com:OWNER/REPO.git``
    - HTTPS:          ``https://github.com/OWNER/REPO[.git]``

    The slug is discovered from ``git`` (version-stable, always present) rather
    than a ``gh repo view`` JSON field — avoiding exactly the gh-version fragility
    #195 removes. Raises :class:`ValueError` on a URL with no ``OWNER/REPO`` tail.
    """
    url = remote_url.strip()
    if url.endswith(".git"):
        url = url[: -len(".git")]
    if "//" in url:
        # URL form (https://host/…, ssh://git@host/…): drop scheme://host, keep path.
        url = url.split("://", 1)[-1].split("/", 1)[-1]
    elif ":" in url:
        # scp-like SSH form git@host:OWNER/REPO — strip the "git@host:" prefix.
        url = url.split(":", 1)[1]
    parts = [p for p in url.split("/") if p]
    if len(parts) < 2:
        raise ValueError(f"cannot parse owner/repo from remote URL: {remote_url!r}")
    return parts[-2], parts[-1]


class GitHubReader:
    """Real :class:`Reader`: shells ``gh`` to read an issue and its PR as JSON.

    Impure shell — not unit-covered in v1 (no live ``gh`` in tests), consistent
    with the :func:`build_state` manual-verify gap.
    """

    def fetch(self, issue: int) -> dict:
        """Return the combined issue+PR JSON for ``build_state`` to map.

        Three reads, fail-soft on PR resolution so a missing/unresolvable PR
        degrades to ``pr=None`` (today's posture — never a crash):

        1. ``gh issue view <n> --json state,comments,title,number`` — the issue.
        2. The issue's *actually-linked* closing PR, resolved **version-robustly**
           via ``gh api graphql`` over the GraphQL
           ``issue.closedByPullRequestsReferences`` edge — NOT the CLI
           ``--json closedByPullRequestsReferences`` field, which host ``gh``
           2.4.0 lacks (it errored, leaving the loop blind to the PR → #195). The
           ``repository(owner,name)`` slug comes from ``git remote get-url
           origin`` (version-stable) parsed by the pure :func:`_parse_owner_repo`.
        3. ``gh pr view <number> --json number,state,statusCheckRollup,reviews``
           — the linked PR's detail (unchanged).

        *Manual-verify gap:* the live-CLI IO is not unit-covered (no live ``gh``
        in tests), consistent with :func:`build_state`; the command shape + parse
        ARE covered via argv-dispatching subprocess mocks, and the live-CLI
        acceptance of the ``gh api graphql`` args stays operator-verified (the
        ``worktree-freshness`` §5 ops smoke-check).
        """
        import json

        # OS-2 (#234): the network read is wrapped in bounded retry+backoff so a
        # transient blip ("could not resolve host", the overnight outage) is absorbed
        # rather than crashing drive(); a fatal 404/auth propagates (no retry) and
        # drive() halts safely. The check=False graphql/pr reads below are already
        # fail-soft (no exception to retry).
        issue_raw = _with_retry(
            lambda: subprocess.run(
                # title,number are surfaced for the read-only status board (#169);
                # build_state ignores them, summarize() reads them off raw["issue"].
                [
                    "gh",
                    "issue",
                    "view",
                    str(issue),
                    "--json",
                    # comments come from REST below (BL-2): `--json` authors are
                    # login-only, with no numeric id to gate authority on.
                    "state,title,number",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
        )
        # Resolve the issue's *actually-linked* closing PR, not any body-mention
        # (#172), **version-robustly**: host gh 2.4.0 lacks the CLI
        # `--json closedByPullRequestsReferences` field (#195), so query the same
        # edge over `gh api graphql`, which is CLI-version-independent. The
        # owner/repo slug comes from `git remote get-url origin` (version-stable)
        # via the pure _parse_owner_repo — not a gh-version-fragile `gh repo view`.
        owner, repo = _parse_owner_repo(
            subprocess.run(
                ["git", "remote", "get-url", "origin"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
        )
        ref_raw = subprocess.run(
            [
                "gh",
                "api",
                "graphql",
                "-f",
                (
                    "query=query($owner:String!,$repo:String!,$number:Int!){"
                    "repository(owner:$owner,name:$repo){issue(number:$number){"
                    "closedByPullRequestsReferences(first:10,includeClosedPrs:true){"
                    "nodes{number state}}}}}"
                ),
                "-f",
                f"owner={owner}",
                "-f",
                f"repo={repo}",
                "-F",
                f"number={issue}",  # -F = typed (Int) var; -f = String var
            ],
            capture_output=True,
            text=True,
            check=False,  # fail-soft: a graphql error degrades to pr=None below
        )
        # Defensive parse: empty stdout, malformed JSON, or a GraphQL `errors`
        # payload (repository/issue resolved to null) all collapse to no nodes
        # -> pr=None, preserving today's posture (never crash).
        try:
            payload = json.loads(ref_raw.stdout or "{}") or {}
        except ValueError:
            payload = {}
        nodes = (
            (
                (
                    ((payload.get("data") or {}).get("repository") or {}).get("issue")
                    or {}
                ).get("closedByPullRequestsReferences")
                or {}
            ).get("nodes")
        ) or []
        pr = None
        if nodes:
            pr_number = (nodes[0] or {}).get("number")
            if pr_number is not None:
                pr_raw = subprocess.run(
                    [
                        "gh",
                        "pr",
                        "view",
                        str(pr_number),
                        "--json",
                        "number,state,statusCheckRollup,reviews",
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if pr_raw.stdout.strip():
                    pr = json.loads(pr_raw.stdout)
                    pr["reviews"] = [
                        {
                            "state": str(r.get("state") or ""),
                            "body": str(r.get("body") or ""),
                            "author": _rest_author(r.get("user")),
                        }
                        for r in _rest_items(
                            f"repos/{owner}/{repo}/pulls/{pr_number}/reviews"
                        )
                    ]
        issue_doc = json.loads(issue_raw.stdout)
        issue_doc["comments"] = [
            {"body": str(c.get("body") or ""), "author": _rest_author(c.get("user"))}
            for c in _rest_items(f"repos/{owner}/{repo}/issues/{issue}/comments")
        ]
        return {"issue": issue_doc, "pr": pr}


def _rest_author(user: object) -> dict:
    """Map a REST ``user`` object to the ``AUTHOR`` shape :func:`build_state` gates on."""
    user = user if isinstance(user, dict) else {}
    return {
        "login": str(user.get("login") or ""),
        "id": user.get("id"),
        "type": user.get("type"),
    }


def _rest_items(path: str) -> list[dict]:
    """GET every page of a REST list via ``gh api --paginate``.

    Fail-soft to ``[]`` (a gh error, empty output or malformed JSON). For
    authority that is fail-closed: no comments/reviews means no signal counts.
    ``--paginate`` prints one JSON array per page back to back, so the pages
    are decoded in sequence rather than with a single ``json.loads``.
    """
    import json

    text = (
        subprocess.run(
            ["gh", "api", "--paginate", path],
            capture_output=True,
            text=True,
            check=False,
        ).stdout
        or ""
    ).strip()
    items: list[dict] = []
    decoder = json.JSONDecoder()
    pos = 0
    while pos < len(text):
        try:
            page, pos = decoder.raw_decode(text, pos)
        except ValueError:
            return []
        if isinstance(page, list):
            items.extend(p for p in page if isinstance(p, dict))
        while pos < len(text) and text[pos].isspace():
            pos += 1
    return items


def list_closed_issues(limit: int = 30) -> list[int]:
    """Return recently-closed issue numbers via ``gh issue list`` — BOUNDED window.

    Reads at most ``limit`` (default 30) closed issues — a deliberately bounded
    recent window, **never** all history — so the #216 rrr-coverage advisory stays
    cheap and noise-free. The window knob lives here in the impure shell, not in the
    pure :func:`~bst_coffee.maw.status.rrr_coverage` core. Returns the numbers in
    ``gh``'s order (newest-first). Impure shell — not unit-covered (no live ``gh``
    in tests), consistent with :class:`GitHubReader`.
    """
    import json

    result = subprocess.run(
        [
            "gh",
            "issue",
            "list",
            "--state",
            "closed",
            "--limit",
            str(limit),
            "--json",
            "number",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    issues = json.loads(result.stdout or "[]") or []
    return [int(i["number"]) for i in issues if i.get("number") is not None]


class GitHubMailbox:
    """Fence-native agent↔agent channel over GitHub comments (P5, #182).

    The thin impure transport for the pure :mod:`bst_coffee.maw.mailbox` core,
    beside :class:`GitHubReader`/:class:`TmuxDispatcher` in this established seam.
    It shells ``gh`` only and owns **no decision logic**: every decision (render,
    extract, validate, address-filter) is delegated to the pure core, which IS
    fully unit-tested. Impure shell — NOT unit-covered (no live ``gh`` in tests),
    consistent with the :class:`GitHubReader` / :func:`build_state` manual-verify
    gap.

    **No authority:** like the pure core it wraps, a posted/polled message is
    pure coordination — it never conveys an approval/merge and never bypasses a
    human gate; the human gates live entirely in the controller/orchestrator
    decision path, which this channel cannot reach.
    """

    def post(self, msg: Message) -> None:
        """Post ``msg`` to its issue thread as a ``gh`` comment (formatted core body)."""
        subprocess.run(
            ["gh", "issue", "comment", str(msg.issue), "--body", format_message(msg)],
            check=True,
        )

    def poll(self, issue: int, *, recipient: int) -> tuple[Message, ...]:
        """Read ``issue``'s comments and return the inbox addressed to ``recipient``.

        Reads via ``gh issue view --json comments``, joins the comment bodies, and
        hands the raw text to the pure :func:`parse_inbox` — all extraction,
        validation, and addressing happen there (fail-closed).
        """
        import json

        raw = subprocess.run(
            ["gh", "issue", "view", str(issue), "--json", "comments"],
            capture_output=True,
            text=True,
            check=True,
        )
        comments = (json.loads(raw.stdout or "{}") or {}).get("comments") or []
        text = "\n".join(str(c.get("body", "")) for c in comments)
        return parse_inbox(text, recipient=recipient)


# Env var naming the operator private-key PEM file the default signer reads. The
# key is file-only — read straight into sign_mission, never logged or written
# into mission text (same trust root / key as scripts/mint-manifest.py).
_OPERATOR_KEY_ENV = "BST_OPERATOR_KEY_PATH"
_DEFAULT_OPERATOR_KEY_PATH = "operator.key.pem"

# P6 (#346): env var naming the HMAC-SHA256 secret file for the second signing layer.
# Distinct from _OPERATOR_KEY_ENV (Ed25519 PEM path); the file contains raw secret
# bytes (any length — HMAC-SHA256 accepts arbitrary key sizes).
_HMAC_KEY_ENV = "BST_OPERATOR_KEY"

_log = logging.getLogger(__name__)

# The operator-side signer: builds a fully-signed envelope from an unsigned one.
# Injectable into TmuxDispatcher (record-and-passthrough in tests); the default
# touches the private key.
Signer = Callable[[MissionEnvelope], MissionEnvelope]


def _operator_key_signer(env_unsigned: MissionEnvelope) -> MissionEnvelope:
    """Default :data:`Signer`: sign with the operator key from the key-path env var.

    Reads ``$BST_OPERATOR_KEY_PATH`` (default ``operator.key.pem``) as raw PEM
    bytes and delegates to the P0 :func:`sign_mission`. The single private-key
    touch in the live path. Key material is read straight into ``sign_mission``
    and never returned, logged, or placed in the mission text — only the
    resulting signature ever leaves this function.
    """
    key_path = os.environ.get(_OPERATOR_KEY_ENV, _DEFAULT_OPERATOR_KEY_PATH)
    privkey_pem = Path(key_path).read_bytes()
    return sign_mission(env_unsigned, privkey_pem)


def _load_hmac_secret() -> bytes | None:
    """Load the HMAC-SHA256 shared secret from the path named by ``BST_OPERATOR_KEY``.

    Returns ``None`` with a WARNING when the env var is absent or the file is
    unreadable — the caller dispatches without the ``X-BST-Sig`` header (graceful
    degradation; dispatch is never blocked). Injectable in tests via
    ``TmuxDispatcher(hmac_secret_loader=...)``.
    """
    path = os.environ.get(_HMAC_KEY_ENV)
    if not path:
        return None
    try:
        return Path(path).read_bytes()
    except OSError as exc:
        _log.warning(
            "BST_OPERATOR_KEY unreadable (%s) — dispatching without X-BST-Sig", exc
        )
        return None


class _SignedDispatcherBase:
    """Operator-side signing shared by every :class:`Dispatcher` transport.

    Signing is the security boundary; the transport is not. Keeping the envelope
    construction here means a second transport cannot quietly ship a weaker
    envelope than the first — a new backend inherits the ts/nonce minting, the
    operator signature and the P7 HMAC header, and can only choose how the
    already-signed bytes travel.

    Subclasses implement ``dispatch`` and call :meth:`_sign_mission` for the body.
    """

    def __init__(
        self,
        signer: Signer | None = None,
        hmac_secret_loader: Callable[[], bytes | None] | None = None,
    ) -> None:
        # Operator-side signer (impure: touches the private key). Default reads
        # operator.key.pem; injectable for tests (record-and-passthrough).
        self.signer: Signer = signer if signer is not None else _operator_key_signer
        # P6 (#346): HMAC-SHA256 secret loader — injectable for tests (no real
        # key file needed). Default reads BST_OPERATOR_KEY path at dispatch time.
        self._hmac_secret_loader: Callable[[], bytes | None] = (
            hmac_secret_loader if hmac_secret_loader is not None else _load_hmac_secret
        )

    def _sign_mission(self, pane: int, text: str, *, issue: int) -> str:
        """Build, sign and render the verify-first mission body for ``pane``."""
        unsigned = MissionEnvelope(
            issue=issue,
            agent=pane,
            steps=text,
            ts=self._mint_ts(),
            nonce=self._mint_nonce(),
            sig="",
        )
        # P7 (#378): collapse HMAC prepend into render_signed — pure layer owns both.
        # Graceful degradation: absent/unreadable key → WARNING, no X-BST-Sig header.
        secret = self._hmac_secret_loader()
        if secret is None:
            _log.warning("BST_OPERATOR_KEY not set — dispatching without X-BST-Sig")
            hmac_hex: str | None = None
        else:
            hmac_hex = sign_dispatch(unsigned, secret)
        return render_signed(self.signer(unsigned), hmac_hex=hmac_hex)

    def _mint_ts(self) -> str:
        """Mint an ISO-8601 UTC timestamp for the envelope (impure clock)."""
        return datetime.now(UTC).isoformat()

    def _mint_nonce(self) -> str:
        """Mint a random hex nonce for the envelope (impure randomness)."""
        return secrets.token_hex(16)


class TmuxDispatcher(_SignedDispatcherBase):
    """Real :class:`Dispatcher`: signs a mission, then ``tmux send-keys`` to a pane.

    Targets ``{window}.{pane}`` (window ``brain`` by default), as the
    vily/operator seat. P-BRAIN v2 (#166): the dispatcher is the impure shell that
    **signs** each mission. It mints the ``ts``/``nonce`` here (clock/randomness is
    impure — kept out of the pure cores), builds the unsigned
    :class:`MissionEnvelope` over the canonical body (``text``), signs it via
    ``signer`` (default: the operator key), and dispatches the verify-first wrapped
    text from :func:`~bst_coffee.maw.templates.render_signed`. Impure shell — not
    unit-covered for live tmux/key IO (the signing seam IS covered via an injected
    signer).
    """

    def __init__(
        self,
        window: str = "brain",
        enter_gap: float = 0.0,
        clear_settle: float = 0.4,
        signer: Signer | None = None,
        hmac_secret_loader: Callable[[], bytes | None] | None = None,
    ) -> None:
        super().__init__(signer=signer, hmac_secret_loader=hmac_secret_loader)
        self.window = window
        # Tiny inter-Enter pause (impure shell only) so Claude Code registers the
        # first submit before the second; it is NOT a send-keys and must stay out
        # of the asserted dispatch sequence.
        self.enter_gap = enter_gap
        # Settle pause AFTER the /clear Enter (#192 Part 1): without it the large
        # mission body races /clear and lands in scrollback, not the fresh input.
        # Impure shell only; like enter_gap it is NOT a tmux call and stays out of
        # the asserted command sequence (its ordering is asserted via a sentinel).
        self.clear_settle = clear_settle

    def dispatch(self, pane: int, text: str, *, issue: int) -> None:
        """Sign ``text`` then autonomously dispatch it to ``{window}.{pane}``.

        P-BRAIN v2 (#166): ``text`` is the canonical v1.1 body (the bytes P0
        signs). The dispatcher mints ``ts``/``nonce`` (impure clock/randomness),
        builds the unsigned envelope ``(issue, agent=pane, steps=text, ts, nonce,
        sig="")``, signs it, and renders the verify-first signed text via
        ``render_signed`` — the operator-signed bytes are wrapped verbatim beneath
        the Step-0 verify instruction + ``MAW-SIGNED`` header, so the agent
        reconstructs and re-checks the exact signed bytes before acting.

        It then emits the ordered autonomous dispatch sequence, each step its own
        call, so a forged-context bleed can't survive a dispatch. #192 Part 1
        formalizes the live-validated hardening from ``scripts/_demo_drive.py``:
        a **settle pause** after the ``/clear`` Enter (so the mission doesn't race
        the clearing prompt into scrollback) and a **bracketed ``tmux load-buffer``
        / ``paste-buffer``** for the mission body (``send-keys`` collapse-flaked the
        multiline submit). Steps 1-4 and the trailing double-Enter are unchanged:

        1. ``Escape``                 — drop any stray/partial input
        2. ``C-u``                    — kill the input line
        3. ``-- /clear``              — type ``/clear`` (fresh context)
        4. ``Enter``                  — submit ``/clear``
           *(settle pause — let the fresh prompt land before pasting)*
        5a. ``load-buffer -b maw-<pane> -``        — load the signed mission (via stdin)
        5b. ``paste-buffer -d -p -b maw-<pane>``   — bracketed (``-p``) paste, then drop (``-d``)
        6. ``Enter``                  — submit (1st)
        7. ``Enter``                  — submit (2nd; defeats paste-collapse "paste again to expand")

        The only non-tmux actions are the negligible settle / inter-Enter pauses,
        kept in this impure shell and absent from the asserted call list.
        """
        body = self._sign_mission(pane, text, issue=issue)

        target = f"{self.window}.{pane}"
        buffer_name = f"maw-{pane}"

        # OS-2 (#234): a LIGHTER retry (2 attempts, short backoff) around each tmux
        # call — a busy pane can transiently fail a send. tmux calls are atomic per
        # invocation (a failed send-keys sends nothing), so a retry can't double-send.
        # On success the call runs once, so the asserted #192 sequence is unchanged.
        def _tmux(fn: Callable[[], object]) -> None:
            _with_retry(
                fn,
                attempts=2,
                base_delay=0.2,
                retry_on=lambda exc: isinstance(exc, subprocess.CalledProcessError),
            )

        def send(*keys: str) -> None:
            _tmux(
                lambda: subprocess.run(
                    ["tmux", "send-keys", "-t", target, *keys], check=True
                )
            )

        send("Escape")  # 1. drop stray/partial input
        send("C-u")  # 2. kill the input line
        send("--", "/clear")  # 3. type /clear
        send("Enter")  # 4. submit /clear → fresh context
        self._settle()  # settle pause (NOT a tmux call) — let /clear land first
        # 5. bracketed buffer paste of the signed mission (collapse-proof, #192):
        #    load the body into a per-pane tmux buffer via stdin, then paste it
        #    with -p (bracketed, so Claude Code treats it as one paste) and -d
        #    (delete the buffer afterward — no leak across dispatches).
        _tmux(
            lambda: subprocess.run(
                ["tmux", "load-buffer", "-b", buffer_name, "-"],
                input=body,
                text=True,
                check=True,
            )
        )
        _tmux(
            lambda: subprocess.run(
                ["tmux", "paste-buffer", "-d", "-p", "-b", buffer_name, "-t", target],
                check=True,
            )
        )
        send("Enter")  # 6. submit (1st)
        self._pause()  # inter-Enter gap (NOT a send-keys)
        send("Enter")  # 7. submit (2nd; defeats paste-collapse)

    def _settle(self) -> None:
        """Pause after the /clear Enter so the fresh prompt is ready before paste.

        Impure shell only (#192 Part 1): never a tmux call, so it is absent from
        the asserted command sequence; its *ordering* (after the /clear Enter,
        before the buffer paste) is asserted via a sentinel in the tests.
        """
        if self.clear_settle > 0:
            import time

            time.sleep(self.clear_settle)

    def _pause(self) -> None:
        """Negligible inter-Enter delay; impure, never an asserted send-keys."""
        if self.enter_gap > 0:
            import time

            time.sleep(self.enter_gap)


class SubprocessDispatcher(_SignedDispatcherBase):
    """Cross-platform :class:`Dispatcher`: runs the agent with the mission on stdin.

    :class:`TmuxDispatcher` delivers a mission by typing it into a live TUI —
    Escape, ``C-u``, ``/clear``, a settle pause, a bracketed buffer paste, then two
    Enters. Every step of that exists to survive a terminal, and tmux has no
    Windows equivalent: Windows Terminal exposes no scriptable ``send-keys`` or
    ``load-buffer``. Rather than reconstruct keystroke injection on a platform that
    resists it, this transport hands the signed bytes to the agent process
    directly.

    That removes the failure modes the keystroke path had to be hardened against
    — no race between ``/clear`` and the mission body (#192 Part 1), no
    paste-collapse needing a second Enter, no settle pause to tune — and it is
    unit-testable without a terminal, because the whole transport is one
    ``runner`` call. ``mission.py`` already records that the pane channel is
    unauthenticated; this one is no more authenticated, but it is at least
    deterministic.

    **The signed envelope is unchanged.** Signing lives in
    :class:`_SignedDispatcherBase`, so the agent verifies exactly the same bytes
    it would have received through a pane. What differs is only the pipe.

    What is genuinely lost: an operator cannot watch three panes work. The
    trade is observability for portability and determinism, and it is a runtime
    choice — both transports satisfy the same Protocol, so a deployment picks one
    without either being compiled in.
    """

    #: Default headless agent invocation. The mission arrives on stdin rather than
    #: as an argv element: mission bodies are multi-line and can exceed argv limits,
    #: and stdin keeps the signed text out of the process table.
    DEFAULT_AGENT_CMD: tuple[str, ...] = ("claude", "-p")

    def __init__(
        self,
        agent_cmd: Sequence[str] | None = None,
        seat_cwd: Callable[[int], Path] | None = None,
        timeout: float | None = 1800.0,
        runner: Callable[..., subprocess.CompletedProcess] | None = None,
        transcript_dir: Path | None | object = _UNSET,
        signer: Signer | None = None,
        hmac_secret_loader: Callable[[], bytes | None] | None = None,
    ) -> None:
        super().__init__(signer=signer, hmac_secret_loader=hmac_secret_loader)
        # Sentinel, not None: None is a meaningful value here (transcripts off),
        # so it cannot double as "caller said nothing".
        self.transcript_dir: Path | None = (
            _default_transcript_dir()
            if transcript_dir is _UNSET
            else cast("Path | None", transcript_dir)
        )
        self.agent_cmd = tuple(agent_cmd) if agent_cmd else self.DEFAULT_AGENT_CMD
        # Seat number -> working directory. Defaults to the agent worktree layout
        # (agents/<n>) so a seat keeps operating on its own checkout, exactly as a
        # pane-bound agent does.
        self._seat_cwd = seat_cwd if seat_cwd is not None else _default_seat_cwd
        self.timeout = timeout
        # Injectable so tests exercise the transport without spawning an agent.
        self._runner: Callable[..., subprocess.CompletedProcess] = (
            runner if runner is not None else subprocess.run
        )

    def dispatch(self, pane: int, text: str, *, issue: int) -> None:
        """Sign ``text`` and run the agent for ``pane`` with the body on stdin.

        Fails LOUDLY. A dispatch that silently did nothing would leave the
        controller believing a seat is working when it is not, and the loop would
        wait on a mission that was never delivered — the same class of silent lie
        ``mailbox.py`` documents for the cross-fence pane channel.
        """
        body = self._sign_mission(pane, text, issue=issue)
        cwd = self._seat_cwd(pane)

        result = _with_retry(
            lambda: self._runner(
                list(self.agent_cmd),
                input=body,
                text=True,
                capture_output=True,
                cwd=str(cwd),
                timeout=self.timeout,
            ),
            attempts=2,
            base_delay=0.2,
            retry_on=lambda exc: isinstance(
                exc, subprocess.TimeoutExpired | subprocess.CalledProcessError
            ),
        )

        self._record(pane, issue, result)

        if result.returncode != 0:
            raise RuntimeError(
                f"dispatch to seat {pane} (issue #{issue}) failed: "
                f"{' '.join(self.agent_cmd)} exited {result.returncode}; "
                f"stderr={(result.stderr or '')[-500:]!r}"
            )

    def _record(self, pane: int, issue: int, result: object) -> None:
        """Append this dispatch's output to the seat's transcript.

        A pane-bound agent is observable for free: an operator attaches and reads
        it. This transport captured stdout and stderr and then discarded both
        unless the run failed, so a successful mission left no trace of what the
        agent actually did — strictly less observable than the transport it
        replaces, which was not part of the trade.

        Append-only, one file per seat, matching the repo's extend-only doctrine:
        the record of what a seat did is not rewritten by what it does next.

        Best-effort but never silent. A transcript is observability, not
        enforcement, so a full disk must not turn a successful dispatch into a
        failure — but it must not vanish quietly either, or the absence of a
        record becomes indistinguishable from the absence of work.
        """
        directory = self.transcript_dir
        if directory is None:
            return
        stdout = getattr(result, "stdout", "") or ""
        stderr = getattr(result, "stderr", "") or ""
        code = getattr(result, "returncode", "?")
        entry = (
            f"\n===== seat {pane} · issue #{issue} · {self._mint_ts()} · "
            f"exit {code} =====\n"
            f"--- stdout ---\n{stdout}\n"
            f"--- stderr ---\n{stderr}\n"
        )
        try:
            directory.mkdir(parents=True, exist_ok=True)
            with (directory / f"seat-{pane}.log").open("a", encoding="utf-8") as handle:
                handle.write(entry)
        except OSError as exc:
            _log.warning("transcript for seat %s not written (%s)", pane, exc)


def _default_transcript_dir() -> Path:
    """``<repo>/runs/transcripts`` — runtime output, gitignored."""
    return Path(__file__).resolve().parents[3] / "runs" / "transcripts"


def _default_seat_cwd(pane: int) -> Path:
    """Worktree for a seat: ``<repo>/agents/<pane>``, mirroring the pane layout."""
    return Path(__file__).resolve().parents[3] / "agents" / str(pane)


#: Selects the mission transport. Unset follows the platform.
TRANSPORT_ENV: str = "BST_MAW_TRANSPORT"
_TRANSPORTS: tuple[str, ...] = ("tmux", "subprocess")


def make_dispatcher(
    *,
    window: str = "brain",
    env: Mapping[str, str] | None = None,
    platform: str | None = None,
) -> Dispatcher:
    """Build the mission transport this deployment should use.

    ``BST_MAW_TRANSPORT`` chooses explicitly — ``tmux`` or ``subprocess``. Unset,
    the choice follows the platform: tmux does not exist on Windows, so defaulting
    to it there would surface as a FileNotFoundError from a subprocess call in the
    middle of a dispatch, long after the run looked healthy. Choosing at startup
    turns that into a decision rather than a crash.

    An unrecognised value is a hard error, never a silent fallback to the default:
    a typo in the deployment env would otherwise select a transport the operator
    did not ask for, which on this seam means missions delivered by a mechanism
    nobody chose.
    """
    env = os.environ if env is None else env
    platform = sys.platform if platform is None else platform

    choice = env.get(TRANSPORT_ENV, "").strip().lower()
    if not choice:
        choice = "subprocess" if platform == "win32" else "tmux"

    if choice == "subprocess":
        return SubprocessDispatcher()
    if choice == "tmux":
        if platform == "win32":
            raise ValueError(
                f"{TRANSPORT_ENV}=tmux is not available on Windows — "
                f"tmux has no Windows build; use 'subprocess'"
            )
        return TmuxDispatcher(window=window)

    raise ValueError(
        f"unknown {TRANSPORT_ENV}={choice!r}; expected one of {_TRANSPORTS}"
    )
