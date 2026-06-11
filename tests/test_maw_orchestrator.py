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

import subprocess
from pathlib import Path

import pytest

from bst_coffee.maw import (
    Action,
    MawState,
    ROUTING_KINDS,
    TmuxDispatcher,
    build_state,
    drive,
    run_once,
)
from bst_coffee.maw import orchestrator as orchestrator_mod

REPO_ROOT = Path(__file__).resolve().parents[1]


class RecordingDispatcher:
    """A :class:`Dispatcher` that records every ``(pane, text)`` it is sent."""

    def __init__(self) -> None:
        self.sent: list[tuple[int, str]] = []

    def dispatch(self, pane: int, text: str) -> None:
        self.sent.append((pane, text))


class FakeReader:
    """A :class:`Reader` that returns a fixed raw dict for every fetch."""

    def __init__(self, raw: dict) -> None:
        self.raw = raw
        self.calls = 0

    def fetch(self, issue: int) -> dict:
        self.calls += 1
        return self.raw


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


# --- run_once: the eight plan tests --------------------------------------


def test_routes_plan_when_empty() -> None:
    """Empty issue -> one dispatch to pane 1 (ARCHI); text carries the banner."""
    disp = RecordingDispatcher()
    action = run_once(
        make_state(), dispatcher=disp, dry_run=False, issue=151, pr=None
    )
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
    halt.write_text("stop")
    disp = RecordingDispatcher()
    reader = FakeReader(EMPTY_ISSUE_RAW)
    actions = drive(
        151,
        reader=reader,
        dispatcher=disp,
        max_iterations=5,
        dry_run=False,
        halt_path=halt,
    )
    assert actions == []
    assert disp.sent == []
    assert reader.calls == 0


def test_bounded_iterations(tmp_path: Path) -> None:
    """A never-terminating routing state never exceeds max_iterations dispatches."""
    disp = RecordingDispatcher()
    reader = FakeReader(EMPTY_ISSUE_RAW)  # always -> route_plan, never a stop kind
    actions = drive(
        151,
        reader=reader,
        dispatcher=disp,
        max_iterations=3,
        dry_run=False,
        halt_path=tmp_path / "absent",
    )
    assert len(actions) == 3
    assert len(disp.sent) == 3
    assert all(a.kind == "route_plan" for a in actions)


# --- TmuxDispatcher: the v1.1 autonomous send-keys sequence (#161) --------


def test_dispatcher_sequence_order(monkeypatch: pytest.MonkeyPatch) -> None:
    """The real dispatcher emits the ordered 7-call autonomous sequence.

    Monkeypatch ``subprocess.run`` with a recording shim and assert the
    ``send-keys`` argv *tails* (everything after ``-t {target}``) appear in the
    plan's order: input-clear (Escape, C-u) → ``/clear`` + Enter → mission text →
    Enter → Enter. The inter-Enter pause is NOT a ``send-keys`` and must not appear.
    """
    calls: list[list[str]] = []

    def recording_run(argv, **kwargs):  # type: ignore[no-untyped-def]
        calls.append(list(argv))
        return None

    monkeypatch.setattr(orchestrator_mod.subprocess, "run", recording_run)

    TmuxDispatcher(window="brain").dispatch(2, "MISSION-BODY")

    target = "brain.2"
    # Every call is a tmux send-keys to the same target; assert the tails in order.
    assert [c[:4] for c in calls] == [["tmux", "send-keys", "-t", target]] * 7
    tails = [c[4:] for c in calls]
    assert tails == [
        ["Escape"],
        ["C-u"],
        ["--", "/clear"],
        ["Enter"],
        ["--", "MISSION-BODY"],
        ["Enter"],
        ["Enter"],
    ]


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
    }
    if not files & expected:
        pytest.skip("not on the orchestrator PR branch (expected files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
