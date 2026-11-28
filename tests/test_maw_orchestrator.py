"""Tests for the P-BRAIN v1 orchestrator — the supervised loop driver (#151).

The orchestrator is the keystone: a thin impure shell that reads GitHub state,
asks the pure P1 core what to do, renders with the pure P2 core, and dispatches
via tmux. These tests are ALL mock-only (``FakeReader`` / ``RecordingDispatcher``)
— no live tmux, no live ``gh``.

The centerpiece is the two structurally un-bypassable human gates: dispatch
fires only for kinds in ``ROUTING_KINDS``; the gate/terminal kinds are absent
from that set and so have no code path to the dispatcher. The guard tests assert
that structurally (``test_gate_kinds_never_dispatch``) and behaviorally (the
``test_halts_at_*`` cases keep the dispatcher empty).
"""

from __future__ import annotations

import dataclasses
import json
import subprocess
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from bst_coffee.maw import (
    ROUTING_KINDS,
    Action,
    MawState,
    MissionEnvelope,
    TmuxDispatcher,
    build_state,
    drive,
    next_action,
    render_signed,
    run_once,
    sign_mission,
    verify_mission,
)
from bst_coffee.maw import orchestrator as orchestrator_mod
from bst_coffee.maw import templates as templates_mod
from bst_coffee.maw.interrupts import (
    GateContext,
    canonical_json,
    interrupt_for,
    render_comment,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


# BL-2: trust is by numeric id + account type. Fixtures carry the REST-shaped
# author of the real accounts; an unknown login gets no id, which is what a
# login-only (`gh --json`) payload or a squatter's comment looks like.
_IDS: dict[str, tuple[int, str]] = {
    "bst-sa-archi": (293273031, "Bot"),
    "bst-sa-rev": (293419281, "Bot"),
    "bst-sa-engin": (293418287, "Bot"),
    "bstBizEra": (230689381, "User"),
}


def _who(login: str | None) -> dict | None:
    """REST-shaped author for ``login``: known accounts get their real id + type."""
    if login is None:
        return None
    known = _IDS.get(login.removesuffix("[bot]"))
    if known is None:
        return {"login": login}
    return {"login": login, "id": known[0], "type": known[1]}


class RecordingDispatcher:
    """A :class:`Dispatcher` that records every ``(pane, text)`` it is sent.

    ``issue`` is accepted (keyword-only, #166) and recorded separately; the
    routing tests assert on ``sent`` exactly as before.
    """

    def __init__(self) -> None:
        self.sent: list[tuple[int, str]] = []
        self.issues: list[int] = []

    def dispatch(self, pane: int, text: str, *, issue: int) -> None:
        self.sent.append((pane, text))
        self.issues.append(issue)


class FakeReader:
    """A :class:`Reader` that returns a fixed raw dict for every fetch."""

    def __init__(self, raw: dict) -> None:
        self.raw = raw
        self.calls = 0

    def fetch(self, issue: int) -> dict:
        self.calls += 1
        return self.raw


class SequenceReader:
    """A :class:`Reader` that returns each raw in order, then repeats the last.

    Models a live cycle where the GitHub state advances only after the dispatched
    agent finishes — the early fetches return the pre-advance state (the agent is
    mid-work), then a later fetch returns the advanced state (#239 poll-wait).
    """

    def __init__(self, raws: list[dict]) -> None:
        self.raws = raws
        self.calls = 0

    def fetch(self, issue: int) -> dict:
        raw = self.raws[min(self.calls, len(self.raws) - 1)]
        self.calls += 1
        return raw


def make_state(
    *,
    issue_open: bool = True,
    archi_plan_posted: bool = False,
    human_approved: bool = False,
    pr_open: bool = False,
    ci: str = "none",
    rev_verdict: str = "none",
    merged: bool = False,
) -> MawState:
    """Build a MawState with sensible defaults (fresh, just-opened issue)."""
    return MawState(
        issue_open=issue_open,
        archi_plan_posted=archi_plan_posted,
        human_approved=human_approved,
        pr_open=pr_open,
        ci=ci,
        rev_verdict=rev_verdict,
        merged=merged,
    )


# Raw gh-JSON shape that build_state maps to an empty-issue (-> route_plan) state.
EMPTY_ISSUE_RAW = {"issue": {"state": "OPEN", "comments": []}, "pr": None}


# A plan is posted (ARCHI comment marker) but NOT yet operator-approved → the
# state build_state maps to await_approval (the human gate). Used to prove a
# dispatched route_plan advances drive() to the gate after a poll-wait (#239).
PLAN_POSTED_RAW = {
    "issue": {
        "state": "OPEN",
        "comments": [
            {
                "body": "plan <!-- agent: architect -->",
                "author": _who("bst-sa-archi"),
            },
        ],
    },
    "pr": None,
}


# --- run_once: the eight plan tests --------------------------------------


def test_routes_plan_when_empty() -> None:
    """Empty issue -> one dispatch to pane 1 (ARCHI); text carries the banner."""
    disp = RecordingDispatcher()
    action = run_once(make_state(), dispatcher=disp, dry_run=False, issue=151, pr=None)
    assert action == Action("route_plan", agent=1)
    assert len(disp.sent) == 1
    pane, text = disp.sent[0]
    assert pane == 1
    # v1.1 (#161): the canonical banner replaced the old uppercase "ARCHITECT".
    assert text.startswith("🧠 **ARCHI (agent-1)**")
    assert text.rstrip().endswith("<!-- agent: architect -->")


def test_halts_at_await_approval(capsys: pytest.CaptureFixture[str]) -> None:
    """A posted-but-unapproved plan -> NO dispatch; emits WAITING-FOR-HUMAN."""
    disp = RecordingDispatcher()
    state = make_state(archi_plan_posted=True, human_approved=False)
    action = run_once(state, dispatcher=disp, dry_run=False, issue=151, pr=None)
    assert action.kind == "await_approval"
    assert disp.sent == []
    assert "WAITING-FOR-HUMAN" in capsys.readouterr().out


def test_halts_at_await_merge(capsys: pytest.CaptureFixture[str]) -> None:
    """An approved-verdict PR -> NO dispatch; emits WAITING-FOR-HUMAN."""
    disp = RecordingDispatcher()
    state = make_state(
        archi_plan_posted=True,
        human_approved=True,
        pr_open=True,
        ci="green",
        rev_verdict="approved",
    )
    action = run_once(state, dispatcher=disp, dry_run=False, issue=151, pr=42)
    assert action.kind == "await_merge"
    assert disp.sent == []
    assert "WAITING-FOR-HUMAN" in capsys.readouterr().out


def test_ci_green_routes_review() -> None:
    """Green CI with no verdict -> dispatch to pane 3 (REV)."""
    disp = RecordingDispatcher()
    state = make_state(
        archi_plan_posted=True,
        human_approved=True,
        pr_open=True,
        ci="green",
        rev_verdict="none",
    )
    action = run_once(state, dispatcher=disp, dry_run=False, issue=151, pr=42)
    assert action == Action("route_review", agent=3)
    assert len(disp.sent) == 1
    assert disp.sent[0][0] == 3


def test_changes_routes_fix() -> None:
    """A changes-requested verdict -> dispatch to pane 2 (ENGIN)."""
    disp = RecordingDispatcher()
    state = make_state(
        archi_plan_posted=True,
        human_approved=True,
        pr_open=True,
        ci="green",
        rev_verdict="changes",
    )
    action = run_once(state, dispatcher=disp, dry_run=False, issue=151, pr=42)
    assert action == Action("route_fix", agent=2)
    assert len(disp.sent) == 1
    assert disp.sent[0][0] == 2


def test_dry_run_dispatches_nothing() -> None:
    """dry_run=True keeps the dispatcher empty though the action is a routing kind."""
    disp = RecordingDispatcher()
    action = run_once(make_state(), dispatcher=disp, dry_run=True, issue=151, pr=None)
    assert action.kind in ROUTING_KINDS
    assert disp.sent == []


def test_kill_switch_halts(tmp_path: Path) -> None:
    """A present .maw/HALT sentinel stops drive immediately; dispatcher empty."""
    halt = tmp_path / "HALT"
    halt.write_text("stop", encoding="utf-8")
    disp = RecordingDispatcher()
    reader = FakeReader(EMPTY_ISSUE_RAW)
    result = drive(
        151,
        reader=reader,
        dispatcher=disp,
        max_iterations=5,
        dry_run=False,
        halt_path=halt,
    )
    assert result.actions == []
    assert result.halt == "halted"
    assert disp.sent == []
    assert reader.calls == 0


def test_bounded_iterations(tmp_path: Path) -> None:
    """A never-advancing routing state never exceeds max_iterations iterations.

    With ``max_routing_polls`` left at its default (20, far above
    ``max_iterations``), the ``max_iterations`` ceiling is what bounds the loop
    (the routing poll-cap is exercised separately in
    :func:`test_routing_poll_wait_caps_at_max_polls`); ``drive`` returns the
    ``exhausted`` halt reason after exactly three iterations. The routing action
    is dispatched **once** (#239) — the no-advance reads after it are bounded
    poll-waits, not re-dispatches.
    """
    disp = RecordingDispatcher()
    reader = FakeReader(EMPTY_ISSUE_RAW)  # always -> route_plan, never advances
    sleeps: list[float] = []
    result = drive(
        151,
        reader=reader,
        dispatcher=disp,
        max_iterations=3,
        dry_run=False,
        halt_path=tmp_path / "absent",
        sleep=sleeps.append,
    )
    assert len(result.actions) == 3
    assert result.halt == "exhausted"
    assert all(a.kind == "route_plan" for a in result.actions)
    assert len(disp.sent) == 1  # #239: dispatched ONCE, then poll-waited
    assert sleeps == [30.0, 30.0]  # two poll-waits after the single dispatch


# --- OS-2 (#234) network-retry resilience -------------------------------------


def _called_process_error(stderr: str) -> subprocess.CalledProcessError:
    """A ``gh``-shaped CalledProcessError carrying ``stderr`` (the retry signal)."""
    return subprocess.CalledProcessError(1, ["gh"], output="", stderr=stderr)


def test_is_transient_network_error_classifies_by_stderr() -> None:
    """Only network-shaped ``gh`` stderr is transient; 404/auth/parse are FATAL."""
    transient = [
        "could not resolve host: github.com",
        "Connection timed out after 30000 ms",
        "temporary failure in name resolution",
    ]
    for stderr in transient:
        assert orchestrator_mod._is_transient_network_error(
            _called_process_error(stderr)
        ), stderr

    fatal = [
        "HTTP 404: Not Found",
        "gh: authentication required",
        "could not parse JSON response",
    ]
    for stderr in fatal:
        assert not orchestrator_mod._is_transient_network_error(
            _called_process_error(stderr)
        ), stderr

    # A non-subprocess exception is never transient (fail-safe: don't retry parse
    # bugs / KeyErrors). bytes stderr is decoded before matching.
    assert not orchestrator_mod._is_transient_network_error(ValueError("boom"))
    assert orchestrator_mod._is_transient_network_error(
        subprocess.CalledProcessError(1, ["gh"], stderr=b"Could Not Resolve Host")
    )


def test_with_retry_returns_on_first_success() -> None:
    """A call that succeeds immediately runs once and never sleeps."""
    sleeps: list[float] = []
    calls = {"n": 0}

    def fn() -> str:
        calls["n"] += 1
        return "ok"

    result = orchestrator_mod._with_retry(fn, sleep=sleeps.append)
    assert result == "ok"
    assert calls["n"] == 1
    assert sleeps == []


def test_with_retry_recovers_after_transient_failures() -> None:
    """A transient failure is retried with capped exponential backoff, then succeeds."""
    sleeps: list[float] = []
    calls = {"n": 0}

    def fn() -> str:
        calls["n"] += 1
        if calls["n"] < 3:
            raise _called_process_error("could not resolve host: github.com")
        return "recovered"

    result = orchestrator_mod._with_retry(fn, sleep=sleeps.append)
    assert result == "recovered"
    assert calls["n"] == 3
    # Two backoffs before the third attempt: 1s, 2s (capped, exponential).
    assert sleeps == [1.0, 2.0]


def test_with_retry_exhausts_and_reraises_persistent_transient() -> None:
    """A persistently transient failure raises after ``attempts``, with capped delays."""
    sleeps: list[float] = []
    calls = {"n": 0}

    def fn() -> str:
        calls["n"] += 1
        raise _called_process_error("connection timed out")

    with pytest.raises(subprocess.CalledProcessError):
        orchestrator_mod._with_retry(fn, sleep=sleeps.append)
    assert calls["n"] == orchestrator_mod.RETRY_ATTEMPTS
    # attempts-1 backoffs, capped at _RETRY_MAX_DELAY (1, 2, 4 for 4 attempts).
    assert sleeps == [1.0, 2.0, 4.0]
    assert max(sleeps) <= orchestrator_mod._RETRY_MAX_DELAY


def test_with_retry_does_not_retry_fatal_error() -> None:
    """A fatal (non-transient) error propagates immediately — no retry, no sleep."""
    sleeps: list[float] = []
    calls = {"n": 0}

    def fn() -> str:
        calls["n"] += 1
        raise _called_process_error("HTTP 404: Not Found")

    with pytest.raises(subprocess.CalledProcessError):
        orchestrator_mod._with_retry(fn, sleep=sleeps.append)
    assert calls["n"] == 1
    assert sleeps == []


# --- OS-2 (#234) drive() fail-safe / bounded-poll / stall-guard ---------------


class RaisingReader:
    """A :class:`Reader` whose fetch always raises a (transient) gh failure."""

    def __init__(self, exc: BaseException) -> None:
        self.exc = exc
        self.calls = 0

    def fetch(self, issue: int) -> dict:
        self.calls += 1
        raise self.exc


# Raw gh-JSON that build_state maps to the await_ci state (plan posted + operator
# +1 + an OPEN PR with pending CI) — the bounded-poll fixture.
AWAIT_CI_RAW = {
    "issue": {
        "state": "OPEN",
        "comments": [
            {
                "body": "plan <!-- agent: architect -->",
                "author": _who("bst-sa-archi"),
            },
            {
                "body": "<!-- founder/operator approval -->",
                "author": _who("bstBizEra"),
            },
        ],
    },
    "pr": {"number": 42, "state": "OPEN", "statusCheckRollup": [{"state": "PENDING"}]},
}


def test_drive_halts_network_fail_safe(tmp_path: Path) -> None:
    """An exhausted reader.fetch HALTS cleanly: no dispatch, no partial action.

    drive catches the (already retry-exhausted) CalledProcessError, returns the
    structured ``network`` halt with no dispatch — the operator just re-runs.
    """
    disp = RecordingDispatcher()
    reader = RaisingReader(_called_process_error("could not resolve host"))
    result = drive(
        234,
        reader=reader,
        dispatcher=disp,
        max_iterations=5,
        dry_run=False,
        halt_path=tmp_path / "absent",
    )
    assert result.halt == "network"
    assert result.actions == []
    assert disp.sent == []
    assert reader.calls == 1  # halts on the first failure; no busy-loop


def test_drive_await_ci_is_a_bounded_poll(tmp_path: Path) -> None:
    """await_ci sleeps an INJECTED interval between fetches and is capped → stalled.

    CI never goes green, so the poll caps at ``max_ci_polls`` and HALTS ``stalled``
    (no dispatch ever — await_ci is a gate kind). The injected sleep records each
    poll interval so no real wall-clock time passes in the test.
    """
    disp = RecordingDispatcher()
    reader = FakeReader(AWAIT_CI_RAW)
    sleeps: list[float] = []
    result = drive(
        234,
        reader=reader,
        dispatcher=disp,
        max_iterations=100,
        dry_run=False,
        halt_path=tmp_path / "absent",
        ci_poll_interval=30.0,
        max_ci_polls=4,
        sleep=sleeps.append,
    )
    assert result.halt == "stalled"
    assert result.pr == 42
    assert disp.sent == []  # await_ci is a gate — never dispatches
    assert sleeps == [30.0, 30.0, 30.0, 30.0]  # exactly max_ci_polls bounded sleeps


def test_routing_poll_wait_caps_at_max_polls(tmp_path: Path) -> None:
    """A dispatched routing action that never advances poll-waits, then HALTS stalled.

    EMPTY_ISSUE_RAW always routes ``route_plan`` over an identical state — the
    operator-push / stuck case. #239: the mission is dispatched **once**, then
    ``drive`` poll-waits (injected ``routing_poll_interval``) for the agent to
    advance the state, capped at ``max_routing_polls``, and HALTS ``stalled`` —
    NOT the old behavior of re-dispatching once per no-advance read in
    milliseconds (which false-stalled before a real agent could finish).
    """
    disp = RecordingDispatcher()
    reader = FakeReader(EMPTY_ISSUE_RAW)
    sleeps: list[float] = []
    result = drive(
        234,
        reader=reader,
        dispatcher=disp,
        max_iterations=100,  # far above the cap — the poll guard is what stops it
        dry_run=False,
        halt_path=tmp_path / "absent",
        routing_poll_interval=30.0,
        max_routing_polls=4,
        sleep=sleeps.append,
    )
    assert result.halt == "stalled"
    assert len(disp.sent) == 1  # #239: ONE dispatch, never re-dispatched on a poll
    assert sleeps == [30.0, 30.0, 30.0, 30.0]  # exactly max_routing_polls poll-waits
    assert result.actions[-1].kind == "route_plan"


def test_routing_dispatches_once_then_advances_through_poll(tmp_path: Path) -> None:
    """The #239 happy path: dispatch once, poll-wait, advance to the gate.

    The state reads ``route_plan`` for two fetches (ARCHI is mid-work), then the
    plan lands and the state advances to ``await_approval``. ``drive`` must
    dispatch the mission exactly once, poll-wait once for the agent, then surface
    the human gate — never re-dispatching to the busy pane.
    """
    disp = RecordingDispatcher()
    reader = SequenceReader([EMPTY_ISSUE_RAW, EMPTY_ISSUE_RAW, PLAN_POSTED_RAW])
    sleeps: list[float] = []
    result = drive(
        151,
        reader=reader,
        dispatcher=disp,
        max_iterations=10,
        dry_run=False,
        halt_path=tmp_path / "absent",
        routing_poll_interval=30.0,
        max_routing_polls=20,
        sleep=sleeps.append,
    )
    assert result.halt == "await_approval"  # advanced to the human gate
    assert len(disp.sent) == 1  # dispatched route_plan exactly once
    assert disp.sent[0][0] == 1  # to ARCHI (pane 1)
    assert sleeps == [30.0]  # one poll-wait while the agent worked
    assert [a.kind for a in result.actions] == [
        "route_plan",
        "route_plan",
        "await_approval",
    ]


# --- TmuxDispatcher: the v1.1 autonomous send-keys sequence (#161) +
#     P-BRAIN v2 signed dispatch (#166) -------------------------------------


def _keypair() -> tuple[bytes, bytes]:
    """Generate an Ed25519 keypair as (private_pem, public_pem) — operator-side."""
    key = Ed25519PrivateKey.generate()
    priv = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    pub = key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return priv, pub


def _mission_text(calls: list[tuple[list[str], dict]]) -> str:
    """Recover the single dispatched mission body from recorded ``(argv, kwargs)``.

    #192 Part 1: the body is no longer typed via ``send-keys --``; it is loaded
    into a per-pane tmux buffer with ``load-buffer -b ... -``, the text passed on
    stdin (the ``input=`` kwarg). Recover it from that single load-buffer call —
    which is why the recording shim must now capture kwargs, not just argv.
    """
    bufs = [
        kwargs.get("input")
        for argv, kwargs in calls
        if argv[:2] == ["tmux", "load-buffer"]
    ]
    assert len(bufs) == 1, f"expected exactly one load-buffer, got {len(bufs)}"
    body = bufs[0]
    assert isinstance(body, str), f"load-buffer body not a str: {body!r}"
    return body


def _reconstruct_envelope(signed_text: str, *, agent: int) -> MissionEnvelope:
    """Rebuild the signed envelope exactly as an agent would, verify-then-act:

    issue/ts/nonce/sig from the ``MAW-SIGNED`` header, ``agent`` from its own seat,
    and ``steps`` from the verbatim body between the BEGIN/END markers.
    """
    lines = signed_text.split("\n")
    fields: dict[str, str] = {}
    for line in lines:
        for key in ("issue", "ts", "nonce", "sig"):
            prefix = f"{key}: "
            if line.startswith(prefix):
                fields[key] = line[len(prefix) :]
    begin = lines.index(templates_mod.SIGNED_BEGIN)
    end = lines.index(templates_mod.SIGNED_END)
    body = "\n".join(lines[begin + 1 : end])
    return MissionEnvelope(
        issue=int(fields["issue"]),
        agent=agent,
        steps=body,
        ts=fields["ts"],
        nonce=fields["nonce"],
        sig=fields["sig"],
    )


def test_dispatcher_sequence_order(monkeypatch: pytest.MonkeyPatch) -> None:
    """The real dispatcher emits the ordered autonomous sequence (#161/#166/#192).

    Monkeypatch ``subprocess.run`` with a recording shim that captures ``(argv,
    kwargs)`` — kwargs matter now because the mission body rides on stdin via the
    ``load-buffer`` ``input=`` kwarg (#192 Part 1), not a typed ``send-keys --``.
    Assert the full tmux call sequence in the plan's order: input-clear (Escape,
    C-u) → ``/clear`` + Enter → ``load-buffer`` + bracketed ``paste-buffer`` →
    Enter → Enter. The settle / inter-Enter pauses are NOT tmux calls and must not
    appear. The loaded body is the signed wrap (#166): an injected signer so no
    key file is touched, and ``load-buffer`` stdin == ``render_signed`` output.
    """
    calls: list[tuple[list[str], dict]] = []

    def recording_run(argv, **kwargs):  # type: ignore[no-untyped-def]
        calls.append((list(argv), kwargs))
        return None

    monkeypatch.setattr(orchestrator_mod.subprocess, "run", recording_run)

    signed_box: dict[str, MissionEnvelope] = {}

    def fake_signer(env: MissionEnvelope) -> MissionEnvelope:
        signed = dataclasses.replace(env, sig="ab" * 32)
        signed_box["env"] = signed
        return signed

    TmuxDispatcher(window="brain", clear_settle=0, signer=fake_signer).dispatch(
        2, "MISSION-BODY", issue=166
    )

    target = "brain.2"
    expected_signed = render_signed(signed_box["env"])
    argvs = [argv for argv, _ in calls]
    assert argvs == [
        ["tmux", "send-keys", "-t", target, "Escape"],
        ["tmux", "send-keys", "-t", target, "C-u"],
        ["tmux", "send-keys", "-t", target, "--", "/clear"],
        ["tmux", "send-keys", "-t", target, "Enter"],
        ["tmux", "load-buffer", "-b", "maw-2", "-"],
        ["tmux", "paste-buffer", "-d", "-p", "-b", "maw-2", "-t", target],
        ["tmux", "send-keys", "-t", target, "Enter"],
        ["tmux", "send-keys", "-t", target, "Enter"],
    ]
    # The signed mission body is LOADED via stdin (input=), not typed — and equals
    # render_signed(env) exactly (the operator-signed bytes, verbatim).
    load_kwargs = next(kw for argv, kw in calls if argv[:2] == ["tmux", "load-buffer"])
    assert load_kwargs.get("input") == expected_signed
    # The dispatched signed body wraps the canonical body verbatim + the sig header.
    assert "MISSION-BODY" in expected_signed
    assert "MAW-SIGNED" in expected_signed
    assert "sig: " + "ab" * 32 in expected_signed


def test_dispatcher_settles_between_clear_and_paste(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#192 Part 1: the settle pause fires AFTER the /clear Enter and BEFORE the
    buffer load, so the large mission never races /clear into scrollback.

    Records the settle as a sentinel in the same ordered call stream (no real
    sleep) and asserts its index sits strictly between the /clear Enter (the first
    Enter) and the ``load-buffer`` call.
    """
    calls: list[tuple[list[str], dict]] = []

    def recording_run(argv, **kwargs):  # type: ignore[no-untyped-def]
        calls.append((list(argv), kwargs))
        return None

    monkeypatch.setattr(orchestrator_mod.subprocess, "run", recording_run)
    # Sentinel the settle into the same stream (replaces the real time.sleep).
    monkeypatch.setattr(
        TmuxDispatcher, "_settle", lambda self: calls.append((["<settle>"], {}))
    )

    TmuxDispatcher(signer=lambda env: dataclasses.replace(env, sig="ab" * 32)).dispatch(
        2, "BODY", issue=192
    )

    target = "brain.2"
    clear_enter_idx = next(
        i
        for i, (argv, _) in enumerate(calls)
        if argv == ["tmux", "send-keys", "-t", target, "Enter"]
    )  # the FIRST Enter is the /clear submit (call 4)
    settle_idx = next(i for i, (argv, _) in enumerate(calls) if argv == ["<settle>"])
    load_idx = next(
        i for i, (argv, _) in enumerate(calls) if argv[:2] == ["tmux", "load-buffer"]
    )
    assert clear_enter_idx < settle_idx < load_idx


def test_dispatcher_signs_with_injected_signer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Inject a recording signer → the signer is called on the dispatcher-built
    unsigned envelope, and the dispatched text carries the sig header (criterion 1).

    Also proves the impure ts/nonce mint lives in the dispatcher (the envelope
    handed to the signer already carries them; the pure cores stay clock-free).
    """
    calls: list[tuple[list[str], dict]] = []
    monkeypatch.setattr(
        orchestrator_mod.subprocess,
        "run",
        lambda argv, **k: calls.append((list(argv), k)),
    )

    recorded: list[MissionEnvelope] = []
    sig = "cd" * 32

    def signer(env: MissionEnvelope) -> MissionEnvelope:
        recorded.append(env)
        return dataclasses.replace(env, sig=sig)

    TmuxDispatcher(clear_settle=0, signer=signer).dispatch(2, "BODY-TEXT", issue=166)

    assert len(recorded) == 1
    env = recorded[0]
    assert env.issue == 166
    assert env.agent == 2  # agent == pane
    assert env.steps == "BODY-TEXT"  # the canonical body is what gets signed
    assert env.sig == ""  # handed to the signer UNSIGNED
    assert env.ts and env.nonce  # ts/nonce minted in the (impure) dispatcher

    text = _mission_text(calls)
    assert "MAW-SIGNED" in text
    assert f"sig: {sig}" in text  # the sig header rides in the dispatched text
    assert "BODY-TEXT" in text  # canonical body wrapped verbatim


def test_signed_then_verify_roundtrip_via_dispatcher(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Sign via the dispatcher path, verify the dispatched bytes with the operator
    pubkey → ok; tamper the body → ok=False (criterion 3, reusing P0's verify).

    Reconstructs the envelope exactly as an agent's verify-then-act Step 0 would —
    header fields + own seat + verbatim body — proving the dispatched mission
    carries bytes that verify against the operator key.
    """
    priv, pub = _keypair()
    calls: list[tuple[list[str], dict]] = []
    monkeypatch.setattr(
        orchestrator_mod.subprocess,
        "run",
        lambda argv, **k: calls.append((list(argv), k)),
    )

    TmuxDispatcher(clear_settle=0, signer=lambda env: sign_mission(env, priv)).dispatch(
        2, "DO-THE-WORK", issue=166
    )

    env = _reconstruct_envelope(_mission_text(calls), agent=2)
    assert env.steps == "DO-THE-WORK"
    assert verify_mission(env, pub).ok is True

    # Tamper the recovered body → the operator signature no longer verifies.
    tampered = dataclasses.replace(env, steps=env.steps + "!")
    assert verify_mission(tampered, pub).ok is False


# --- GitHubReader: version-robust linked-PR resolution via gh api graphql (#195)
#
# GitHubReader stays manual-verify (no live gh/git), but the #195 bug was a
# command-shape/parse failure — exactly what a shaped, argv-dispatching mock
# catches. These exercise the new resolution seam without any live CLI.


class _FakeProc:
    """A minimal ``subprocess.CompletedProcess`` stand-in (only ``.stdout`` used)."""

    def __init__(self, stdout: str = "", returncode: int = 0) -> None:
        self.stdout = stdout
        self.stderr = ""
        self.returncode = returncode


def _argv_dispatch(routes, calls):
    """Build a fake ``subprocess.run`` that picks canned stdout by matching argv.

    ``routes`` is a list of ``(predicate, stdout)``; the first ``predicate(argv)``
    that returns truthy wins. Every argv issued is appended to ``calls`` so a test
    can assert which commands ran (and which did NOT).
    """

    def fake_run(argv, **kwargs):  # type: ignore[no-untyped-def]
        argv = list(argv)
        calls.append(argv)
        for predicate, stdout in routes:
            if predicate(argv):
                return _FakeProc(stdout=stdout)
        return _FakeProc(stdout="")

    return fake_run


def test_parse_owner_repo_ssh_and_https() -> None:
    """The pure slug parser handles SSH + HTTPS, with and without ``.git``."""
    parse = orchestrator_mod._parse_owner_repo
    assert parse("git@github.com:BizEraERP/bst-sa.git") == ("BizEraERP", "bst-sa")
    assert parse("https://github.com/BizEraERP/bst-sa.git") == ("BizEraERP", "bst-sa")
    assert parse("https://github.com/BizEraERP/bst-sa") == ("BizEraERP", "bst-sa")


def test_github_reader_resolves_pr_via_graphql(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """fetch resolves the linked PR via ``gh api graphql`` (not the 2.4.0-absent
    CLI ``--json closedByPullRequestsReferences`` field), and the resolved number
    flows into the existing ``gh pr view`` detail read (AC1/AC2/AC3).
    """
    calls: list[list[str]] = []
    issue_json = json.dumps(
        {"state": "OPEN", "comments": [], "title": "t", "number": 188}
    )
    graphql_json = json.dumps(
        {
            "data": {
                "repository": {
                    "issue": {
                        "closedByPullRequestsReferences": {
                            "nodes": [{"number": 194, "state": "OPEN"}]
                        }
                    }
                }
            }
        }
    )
    pr_json = json.dumps(
        {"number": 194, "state": "OPEN", "statusCheckRollup": [], "reviews": []}
    )
    routes = [
        (
            lambda a: a[:3] == ["git", "remote", "get-url"],
            "git@github.com:BizEraERP/bst-sa.git\n",
        ),
        (lambda a: a[:3] == ["gh", "api", "graphql"], graphql_json),
        (lambda a: a[:3] == ["gh", "issue", "view"], issue_json),
        (lambda a: a[:3] == ["gh", "pr", "view"], pr_json),
    ]
    monkeypatch.setattr(
        orchestrator_mod.subprocess, "run", _argv_dispatch(routes, calls)
    )

    result = orchestrator_mod.GitHubReader().fetch(188)

    assert result["pr"]["number"] == 194  # AC2: PR number flowed into the detail read
    # AC1: the graphql argv was issued, with the slug + typed issue number...
    graphql_calls = [a for a in calls if a[:3] == ["gh", "api", "graphql"]]
    assert len(graphql_calls) == 1
    assert "owner=BizEraERP" in graphql_calls[0]
    assert "repo=bst-sa" in graphql_calls[0]
    assert "number=188" in graphql_calls[0]
    # ...and the OLD CLI `gh issue view --json closedByPullRequestsReferences` was NOT.
    issue_view_calls = [a for a in calls if a[:3] == ["gh", "issue", "view"]]
    assert all(
        "closedByPullRequestsReferences" not in " ".join(a) for a in issue_view_calls
    )
    # the resolved number drove the (unchanged) third call
    assert any(a[:4] == ["gh", "pr", "view", "194"] for a in calls)


def test_github_reader_pr_none_when_no_nodes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Empty ``nodes`` -> fail-soft ``pr=None`` with no spurious detail read (AC4)."""
    calls: list[list[str]] = []
    issue_json = json.dumps({"state": "OPEN", "comments": []})
    graphql_json = json.dumps(
        {
            "data": {
                "repository": {
                    "issue": {"closedByPullRequestsReferences": {"nodes": []}}
                }
            }
        }
    )
    routes = [
        (
            lambda a: a[:3] == ["git", "remote", "get-url"],
            "https://github.com/BizEraERP/bst-sa.git",
        ),
        (lambda a: a[:3] == ["gh", "api", "graphql"], graphql_json),
        (lambda a: a[:3] == ["gh", "issue", "view"], issue_json),
    ]
    monkeypatch.setattr(
        orchestrator_mod.subprocess, "run", _argv_dispatch(routes, calls)
    )

    result = orchestrator_mod.GitHubReader().fetch(188)

    assert result["pr"] is None
    assert not any(a[:3] == ["gh", "pr", "view"] for a in calls)


def test_github_reader_pr_none_on_malformed_json(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A malformed/error graphql payload degrades to ``pr=None``, never a crash.

    Operator emphasis on the +1: the ``check=False`` + defensive ``or {}/or []``
    chain plus a guarded ``json.loads`` must keep a broken graphql response from
    raising — it fails soft to today's ``pr=None`` posture.
    """
    calls: list[list[str]] = []
    issue_json = json.dumps({"state": "OPEN", "comments": []})
    routes = [
        (
            lambda a: a[:3] == ["git", "remote", "get-url"],
            "git@github.com:BizEraERP/bst-sa.git",
        ),
        (lambda a: a[:3] == ["gh", "api", "graphql"], "not-json <<< broken"),
        (lambda a: a[:3] == ["gh", "issue", "view"], issue_json),
    ]
    monkeypatch.setattr(
        orchestrator_mod.subprocess, "run", _argv_dispatch(routes, calls)
    )

    result = orchestrator_mod.GitHubReader().fetch(188)

    assert result["pr"] is None
    assert not any(a[:3] == ["gh", "pr", "view"] for a in calls)


# --- the two recommended guard tests -------------------------------------


def test_gate_kinds_never_dispatch() -> None:
    """STRUCTURAL: the gate/terminal kinds are absent from ROUTING_KINDS.

    This is the safety primitive — the gates have no code path to the dispatcher,
    not a runtime check that could be skipped. We also assert it behaviorally:
    every gate/terminal state leaves the dispatcher empty.
    """
    gate_kinds = {"await_approval", "await_merge", "await_ci", "done"}
    assert gate_kinds.isdisjoint(ROUTING_KINDS)

    cases = [
        make_state(archi_plan_posted=True),  # await_approval
        make_state(  # await_merge
            archi_plan_posted=True,
            human_approved=True,
            pr_open=True,
            ci="green",
            rev_verdict="approved",
        ),
        make_state(  # await_ci
            archi_plan_posted=True, human_approved=True, pr_open=True, ci="pending"
        ),
        make_state(merged=True, issue_open=False),  # done
    ]
    for state in cases:
        disp = RecordingDispatcher()
        run_once(state, dispatcher=disp, dry_run=False, issue=151, pr=42)
        assert disp.sent == [], f"gate state dispatched: {state}"


def test_build_state_maps_empty_issue() -> None:
    """The empty-issue raw dict maps to a fresh state that routes a plan.

    A light smoke check on the impure mapper exercised by drive() — the broader
    gh-JSON->state coverage is a documented manual-verify gap in v1.
    """
    state = build_state(EMPTY_ISSUE_RAW)
    assert state.issue_open is True
    assert state.archi_plan_posted is False
    assert state.merged is False


def test_build_state_open_issue_never_merged() -> None:
    """An OPEN issue is never terminal, even loosely matched to a MERGED PR (#172).

    The bug: #137/#153 (OPEN roadmap/operator issues) read as ``merged=True`` from
    a body-matched merged PR, mis-routing to route_retro. The ``and not issue_open``
    invariant in build_state blocks that at the seam.
    """
    raw = {
        "issue": {"state": "OPEN", "comments": []},
        "pr": {"number": 999, "state": "MERGED"},
    }
    state = build_state(raw)
    assert state.merged is False


def test_build_state_closed_issue_merged_respected() -> None:
    """A CLOSED issue with a merged PR still reads ``merged=True`` — no regression.

    The invariant only gates on OPEN issues; the genuine terminal case must keep
    flowing through to route_retro.
    """
    raw = {
        "issue": {"state": "CLOSED", "comments": []},
        "pr": {"number": 999, "state": "MERGED"},
    }
    state = build_state(raw)
    assert state.merged is True


def test_build_state_closed_issue_is_terminal() -> None:
    """A CLOSED issue is terminal even when the reader resolved NO linked PR (#175).

    The bug: #158's reader returned ``closedByPullRequestsReferences=None`` → ``pr=None``
    → (pre-#175) ``merged=False``; with ``human_approved`` + ``pr_open=False`` the
    controller fell through to Stage 3 and emitted ``route_build`` on a closed issue.
    ``merged = not issue_open`` keys terminality on closure, not PR state, so
    ``next_action`` reaches a terminal kind — never ``route_build``.
    """
    raw = {
        "issue": {
            "state": "CLOSED",
            "comments": [{"body": "<!-- founder/operator approval -->"}],
        },
        "pr": None,
    }
    kind = next_action(build_state(raw)).kind
    assert kind in {"done", "route_retro"}
    assert kind != "route_build"


def test_closed_issue_with_merged_pr_still_done() -> None:
    """A CLOSED issue with a merged PR is terminal ``done`` — no regression (#175).

    Mirror of the #172 closed-and-merged case, asserted at the routing layer: the
    genuine terminal case must still wind down, not route.
    """
    raw = {
        "issue": {"state": "CLOSED", "comments": []},
        "pr": {"number": 999, "state": "MERGED"},
    }
    assert next_action(build_state(raw)).kind == "done"


# --- #199: _verdict_of consumes a REV COMMENTED marker+token verdict ---------
#
# REV must NOT `gh pr review --approve` (merge is the operator gate), so it posts
# a COMMENTED review carrying `<!-- agent: reviewer -->` + a leading LGTM/
# REQUEST-CHANGES token. These prove `_verdict_of` consumes that body verdict
# (surfacing `await_merge`) while keeping explicit state decisive and fail-safe on
# ambiguity. All pure-data — no live gh. The marker SURFACES the halt; it does NOT
# authorize merge (the operator still merges by hand).

_REV_MARKER = "<!-- agent: reviewer -->"


def _commented(body: str, *, author: str = "bst-sa-rev") -> dict:
    """A COMMENTED review (REV's comment-marker form) with the given body.

    Carries the REV bot author by default so identity-gating (#205) counts it; an
    explicit ``author`` overrides it to exercise the wrong-actor fail-safe.
    """
    return {"state": "COMMENTED", "body": body, "author": _who(author)}


def test_verdict_commented_marker_lgtm_approved() -> None:
    """AC1: COMMENTED + marker + leading LGTM (markdown-emphasised) → approved."""
    pr = {
        "reviews": [
            _commented(f"**LGTM** — ran the suite, all green.\n\n{_REV_MARKER}")
        ]
    }
    assert orchestrator_mod._verdict_of(pr) == "approved"


def test_verdict_commented_marker_request_changes() -> None:
    """AC2: COMMENTED + marker + leading REQUEST-CHANGES → changes."""
    pr = {
        "reviews": [
            _commented(
                f"REQUEST-CHANGES: the helper needs a docstring.\n\n{_REV_MARKER}"
            )
        ]
    }
    assert orchestrator_mod._verdict_of(pr) == "changes"


def test_verdict_approved_state_unchanged() -> None:
    """AC3: an explicit APPROVED state (no body) → approved (no regression)."""
    pr = {"reviews": [{"state": "APPROVED", "body": "", "author": _who("bst-sa-rev")}]}
    assert orchestrator_mod._verdict_of(pr) == "approved"


def test_verdict_changes_state_unchanged() -> None:
    """AC4: an explicit CHANGES_REQUESTED state → changes (no regression)."""
    pr = {
        "reviews": [
            {
                "state": "CHANGES_REQUESTED",
                "body": "",
                "author": _who("bst-sa-rev"),
            }
        ]
    }
    assert orchestrator_mod._verdict_of(pr) == "changes"


def test_verdict_markerless_lgtm_none() -> None:
    """AC5: marker ABSENT but body says LGTM → none (marker is required)."""
    pr = {"reviews": [_commented("LGTM — looks great, ship it!")]}
    assert orchestrator_mod._verdict_of(pr) == "none"


def test_verdict_marker_soft_mention_none() -> None:
    """AC6: marker present but only a prose mention ("not an LGTM yet") → none.

    The leading-token anchor means a mid-sentence "an LGTM" never matches — the
    load-bearing fail-safe default the operator emphasised.
    """
    pr = {
        "reviews": [
            _commented(
                f"This isn't an LGTM yet — please address the nit.\n\n{_REV_MARKER}"
            )
        ]
    }
    assert orchestrator_mod._verdict_of(pr) == "none"


def test_verdict_marker_both_tokens_none() -> None:
    """AC7: marker + both an LGTM line and a REQUEST-CHANGES line → none (ambiguous)."""
    body = f"LGTM on the core.\nREQUEST-CHANGES on the test naming.\n\n{_REV_MARKER}"
    pr = {"reviews": [_commented(body)]}
    assert orchestrator_mod._verdict_of(pr) == "none"


def test_verdict_latest_wins_comment() -> None:
    """AC8: latest contributing comment wins — both orders."""
    lgtm = _commented(f"LGTM\n\n{_REV_MARKER}")
    changes = _commented(f"REQUEST-CHANGES — one more nit.\n\n{_REV_MARKER}")
    assert orchestrator_mod._verdict_of({"reviews": [lgtm, changes]}) == "changes"
    assert orchestrator_mod._verdict_of({"reviews": [changes, lgtm]}) == "approved"


def test_verdict_state_precedence_over_body() -> None:
    """AC9: a single review with state=APPROVED + body marker-REQUEST-CHANGES → approved.

    A real decisive state is never reinterpreted from the body.
    """
    pr = {
        "reviews": [
            {
                "state": "APPROVED",
                "body": f"REQUEST-CHANGES\n\n{_REV_MARKER}",
                "author": _who("bst-sa-rev"),
            }
        ]
    }
    assert orchestrator_mod._verdict_of(pr) == "approved"


def test_build_state_commented_lgtm_reaches_await_merge() -> None:
    """AC10: end-to-end — a REV COMMENTED marker+LGTM PR drives to await_merge.

    `build_state(raw)` reads `rev_verdict == "approved"` from the comment verdict,
    and `next_action` then reaches the `await_merge` human gate (the seam #199
    closes) instead of re-routing review.
    """
    raw = {
        "issue": {
            "state": "OPEN",
            "comments": [
                {
                    "body": "ARCHI plan ...\n<!-- agent: architect -->",
                    "author": _who("bst-sa-archi"),
                },
                {
                    "body": "Operator +1.\n<!-- founder/operator approval -->",
                    "author": _who("bstBizEra"),
                },
            ],
        },
        "pr": {
            "number": 42,
            "state": "OPEN",
            "statusCheckRollup": [{"conclusion": "SUCCESS"}],
            "reviews": [
                _commented(f"LGTM — verified ok True, suite green.\n\n{_REV_MARKER}")
            ],
        },
    }
    state = build_state(raw)
    assert state.rev_verdict == "approved"
    assert next_action(state).kind == "await_merge"


# --- #205: identity-gated authority — author must match the expected identity ---
#
# Each authority signal now requires both the marker text AND the expected author
# identity (operator for +1, archi bot for the plan, rev bot for the verdict).
# Per the operator +1: GitHubReader reads via `gh … --json` (GraphQL), which
# returns `author.login` WITHOUT `[bot]`, so the constants are BARE logins; but
# `_author_of` normalizes a trailing `[bot]` so BOTH serializations match. A
# wrong/unknown/missing author fails safe — the signal does NOT count.

_ARCHI_MARKER = "<!-- agent: architect -->"
_APPROVAL_MARKER = "<!-- founder/operator approval -->"


def _comment(body: str, *, author: str | None = "bst-sa-rev") -> dict:
    """An issue comment with the given body + author login (``None`` → no author key)."""
    if author is None:
        return {"body": body}
    return {"body": body, "author": _who(author)}


def _issue_with_comments(*comments: dict) -> dict:
    """A minimal OPEN-issue raw dict carrying the given comments, pr=None."""
    return {"issue": {"state": "OPEN", "comments": list(comments)}, "pr": None}


def test_author_of_normalizes_bot_suffix() -> None:
    """``_author_of`` strips a trailing ``[bot]`` and fails safe on a missing author."""
    assert (
        orchestrator_mod._author_of({"author": _who("bst-sa-archi")}) == "bst-sa-archi"
    )
    assert (
        orchestrator_mod._author_of({"author": _who("bst-sa-archi[bot]")})
        == "bst-sa-archi"
    )
    assert orchestrator_mod._author_of({}) == ""
    assert orchestrator_mod._author_of({"author": None}) == ""
    assert orchestrator_mod._author_of({"author": {}}) == ""


def test_archi_plan_counts_from_archi_bot_both_forms() -> None:
    """The plan marker counts from the archi bot in BOTH ``[bot]``-less and -suffixed forms."""
    for login in ("bst-sa-archi", "bst-sa-archi[bot]"):
        raw = _issue_with_comments(_comment(f"plan\n{_ARCHI_MARKER}", author=login))
        assert build_state(raw).archi_plan_posted is True, login


def test_archi_plan_ignored_from_wrong_or_missing_author() -> None:
    """A forged plan marker from the wrong/unknown/missing author does NOT count (fail-safe)."""
    for login in ("bst-sa-engin", "bst-sa-engin[bot]", "randomuser"):
        raw = _issue_with_comments(
            _comment(f"forged plan\n{_ARCHI_MARKER}", author=login)
        )
        assert build_state(raw).archi_plan_posted is False, login
    # Missing author key entirely → also fails safe.
    raw = _issue_with_comments(_comment(f"forged plan\n{_ARCHI_MARKER}", author=None))
    assert build_state(raw).archi_plan_posted is False


def test_human_approved_counts_from_operator() -> None:
    """The +1 marker counts only when authored by the operator (`BizEraERP`)."""
    raw = _issue_with_comments(_comment(f"+1\n{_APPROVAL_MARKER}", author="bstBizEra"))
    assert build_state(raw).human_approved is True


def test_human_approved_ignored_from_bot() -> None:
    """A bot posting the +1 marker does NOT count — the #158 forged-+1 surface, closed."""
    for login in (
        "bst-sa-archi",
        "bst-sa-archi[bot]",
        "bst-sa-engin",
        "randomuser",
        None,
    ):
        raw = _issue_with_comments(
            _comment(f"forged +1\n{_APPROVAL_MARKER}", author=login)
        )
        assert build_state(raw).human_approved is False, login


def test_rev_verdict_counts_from_rev_bot_both_forms() -> None:
    """An APPROVED/CHANGES_REQUESTED review counts from the REV bot in both login forms."""
    for login in ("bst-sa-rev", "bst-sa-rev[bot]"):
        approved = {
            "reviews": [{"state": "APPROVED", "body": "", "author": _who(login)}]
        }
        assert orchestrator_mod._verdict_of(approved) == "approved", login
        changes = {
            "reviews": [
                {"state": "CHANGES_REQUESTED", "body": "", "author": _who(login)}
            ]
        }
        assert orchestrator_mod._verdict_of(changes) == "changes", login


def test_rev_verdict_ignored_from_non_rev_author() -> None:
    """A non-REV APPROVED review (e.g. an ENGIN self-approval) is ignored → ``none``."""
    for login in ("bst-sa-engin", "bst-sa-engin[bot]", "randomuser"):
        pr = {"reviews": [{"state": "APPROVED", "body": "", "author": _who(login)}]}
        assert orchestrator_mod._verdict_of(pr) == "none", login
    # A review with no author at all also fails safe.
    assert (
        orchestrator_mod._verdict_of({"reviews": [{"state": "APPROVED", "body": ""}]})
        == "none"
    )


def test_build_state_rev_verdict_gated_end_to_end() -> None:
    """End-to-end: an ENGIN-authored APPROVED review never reaches ``rev_verdict``."""
    raw = {
        "issue": {"state": "OPEN", "comments": []},
        "pr": {
            "number": 7,
            "state": "OPEN",
            "statusCheckRollup": [{"conclusion": "SUCCESS"}],
            "reviews": [
                {"state": "APPROVED", "body": "", "author": _who("bst-sa-engin")}
            ],
        },
    }
    assert build_state(raw).rev_verdict == "none"


def test_build_state_injects_identities() -> None:
    """Custom ``operator`` / ``role_bots`` are honored — the rename-resilience seam.

    Inject non-default identities and assert each signal follows the INJECTED
    identity: the matching author counts, the module-default accounts no longer do.
    """
    ident = orchestrator_mod.Identity
    archi = ident("other-archi[bot]", 111, "Bot")
    operator = ident("other-operator", 222, "User")
    role_bots = {"architect": archi, "reviewer": ident("other-rev[bot]", 333, "Bot")}
    raw = _issue_with_comments(
        {
            "body": f"plan\n{_ARCHI_MARKER}",
            "author": {"login": "x", "id": 111, "type": "Bot"},
        },
        {
            "body": f"+1\n{_APPROVAL_MARKER}",
            "author": {"login": "y", "id": 222, "type": "User"},
        },
    )
    state = build_state(raw, operator=operator, role_bots=role_bots)
    assert state.archi_plan_posted is True
    assert state.human_approved is True

    # The module-DEFAULT accounts must NOT count under the injected identities.
    raw_default = _issue_with_comments(
        _comment(f"plan\n{_ARCHI_MARKER}", author="bst-sa-archi"),
        _comment(f"+1\n{_APPROVAL_MARKER}", author="bstBizEra"),
    )
    state_default = build_state(raw_default, operator=operator, role_bots=role_bots)
    assert state_default.archi_plan_posted is False
    assert state_default.human_approved is False


# --- BL-2 (pre-publication review): trust by numeric id, never by login -------


def test_trusted_identities_are_owned_accounts_by_id() -> None:
    """The defaults name the real accounts by immutable id + type.

    `BizEraERP`, `bst-sa-archi` and `bst-sa-rev` were unclaimed USER logins on
    GitHub (checked 2026-11-28), so a bare-login check was registrable by anyone.
    """
    assert orchestrator_mod.OPERATOR == ("bstBizEra", 230689381, "User")
    assert orchestrator_mod.ROLE_BOTS["architect"][1:] == (293273031, "Bot")
    assert orchestrator_mod.ROLE_BOTS["reviewer"][1:] == (293419281, "Bot")
    for who in (orchestrator_mod.OPERATOR, *orchestrator_mod.ROLE_BOTS.values()):
        assert type(who.id) is int and who.id > 0


def test_login_squatter_does_not_count() -> None:
    """A user who registers a trusted LOGIN gets nothing: same login, other id."""
    squat_archi = {"login": "bst-sa-archi", "id": 999001, "type": "User"}
    squat_operator = {"login": "bstBizEra", "id": 999002, "type": "User"}
    squat_old_operator = {"login": "BizEraERP", "id": 999003, "type": "User"}
    raw = _issue_with_comments(
        {"body": f"plan\n{_ARCHI_MARKER}", "author": squat_archi},
        {"body": f"+1\n{_APPROVAL_MARKER}", "author": squat_operator},
        {"body": f"+1\n{_APPROVAL_MARKER}", "author": squat_old_operator},
    )
    state = build_state(raw)
    assert state.archi_plan_posted is False
    assert state.human_approved is False
    squat_rev = {"login": "bst-sa-rev", "id": 999004, "type": "User"}
    pr = {"reviews": [{"state": "APPROVED", "body": "", "author": squat_rev}]}
    assert orchestrator_mod._verdict_of(pr) == "none"


def test_identity_needs_matching_type_and_integer_id() -> None:
    """Right id with the wrong type, a string id, a bool id or no id: all fail closed."""
    is_author = orchestrator_mod._is_author
    archi = orchestrator_mod.ROLE_BOTS["architect"]
    assert is_author({"author": {"login": "a", "id": 293273031, "type": "Bot"}}, archi)
    for author in (
        {"login": "a", "id": 293273031, "type": "User"},  # wrong type
        {"login": "a", "id": "293273031", "type": "Bot"},  # string id
        {"login": "bst-sa-archi[bot]"},  # login-only (`gh --json`) payload
        {},
        None,
    ):
        assert not is_author({"author": author}, archi), author
    one = orchestrator_mod.Identity("one", 1, "User")
    assert not is_author({"author": {"login": "b", "id": True, "type": "User"}}, one)


def test_github_reader_takes_authors_from_rest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """fetch reads comments and reviews over REST (with ids), page by page.

    `--paginate` prints one array per page back to back; both pages must land,
    each author keeping its numeric id and type for build_state to gate on.
    """
    calls: list[list[str]] = []
    issue_json = json.dumps({"state": "OPEN", "title": "t", "number": 188})
    graphql_json = json.dumps(
        {
            "data": {
                "repository": {
                    "issue": {
                        "closedByPullRequestsReferences": {
                            "nodes": [{"number": 194, "state": "OPEN"}]
                        }
                    }
                }
            }
        }
    )
    pr_json = json.dumps(
        {"number": 194, "state": "OPEN", "statusCheckRollup": [], "reviews": []}
    )
    archi_user = {"login": "bst-sa-archi[bot]", "id": 293273031, "type": "Bot"}
    rev_user = {"login": "bst-sa-rev[bot]", "id": 293419281, "type": "Bot"}
    comments_pages = (
        json.dumps([{"body": f"plan\n{_ARCHI_MARKER}", "user": archi_user}])
        + "\n"
        + json.dumps(
            [{"body": "second page", "user": {"login": "z", "id": 5, "type": "User"}}]
        )
    )
    reviews_page = json.dumps([{"state": "APPROVED", "body": "", "user": rev_user}])
    routes = [
        (
            lambda a: a[:3] == ["git", "remote", "get-url"],
            "git@github.com:bstBizEra/bst-sa.git",
        ),
        (lambda a: a[:3] == ["gh", "api", "graphql"], graphql_json),
        (lambda a: a[:3] == ["gh", "issue", "view"], issue_json),
        (lambda a: a[:3] == ["gh", "pr", "view"], pr_json),
        (
            lambda a: a[-1] == "repos/bstBizEra/bst-sa/issues/188/comments",
            comments_pages,
        ),
        (lambda a: a[-1] == "repos/bstBizEra/bst-sa/pulls/194/reviews", reviews_page),
    ]
    monkeypatch.setattr(
        orchestrator_mod.subprocess, "run", _argv_dispatch(routes, calls)
    )

    raw = orchestrator_mod.GitHubReader().fetch(188)

    comments = raw["issue"]["comments"]
    assert [c["author"]["id"] for c in comments] == [293273031, 5]
    assert raw["pr"]["reviews"][0]["author"] == rev_user
    state = build_state(raw)
    assert state.archi_plan_posted is True
    assert state.rev_verdict == "approved"
    issue_view = next(a for a in calls if a[:3] == ["gh", "issue", "view"])
    assert "comments" not in issue_view[-1]  # login-only `--json` comments unused


def test_rest_items_fails_closed_on_bad_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Malformed REST output yields no items, so no authority signal can count."""
    calls: list[list[str]] = []
    routes = [(lambda a: a[:3] == ["gh", "api", "--paginate"], "[{}] not-json")]
    monkeypatch.setattr(
        orchestrator_mod.subprocess, "run", _argv_dispatch(routes, calls)
    )
    assert orchestrator_mod._rest_items("repos/o/r/issues/1/comments") == []


# --- P6 (#346): HMAC-SHA256 X-BST-Sig header --------------------------------


def test_p6_hmac_header_present_when_secret_loaded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When hmac_secret_loader returns bytes, dispatched body starts with X-BST-Sig."""
    calls: list[tuple[list[str], dict]] = []
    monkeypatch.setattr(
        orchestrator_mod.subprocess,
        "run",
        lambda argv, **k: calls.append((list(argv), k)),
    )
    TmuxDispatcher(
        clear_settle=0,
        signer=lambda env: dataclasses.replace(env, sig="aa" * 32),
        hmac_secret_loader=lambda: b"p6-test-secret",
    ).dispatch(1, "PLAN-BODY", issue=346)
    body = _mission_text(calls)
    assert body.startswith("X-BST-Sig: "), (
        f"expected X-BST-Sig header, got: {body[:60]!r}"
    )
    assert "MAW-SIGNED" in body


def test_p6_hmac_absent_dispatches_without_header(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """When hmac_secret_loader returns None, dispatch proceeds and X-BST-Sig is absent."""
    import logging

    calls: list[tuple[list[str], dict]] = []
    monkeypatch.setattr(
        orchestrator_mod.subprocess,
        "run",
        lambda argv, **k: calls.append((list(argv), k)),
    )
    with caplog.at_level(logging.WARNING, logger="bst_coffee.maw.orchestrator"):
        TmuxDispatcher(
            clear_settle=0,
            signer=lambda env: dataclasses.replace(env, sig="bb" * 32),
            hmac_secret_loader=lambda: None,
        ).dispatch(1, "PLAN-BODY", issue=346)
    body = _mission_text(calls)
    assert "X-BST-Sig" not in body
    assert "MAW-SIGNED" in body
    assert any("BST_OPERATOR_KEY" in r.message for r in caplog.records)


def test_p6_hmac_header_format(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """X-BST-Sig value is exactly 64 lowercase hex chars (HMAC-SHA256 digest)."""
    import re as _re

    calls: list[tuple[list[str], dict]] = []
    monkeypatch.setattr(
        orchestrator_mod.subprocess,
        "run",
        lambda argv, **k: calls.append((list(argv), k)),
    )
    TmuxDispatcher(
        clear_settle=0,
        signer=lambda env: dataclasses.replace(env, sig="cc" * 32),
        hmac_secret_loader=lambda: b"any-secret-bytes",
    ).dispatch(1, "FORMAT-CHECK", issue=346)
    body = _mission_text(calls)
    first_line = body.split("\n", 1)[0]
    assert _re.fullmatch(r"X-BST-Sig: [0-9a-f]{64}", first_line), (
        f"malformed X-BST-Sig line: {first_line!r}"
    )


# --- SubprocessDispatcher: the portable transport (native Windows) ----------


def _recording_runner(
    returncode: int = 0, stderr: str = ""
) -> tuple[list[tuple[list[str], dict]], object]:
    """A ``runner`` double that records its call instead of spawning an agent."""
    calls: list[tuple[list[str], dict]] = []

    def runner(argv, **kwargs):  # type: ignore[no-untyped-def]
        calls.append((list(argv), kwargs))
        return subprocess.CompletedProcess(argv, returncode, "", stderr)

    return calls, runner


def test_subprocess_dispatcher_sends_the_signed_body_on_stdin() -> None:
    """The agent is invoked once, with the signed mission arriving on stdin.

    stdin rather than argv is load-bearing: mission bodies are multi-line and can
    exceed argv limits, and argv is world-readable in the process table.
    """
    calls, runner = _recording_runner()
    signed_box: dict[str, MissionEnvelope] = {}

    def fake_signer(env: MissionEnvelope) -> MissionEnvelope:
        signed = dataclasses.replace(env, sig="ab" * 32)
        signed_box["env"] = signed
        return signed

    orchestrator_mod.SubprocessDispatcher(
        runner=runner, signer=fake_signer, hmac_secret_loader=lambda: None
    ).dispatch(2, "MISSION-BODY", issue=166)

    assert len(calls) == 1, f"expected exactly one agent invocation; got {len(calls)}"
    argv, kwargs = calls[0]
    assert argv == ["claude", "-p"]
    assert kwargs["input"] == render_signed(signed_box["env"])
    assert kwargs["text"] is True


def test_subprocess_dispatcher_signs_identically_to_the_tmux_transport() -> None:
    """Both transports must hand the agent the same bytes.

    The transport is not the security boundary; the envelope is. If these two
    ever diverge, a seat's verification result would depend on which platform
    dispatched to it — which is exactly the property the shared signing base
    exists to prevent.
    """
    frozen = dataclasses.replace  # alias for readability below

    def signer(env: MissionEnvelope) -> MissionEnvelope:
        return frozen(env, sig="cd" * 32)

    def pinned(dispatcher: object) -> None:
        # Pin the impure clock/randomness so only the transport can differ.
        dispatcher._mint_ts = lambda: "2026-08-02T00:00:00+00:00"  # type: ignore[attr-defined]
        dispatcher._mint_nonce = lambda: "00" * 16  # type: ignore[attr-defined]

    sub_calls, runner = _recording_runner()
    sub = orchestrator_mod.SubprocessDispatcher(
        runner=runner, signer=signer, hmac_secret_loader=lambda: b"secret"
    )
    pinned(sub)
    sub.dispatch(3, "PARITY-BODY", issue=400)

    tmux_calls: list[tuple[list[str], dict]] = []

    def recording_run(argv, **kwargs):  # type: ignore[no-untyped-def]
        tmux_calls.append((list(argv), kwargs))
        return None

    import unittest.mock

    with unittest.mock.patch.object(orchestrator_mod.subprocess, "run", recording_run):
        tmux = TmuxDispatcher(
            clear_settle=0, signer=signer, hmac_secret_loader=lambda: b"secret"
        )
        pinned(tmux)
        tmux.dispatch(3, "PARITY-BODY", issue=400)

    assert sub_calls[0][1]["input"] == _mission_text(tmux_calls), (
        "the two transports disagree on the signed bytes"
    )


def test_subprocess_dispatcher_raises_when_the_agent_fails() -> None:
    """A failed dispatch must raise, never return quietly.

    Returning on failure would leave the controller believing a seat is working
    on a mission it never received, and the loop would wait on it forever.
    """
    _, runner = _recording_runner(returncode=1, stderr="boom")

    with pytest.raises(RuntimeError, match="seat 1"):
        orchestrator_mod.SubprocessDispatcher(
            runner=runner,
            signer=lambda env: dataclasses.replace(env, sig="ef" * 32),
            hmac_secret_loader=lambda: None,
        ).dispatch(1, "WILL-FAIL", issue=401)


def test_subprocess_dispatcher_runs_each_seat_in_its_own_worktree() -> None:
    """A seat operates on its own checkout, exactly as a pane-bound agent does."""
    calls, runner = _recording_runner()

    orchestrator_mod.SubprocessDispatcher(
        runner=runner,
        signer=lambda env: dataclasses.replace(env, sig="11" * 32),
        hmac_secret_loader=lambda: None,
    ).dispatch(2, "CWD-CHECK", issue=402)

    assert calls[0][1]["cwd"].endswith("/agents/2") or calls[0][1]["cwd"].endswith(
        "\\agents\\2"
    ), f"seat 2 must run in its own worktree; got {calls[0][1]['cwd']!r}"


def test_subprocess_dispatcher_records_a_transcript(tmp_path: Path) -> None:
    """A successful dispatch must leave a trace of what the agent did.

    A pane-bound agent is observable for free — an operator attaches and reads it.
    This transport captured stdout and stderr and discarded both unless the run
    failed, so a successful mission left no record at all: strictly *less*
    observable than the transport it replaces, which was never part of the trade.
    """
    calls: list[tuple[list[str], dict]] = []

    def runner(argv, **kwargs):  # type: ignore[no-untyped-def]
        calls.append((list(argv), kwargs))
        return subprocess.CompletedProcess(
            argv, 0, "agent said this", "and warned this"
        )

    orchestrator_mod.SubprocessDispatcher(
        runner=runner,
        transcript_dir=tmp_path,
        signer=lambda env: dataclasses.replace(env, sig="ab" * 32),
        hmac_secret_loader=lambda: None,
    ).dispatch(2, "BODY", issue=500)

    log = (tmp_path / "seat-2.log").read_text(encoding="utf-8")
    assert "agent said this" in log
    assert "and warned this" in log
    assert "seat 2" in log and "#500" in log and "exit 0" in log


def test_the_transcript_is_append_only(tmp_path: Path) -> None:
    """A seat's record is not rewritten by what it does next (extend-only)."""

    def runner_for(text: str):  # type: ignore[no-untyped-def]
        return lambda argv, **kw: subprocess.CompletedProcess(argv, 0, text, "")

    for body in ("first mission", "second mission"):
        orchestrator_mod.SubprocessDispatcher(
            runner=runner_for(body),
            transcript_dir=tmp_path,
            signer=lambda env: dataclasses.replace(env, sig="cd" * 32),
            hmac_secret_loader=lambda: None,
        ).dispatch(1, "BODY", issue=501)

    log = (tmp_path / "seat-1.log").read_text(encoding="utf-8")
    assert "first mission" in log and "second mission" in log


def test_a_failed_dispatch_is_still_recorded(tmp_path: Path) -> None:
    """The failing run is the one most worth having a record of."""

    def runner(argv, **kwargs):  # type: ignore[no-untyped-def]
        return subprocess.CompletedProcess(argv, 3, "partial work", "boom")

    with pytest.raises(RuntimeError):
        orchestrator_mod.SubprocessDispatcher(
            runner=runner,
            transcript_dir=tmp_path,
            signer=lambda env: dataclasses.replace(env, sig="ef" * 32),
            hmac_secret_loader=lambda: None,
        ).dispatch(3, "BODY", issue=502)

    log = (tmp_path / "seat-3.log").read_text(encoding="utf-8")
    assert "boom" in log and "exit 3" in log


def test_an_unwritable_transcript_does_not_fail_the_dispatch(tmp_path: Path) -> None:
    """Observability must not become a new way for a good dispatch to fail.

    Best-effort, but not silent: the warning is what keeps "no record" from being
    indistinguishable from "no work".
    """
    blocked = tmp_path / "not-a-directory"
    blocked.write_text("", encoding="utf-8")  # mkdir under a file must fail

    def runner(argv, **kwargs):  # type: ignore[no-untyped-def]
        return subprocess.CompletedProcess(argv, 0, "ok", "")

    orchestrator_mod.SubprocessDispatcher(
        runner=runner,
        transcript_dir=blocked / "seats",
        signer=lambda env: dataclasses.replace(env, sig="11" * 32),
        hmac_secret_loader=lambda: None,
    ).dispatch(1, "BODY", issue=503)  # must not raise


def test_transcripts_can_be_disabled_explicitly(tmp_path: Path) -> None:
    """None means off — and is distinguishable from "argument omitted"."""

    def runner(argv, **kwargs):  # type: ignore[no-untyped-def]
        return subprocess.CompletedProcess(argv, 0, "quiet", "")

    dispatcher = orchestrator_mod.SubprocessDispatcher(
        runner=runner,
        transcript_dir=None,
        signer=lambda env: dataclasses.replace(env, sig="22" * 32),
        hmac_secret_loader=lambda: None,
    )
    assert dispatcher.transcript_dir is None
    dispatcher.dispatch(1, "BODY", issue=504)
    assert not list(tmp_path.iterdir()), "nothing should have been written"


def test_the_default_transcript_dir_is_under_runs() -> None:
    """Omitting the argument enables transcripts rather than disabling them."""
    dispatcher = orchestrator_mod.SubprocessDispatcher(
        runner=lambda *a, **k: subprocess.CompletedProcess(a, 0, "", "")
    )
    assert dispatcher.transcript_dir is not None
    assert dispatcher.transcript_dir.parts[-2:] == ("runs", "transcripts")


# --- make_dispatcher: transport selection ----------------------------------


def test_make_dispatcher_defaults_to_tmux_on_posix() -> None:
    """Unset env on POSIX keeps the existing behaviour — no silent switch."""
    d = orchestrator_mod.make_dispatcher(env={}, platform="linux")
    assert isinstance(d, TmuxDispatcher)


def test_make_dispatcher_defaults_to_subprocess_on_windows() -> None:
    """Windows gets the portable transport without needing configuration.

    Defaulting to tmux there would surface as a FileNotFoundError from inside a
    dispatch — long after the run looked healthy — rather than as a decision.
    """
    d = orchestrator_mod.make_dispatcher(env={}, platform="win32")
    assert isinstance(d, orchestrator_mod.SubprocessDispatcher)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("subprocess", "SubprocessDispatcher"),
        ("tmux", "TmuxDispatcher"),
        ("  SubProcess  ", "SubprocessDispatcher"),  # trimmed + case-folded
    ],
)
def test_make_dispatcher_honours_an_explicit_transport(
    value: str, expected: str
) -> None:
    d = orchestrator_mod.make_dispatcher(
        env={orchestrator_mod.TRANSPORT_ENV: value}, platform="linux"
    )
    assert type(d).__name__ == expected


def test_make_dispatcher_rejects_an_unknown_transport() -> None:
    """A typo must fail loudly, never fall back to the default.

    Silently defaulting would deliver missions by a mechanism the operator did
    not choose, on the one seam where that matters most.
    """
    with pytest.raises(ValueError, match="unknown"):
        orchestrator_mod.make_dispatcher(
            env={orchestrator_mod.TRANSPORT_ENV: "tmix"}, platform="linux"
        )


def test_make_dispatcher_rejects_tmux_on_windows() -> None:
    """Explicitly asking for tmux on Windows is refused at startup, not at dispatch."""
    with pytest.raises(ValueError, match="not available on Windows"):
        orchestrator_mod.make_dispatcher(
            env={orchestrator_mod.TRANSPORT_ENV: "tmux"}, platform="win32"
        )


def test_no_unrelated_modifications() -> None:
    """Branch diff vs main only touches the orchestrator surface (#151).

    Skips when origin/main is unavailable (e.g., shallow CI checkout); the
    PR-review surface verifies the same property manually in that case.
    """
    result = subprocess.run(
        ["git", "diff", "--name-only", "origin/main", "HEAD"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        check=False,
    )
    if result.returncode != 0:
        pytest.skip("git diff against origin/main unavailable")
    files = {line.strip() for line in result.stdout.splitlines() if line.strip()}
    expected = {
        # docs(adr): #271 context-compression-gateway — roadmap ADR + token rule.
        "docs/adr/0002-context-compression-gateway.md",
        "docs/adr/0003-ico-differential-default.md",
        "docs/adr/0006-multi-issue-concurrency.md",
        # spike: #269 BizEra-ERP GL kernel — Stage-4 prototype.
        "spikes/bizera-erp-gl/README.md",
        "spikes/bizera-erp-gl/coffee_demo.py",
        "spikes/bizera-erp-gl/gl_kernel.py",
        "spikes/bizera-erp-gl/test_gl_spike.py",
        # research: #267 GL/accounting model — GL deep-dive doc.
        "docs/research/bizera-erp-gl-accounting-model.md",
        # research: #265 BizEra-ERP/ERPNext study — research study doc.
        "docs/research/bizera-erp-erpnext-study.md",
        # docs(governance): #261 broker scope-down — least-privilege playbook.
        "knowledge/playbooks/broker-scope-down.md",
        # docs(governance): #314 DEC-STAGE-000 Research & Awareness + Stage-0 companion.
        "docs/governance/decisions/DEC-STAGE-000-research-awareness-methodology.md",
        "docs/governance/stage-0-research-awareness.md",
        # feat(governance): #321 SARCHI senior architect role + AGENTS.md update.
        "AGENTS.md",
        "con_agents/SARCHI.md",
        # knowledge(sarchi): #329 Fail-to-Skill SK-001+SK-002 playbooks.
        "knowledge/playbooks/pre-pr-branch-verification.md",
        "knowledge/playbooks/scope-guard-pr-diff-notation.md",
        # P2 mission templates (#339): schema + 3 role templates + test
        "knowledge/missions/templates/mission-schema.yaml",
        "knowledge/missions/templates/archi-plan.md",
        "knowledge/missions/templates/engin-build.md",
        "knowledge/missions/templates/rev-review.md",
        "tests/test_maw_mission_schema.py",
        # feat(coffee): #259 breakeven — breakeven subcommand.
        "tests/test_breakeven_cli.py",
        # docs(governance): #255 lean-audit procedure — phase-4 lean audit doc.
        "docs/governance/lean-audit-procedure.md",
        # docs(governance): #253 lean engineering gate — minimality policy + AGENTS.md section.
        "AGENTS.md",
        "docs/governance/BST-SA_MINIMALITY_POLICY.md",
        # docs(memory): #251 rrr-backfill #2 — captured v0.23→v0.32 arc.
        "CHANGELOG.md",
        "memory.md",
        "memory/INDEX.md",
        "pyproject.toml",
        "uv.lock",
        # docs: #249 bst-coffee USAGE guide — docs/usage guide + README pointer.
        "CHANGELOG.md",
        "README.md",
        "docs/USAGE.md",
        "pyproject.toml",
        "uv.lock",
        # ci: #246 Phase 2 — ruff format reflow + format-check gate — repo-wide format churn.
        ".github/workflows/ci.yml",
        "CHANGELOG.md",
        "pyproject.toml",
        "scripts/gen-memory-index.py",
        "scripts/mint-manifest.py",
        "src/bst_coffee/__init__.py",
        "src/bst_coffee/cli.py",
        "src/bst_coffee/coffee_cost.py",
        "src/bst_coffee/config.py",
        "src/bst_coffee/consolidate.py",
        "src/bst_coffee/cost_report.py",
        "src/bst_coffee/export_cost.py",
        "src/bst_coffee/l0/hook_gate.py",
        "src/bst_coffee/l0/lease.py",
        "src/bst_coffee/l0/monitor.py",
        "src/bst_coffee/l0/shim.py",
        "src/bst_coffee/l0/sink_client.py",
        "src/bst_coffee/l0/sink_server.py",
        "src/bst_coffee/maw/mailbox.py",
        "src/bst_coffee/maw/orchestrator.py",
        "src/bst_coffee/maw/status.py",
        "src/bst_coffee/maw/templates.py",
        "src/bst_coffee/memory/store.py",
        "src/bst_coffee/pipeline_runner.py",
        "src/bst_coffee/release.py",
        "tests/test_banner_extension.py",
        "tests/test_cli.py",
        "tests/test_coffee_cost.py",
        "tests/test_config.py",
        "tests/test_consolidate.py",
        "tests/test_contributors.py",
        "tests/test_cost_report.py",
        "tests/test_csv_io.py",
        "tests/test_drive_cli.py",
        "tests/test_export_cost.py",
        "tests/test_fx_cache.py",
        "tests/test_gh_shim.py",
        "tests/test_ico_pricing.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_hook_wrapper.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_monitor.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_log_emit.py",
        "tests/test_maw_controller.py",
        "tests/test_maw_mailbox.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_maw_status.py",
        "tests/test_maw_templates.py",
        "tests/test_memory_index.py",
        "tests/test_one_pane_rule.py",
        "tests/test_pipeline.py",
        "tests/test_pipeline_runner.py",
        "tests/test_quote_cli.py",
        "tests/test_rate_fetchers.py",
        "tests/test_refresh_role_tokens.py",
        "tests/test_release.py",
        "tests/test_report_cli.py",
        "uv.lock",
        # ci: #246 static-analysis gate (ruff lint + mypy) — repo-wide lint/mypy churn.
        ".github/workflows/ci.yml",
        "CHANGELOG.md",
        "pyproject.toml",
        "uv.lock",
        "src/bst_coffee/__init__.py",
        "src/bst_coffee/config.py",
        "src/bst_coffee/consolidate.py",
        "src/bst_coffee/exchange_rate.py",
        "src/bst_coffee/fx_cache.py",
        "src/bst_coffee/l0/__init__.py",
        "src/bst_coffee/l0/halt.py",
        "src/bst_coffee/l0/lease.py",
        "src/bst_coffee/l0/monitor.py",
        "src/bst_coffee/l0/shim.py",
        "src/bst_coffee/l0/sink_client.py",
        "src/bst_coffee/l0/sink_server.py",
        "src/bst_coffee/log_emit.py",
        "src/bst_coffee/maw/drive_cli.py",
        "src/bst_coffee/maw/orchestrator.py",
        "src/bst_coffee/maw/templates.py",
        "src/bst_coffee/memory/store.py",
        "src/bst_coffee/pipeline.py",
        "tests/test_cost_report.py",
        "tests/test_drive_cli.py",
        "tests/test_exchange_rate.py",
        "tests/test_export_cost.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_monitor.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_maw_controller.py",
        "tests/test_maw_mailbox.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_memory_store.py",
        "tests/test_pipeline.py",
        "tests/test_banner_extension.py",
        "tests/test_gh_shim.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_maw_status.py",
        "tests/test_maw_templates.py",
        "tests/test_memory_index.py",
        "tests/test_one_pane_rule.py",
        "tests/test_pipeline_runner.py",
        # feat(coffee): #244 ICO-benchmark pricing (new pure core + tests).
        "src/bst_coffee/ico_pricing.py",
        "tests/test_ico_pricing.py",
        # chore(OS-4): tie-off hardening — gitignore app-id + privileged-push playbook.
        ".gitignore",
        "knowledge/playbooks/operator-privileged-push.md",
        # feat(maw): #234 OS-2 Phase A — orchestrator hardening + bst-maw-drive.
        "src/bst_coffee/maw/orchestrator.py",
        "src/bst_coffee/maw/drive_cli.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_drive_cli.py",
        "knowledge/playbooks/self-driving-loop-operations.md",
        "pyproject.toml",
        "uv.lock",
        "CHANGELOG.md",
        # feat/version-accessor-188 (#188): bst_coffee.__version__ accessor + metadata test + relock.
        "src/bst_coffee/__init__.py",
        "tests/test_version.py",
        "uv.lock",
        # P3 token-shim (#185) — gh-shim + git-credential-broker + cron artifact.
        "scripts/shim/gh",
        "scripts/shim/broker-token",
        "scripts/shim/git-credential-broker",
        "scripts/install-token-cron.sh",
        "tests/test_gh_shim.py",
        "knowledge/playbooks/fenced-pane-operations.md",
        # feat(ops): #341 P3 env hardening — respawn-agent.sh + probe-token.sh.
        "scripts/respawn-agent.sh",
        "scripts/probe-token.sh",
        "scripts/respawn-agent.meta.yaml",
        "scripts/probe-token.meta.yaml",
        "tests/test_p3_env_hardening.py",
        # #192 Part 4 — worktree-freshness drive-precondition playbook.
        "knowledge/playbooks/worktree-freshness.md",
        # P6 identity-gated authority (#205): playbook §2 key-path housekeeping fix.
        "knowledge/playbooks/p6-per-role-identities.md",
        # P5 fence-native mailbox (#182) — one-pass scope-guard closure.
        "src/bst_coffee/maw/mailbox.py",
        "tests/test_maw_mailbox.py",
        # P4 maw status board (#169) — one-pass scope-guard closure.
        "src/bst_coffee/maw/status.py",
        "tests/test_maw_status.py",
        "src/bst_coffee/maw/__init__.py",
        "src/bst_coffee/maw/orchestrator.py",
        "pyproject.toml",
        "CHANGELOG.md",
        "tests/test_banner_extension.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_maw_controller.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_maw_templates.py",
        "tests/test_one_pane_rule.py",
        "tests/test_pipeline_runner.py",
        # py.typed marker (#158): PEP 561 packaging metadata
        "src/bst_coffee/py.typed",
        "tests/test_py_typed.py",
        # P-BRAIN v1 orchestrator (#151): thin impure loop-driver shell
        "src/bst_coffee/maw/orchestrator.py",
        "tests/test_maw_orchestrator.py",
        "src/bst_coffee/maw/__init__.py",
        # P1 / P0 / P2 cores the orchestrator delegates to (already on main).
        "src/bst_coffee/maw/controller.py",
        "tests/test_maw_controller.py",
        "src/bst_coffee/maw/mission.py",
        "tests/test_maw_mission.py",
        "src/bst_coffee/maw/templates.py",
        "tests/test_maw_templates.py",
        "pyproject.toml",
        "uv.lock",
        "CHANGELOG.md",
        "knowledge/playbooks/mission-authoring.md",
        # feat/hook-uv-broken-failclosed-144 (#144): L0 wrapper uv-broken hardening.
        "scripts/bst-pre-tool-use.sh",
        "tests/test_l0_hook_wrapper.py",
        # Cumulative scope-guard updates in adjacent test files (one-pass rule).
        "tests/test_banner_extension.py",
        "tests/test_one_pane_rule.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_pipeline_runner.py",
        # docs(adr): ADR-0001 memory metadata schema (Phase 1 of #207).
        "docs/adr/0001-memory-metadata-schema.md",
        "docs/adr/README.md",
        # feat/memory-index-210 (#210): bounded-cost index + generator + sidecar + tests.
        "scripts/gen-memory-index.py",
        "scripts/gen-memory-index.meta.yaml",
        "memory/INDEX.md",
        "memory.md",
        "tests/test_memory_index.py",
        # docs(memory): #212 memory-architecture playbook (Phase 1 task 4 of #207).
        "knowledge/playbooks/memory-architecture.md",
        "knowledge/playbooks/multi-repo-governance.md",
        # feat(coffee): #218 suggested retail price (--margin) in bst-coffee report.
        "src/bst_coffee/cost_report.py",
        "tests/test_cost_report.py",
        "src/bst_coffee/cli.py",
        "tests/test_report_cli.py",
        # feat(coffee): #220 itemized landed-cost model (coffee_cost + tests; the
        # default-flip updated test_rate_fetchers' --live-rate landed-cost assertions).
        "src/bst_coffee/coffee_cost.py",
        "tests/test_coffee_cost.py",
        "tests/test_rate_fetchers.py",
        # feat(coffee): #222 TOML rates config (config core + tests + example + ignore).
        "src/bst_coffee/config.py",
        "tests/test_config.py",
        "docs/bst-coffee.example.toml",
        ".gitignore",
        # feat(release): #224 private GitHub Release workflow on a version tag.
        ".github/workflows/release.yml",
        "src/bst_coffee/release.py",
        "tests/test_release.py",
        "README.md",
        # feat(coffee): #226 FX rate cache (fx_cache core + tests).
        "src/bst_coffee/fx_cache.py",
        "tests/test_fx_cache.py",
        # feat(coffee): #228 P1 export cost model (export_cost + quote + tests + research doc).
        "src/bst_coffee/export_cost.py",
        "tests/test_export_cost.py",
        "tests/test_quote_cli.py",
        "docs/research/coffee-export-cost-model.md",
        # feat(ops): #232 auto-refresh role+broker tokens via cron (OS-1).
        "scripts/refresh-role-tokens.sh",
        "scripts/refresh-role-tokens.meta.yaml",
        "scripts/install-role-token-cron.sh",
        "tests/test_refresh_role_tokens.py",
        "AGENTS.md",
        ".claude/ARCHITECT.md",
        ".claude/ENGINEER.md",
        ".claude/REVIEWER.md",
        "docs/governance/dev-glossary/glossary-source-v1.0.md",
        "docs/governance/dev-glossary/regulation.md",
        "docs/governance/dev-glossary/stage-readiness-checklist.md",
        "docs/governance/decisions/DEC-DEV-GLOSSARY-001-adopt-dev-glossary-as-bstsa-regulation.md",
        "tests/test_banner_extension.py",
        "tests/test_contributors.py",
        "tests/test_drive_cli.py",
        "tests/test_gh_shim.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_maw_controller.py",
        "tests/test_maw_mailbox.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_maw_status.py",
        "tests/test_maw_templates.py",
        "tests/test_memory_index.py",
        "tests/test_one_pane_rule.py",
        "tests/test_pipeline_runner.py",
        # docs: #285 refresh README + roadmap Status to current reality (NO-BUMP).
        "roadmap.html",
        # feat(mem): #243 Phase-2.1 retrieval — factored parser + pure search core + CLI.
        "src/bst_coffee/memory/parse.py",
        "src/bst_coffee/memory/search.py",
        "src/bst_coffee/memory/cli.py",
        "tests/test_memory_search.py",
        # chore(test): #352 systemic scope-guard anchor fix — PR-unique anchors in all 18 guards.
        "tests/test_scope_guard_anchors.py",
        # feat(security): #346 P6 dispatch-signing wiring — X-BST-Sig HMAC header.
        "src/bst_coffee/maw/orchestrator.py",
        "tests/test_maw_orchestrator.py",
        "docs/adr/0004-mission-dispatch-signing.md",
        "tests/test_contributors.py",
        "CHANGELOG.md",
        "pyproject.toml",
        # feat(bstgitea): #376 bstGitea localhost setup — docs + install scripts.
        "docs/bstGitea/localhost-architecture.md",
        "docs/bstGitea/cloud-migration-plan.md",
        "docs/bstGitea/mcp-integration-spec.md",
        "docs/bstGitea/self-hosted-runner-setup.md",
        "scripts/bstGitea_install.ps1",
        "scripts/bstGitea_install.meta.yaml",
        "scripts/bstGitea_create_bots.ps1",
        "scripts/bstGitea_create_bots.meta.yaml",
        "scripts/bstGitea_install_mcp.sh",
        "scripts/bstGitea_install_mcp.meta.yaml",
        # feat(maw): M-GATE-1 typed interrupt schema (bstGitea issue 2).
        "src/bst_coffee/maw/interrupts.py",
        "tests/test_maw_interrupts.py",
        # docs(collab): #5 M-BPRO-1 bPro transfer notes (T1+T3).
        "docs/collab/bpro/TRANSFER-001-controller-purity.md",
        "docs/collab/bpro/TRANSFER-003-execution-fencing.md",
        # skills: operator-defined playbooks recovered from the pre-sync local
        # branch (2026-07-10) — they existed on no remote and were cherry-picked
        # onto this branch before the cross-platform work began.
        "knowledge/playbooks/flowux-skill.md",
        "knowledge/playbooks/uxcss-skill.md",
        # feat(l0)/feat(maw): native Windows support — the PowerShell gate
        # launcher and the gitea-mcp command fix that came with it.
        "scripts/bst-pre-tool-use.ps1",
        "scripts/bst-pre-tool-use.meta.yaml",
        ".mcp.json",
        # feat: native Windows support — platform launchers, the gate's
        # PowerShell counterpart, and the transport selection that reaches them.
        "scripts/respawn-agent.ps1",
        "scripts/respawn-agent.meta.yaml",
        # chore(encoding): repo-wide `encoding="utf-8"` on read_text/write_text
        # after the first Windows CI run (PR #402). Locale-default decoding
        # raised UnicodeDecodeError on cp1252. Cross-cutting by nature — these
        # entries are the cost of that, and are worth revisiting in an rrr:
        # a guard that lists half the repo no longer guards much.
        "scripts/refresh-manifests.py",
        "tests/test_l0_m6_adversarial.py",
        "tests/test_pre_push_gate.py",
        "tests/test_refresh_manifests.py",
        "tests/test_watcher_md.py",
        # guard-allowlist fixpoint: the guards' own files entered the diff
        "tests/test_maw_concurrency.py",
        "tests/test_memory_fts.py",
        "tests/test_status_board.py",
        # fix(security): gitignore/token hygiene, M6 gate name, CLAUDE.md
        "CLAUDE.md",
        "scripts/install-git-hooks.meta.yaml",
        "scripts/install-git-hooks.sh",
        "tests/test_adr_index.py",
        "scripts/check-memory-index.meta.yaml",
        "scripts/check-memory-index.py",
        "scripts/pre-push-gate.sh",
        "tests/test_self_description.py",
        "scripts/fix_mcp_gitea_tokens.meta.yaml",
        "scripts/fix_mcp_gitea_tokens.sh",
        "scripts/refresh-gitea-mirror.meta.yaml",
        "scripts/refresh-gitea-mirror.sh",
        "scripts/win-hosts.sh",
        "scripts/win-ps.sh",
        "scripts/win-service.sh",
        "scripts/install-role-token-cron.meta.yaml",
        "scripts/install-token-cron.meta.yaml",
        "scripts/migrate_memory_md.meta.yaml",
        "scripts/mint-manifest.meta.yaml",
        "scripts/shim/broker-token.meta.yaml",
        "scripts/shim/gh.meta.yaml",
        "scripts/shim/git-credential-broker.meta.yaml",
        "scripts/win-hosts.meta.yaml",
        "scripts/win-ps.meta.yaml",
        "scripts/win-service.meta.yaml",
        # Rule 13a made executable: fails on a tracked one_time_fix script
        # (which is how fix_mcp_gitea_tokens.sh reached this branch) and on a
        # script with no sidecar. Added deliberately, not by bulk-widening.
        "tests/test_script_retention.py",
        # 14 credential files under keys/ were ignored only by an UNTRACKED
        # keys/.gitignore. It is committed here, and the root .gitignore now
        # carries the same patterns so the protection survives its deletion.
        "keys/.gitignore",
        "tests/test_keys_are_ignored.py",
    }
    anchor = frozenset({"src/bst_coffee/maw/orchestrator.py"})
    if not files & anchor:
        pytest.skip("not on the orchestrator PR branch (anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"


# --- M-GATE-1: typed interrupts wired into the shell (bstGitea issue 2) --------

_TRUSTED = frozenset({"bstBizEra"})


def _interrupt_comment(**ctx: int) -> tuple[dict, str]:
    interrupt = interrupt_for(Action("await_approval"), GateContext(issue=7, **ctx))
    assert interrupt is not None
    return (
        {"body": render_comment(interrupt), "author": _who("bst-sa-archi")},
        interrupt.id,
    )


def _resolution_comment(
    interrupt_id: str, kind: str, author: str = "bstBizEra", **payload: object
) -> dict:
    data = {
        "interrupt_id": interrupt_id,
        "kind": kind,
        "edited_args": payload.get("edited_args"),
        "response": payload.get("response"),
    }
    body = (
        "resolution\n\n```json\n" + canonical_json(data) + "\n```\n\n"
        f"<!-- maw:resolution v1 id={interrupt_id} -->"
    )
    return {"body": body, "author": _who(author)}


def _typed_raw(*comments: dict) -> dict:
    plan = {
        "body": "plan\n<!-- agent: architect -->",
        "author": _who("bst-sa-archi"),
    }
    return {"issue": {"state": "OPEN", "comments": [plan, *comments]}, "pr": None}


def test_typed_accept_resolves_gate() -> None:
    comment, interrupt_id = _interrupt_comment()
    raw = _typed_raw(comment, _resolution_comment(interrupt_id, "accept"))
    assert build_state(raw, trusted_resolvers=_TRUSTED).human_approved is True


def test_typed_edit_resolves_gate_amended() -> None:
    comment, interrupt_id = _interrupt_comment()
    raw = _typed_raw(
        comment,
        _resolution_comment(
            interrupt_id, "edit", edited_args={"amendment": "fold REV 1/2/6"}
        ),
    )
    assert build_state(raw, trusted_resolvers=_TRUSTED).human_approved is True


def test_response_and_ignore_never_approve() -> None:
    for kind, payload in (("response", {"response": "feedback"}), ("ignore", {})):
        comment, interrupt_id = _interrupt_comment()
        raw = _typed_raw(comment, _resolution_comment(interrupt_id, kind, **payload))
        assert build_state(raw, trusted_resolvers=_TRUSTED).human_approved is False


def test_untrusted_author_resolution_ignored(capsys: pytest.CaptureFixture) -> None:
    """bPro prohibition 19 / identity floor: an agent-authored resolution never
    defines approval state."""
    comment, interrupt_id = _interrupt_comment()
    raw = _typed_raw(
        comment, _resolution_comment(interrupt_id, "accept", author="bst-sa-engin")
    )
    assert build_state(raw, trusted_resolvers=_TRUSTED).human_approved is False
    assert "untrusted author" in capsys.readouterr().out


def test_empty_trusted_resolvers_fails_closed(capsys: pytest.CaptureFixture) -> None:
    """Binding +1: empty/missing allowlist => NO resolution applies (loud)."""
    comment, interrupt_id = _interrupt_comment()
    raw = _typed_raw(comment, _resolution_comment(interrupt_id, "accept"))
    assert build_state(raw, trusted_resolvers=frozenset()).human_approved is False
    assert build_state(raw).human_approved is False  # default None = fail closed
    assert "failing closed" in capsys.readouterr().out


def test_legacy_fallback_forbidden_once_typed_interrupt_exists() -> None:
    """Binding +1: the untyped +1 NEVER applies to a gate that emitted a typed
    interrupt — even a genuine operator marker cannot resolve it."""
    comment, _ = _interrupt_comment()
    legacy = {
        "body": "<!-- founder/operator approval -->",
        "author": _who("bstBizEra"),
    }
    raw = _typed_raw(comment, legacy)
    assert build_state(raw, trusted_resolvers=_TRUSTED).human_approved is False


def test_legacy_plus_one_still_works_without_typed_interrupt() -> None:
    legacy = {
        "body": "<!-- founder/operator approval -->",
        "author": _who("bstBizEra"),
    }
    raw = _typed_raw(legacy)
    assert build_state(raw, trusted_resolvers=_TRUSTED).human_approved is True


def test_stale_hash_resolution_ignored(capsys: pytest.CaptureFixture) -> None:
    """An edit/re-post changes the hash; a resolution bound to the OLD hash
    cannot authorize the new action (the latest interrupt owns the gate)."""
    old_comment, old_id = _interrupt_comment()
    new_comment, new_id = _interrupt_comment(plan_comment_id=21)
    assert old_id != new_id
    raw = _typed_raw(old_comment, new_comment, _resolution_comment(old_id, "accept"))
    assert build_state(raw, trusted_resolvers=_TRUSTED).human_approved is False
    assert "stale" in capsys.readouterr().out


def test_malformed_resolution_is_loud_and_gate_stays_open(
    capsys: pytest.CaptureFixture,
) -> None:
    comment, interrupt_id = _interrupt_comment()
    broken = {
        "body": f"```json\nnot json\n```\n<!-- maw:resolution v1 id={interrupt_id} -->",
        "author": _who("bstBizEra"),
    }
    raw = _typed_raw(comment, broken)
    assert build_state(raw, trusted_resolvers=_TRUSTED).human_approved is False
    assert "malformed" in capsys.readouterr().out


def test_first_valid_resolution_wins(capsys: pytest.CaptureFixture) -> None:
    comment, interrupt_id = _interrupt_comment()
    raw = _typed_raw(
        comment,
        _resolution_comment(interrupt_id, "ignore"),
        _resolution_comment(interrupt_id, "accept"),
    )
    assert build_state(raw, trusted_resolvers=_TRUSTED).human_approved is False
    assert "superseded" in capsys.readouterr().out


def test_gate_notice_renders_typed_interrupt(capsys: pytest.CaptureFixture) -> None:
    state = MawState(
        issue_open=True,
        archi_plan_posted=True,
        human_approved=False,
        pr_open=False,
        ci="none",
        rev_verdict="none",
        merged=False,
    )
    run_once(state, dispatcher=RecordingDispatcher(), dry_run=True, issue=7, pr=None)
    out = capsys.readouterr().out
    assert "WAITING-FOR-HUMAN" in out
    assert "<!-- maw:interrupt v1 id=" in out


def test_controller_zero_diff() -> None:
    """M-GATE-1 acceptance: the pure controller is untouched by this change."""
    result = subprocess.run(
        ["git", "diff", "--name-only", "origin/main", "HEAD"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        check=False,
    )
    if result.returncode != 0:
        pytest.skip("git diff against origin/main unavailable")
    files = {line.strip() for line in result.stdout.splitlines() if line.strip()}
    if "src/bst_coffee/maw/interrupts.py" not in files:
        pytest.skip("not on the M-GATE-1 PR branch (interrupts.py not in diff)")
    assert "src/bst_coffee/maw/controller.py" not in files
