"""Tests for the pure MAW mission-template core (#148).

Covers render determinism, the three role templates' sacred-gate markers
(architect STOPs for +1, engineer switches off before merge, reviewer comments
and never merges), the standard gate-behavior reminders carried by every role, a
static purity guard on the module source, and the one-pass scope guard.
"""

from __future__ import annotations

import ast
import inspect
import subprocess
from pathlib import Path

import pytest

from bst_coffee.maw import (
    MissionEnvelope,
    MissionSpec,
    render,
    render_signed,
    template_for,
)
from bst_coffee.maw import templates as templates_mod

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_render_deterministic() -> None:
    """Same spec → byte-identical output across repeated renders."""
    spec = template_for("engineer", issue=148, pr=149)
    assert render(spec) == render(spec)

    # A hand-built spec is equally stable (determinism is a property of render,
    # not of template_for's defaults).
    custom = MissionSpec(
        role="engineer",
        issue=1,
        pr=None,
        scope_fence=("only this",),
        steps=("do the thing", "then the other thing"),
    )
    assert render(custom) == render(custom)


def test_architect_template_has_stop_gate() -> None:
    """The architect render carries the STOP-for-+1 sacred gate."""
    out = render(template_for("architect", issue=148))
    assert "STOP" in out
    assert "+1" in out


def test_engineer_template_has_switch_off() -> None:
    """The engineer render carries the switch-off-before-merge sacred gate."""
    out = render(template_for("engineer", issue=148, pr=149))
    lowered = out.lower()
    assert "switch" in lowered
    assert "off" in lowered
    assert "merge" in lowered
    assert "never self-merge" in lowered


def test_reviewer_template_is_comment_not_merge() -> None:
    """The reviewer render says comment-verdict and never merge."""
    out = render(template_for("reviewer", issue=148, pr=149))
    lowered = out.lower()
    assert "comment" in lowered
    assert "never merge" in lowered


def test_all_templates_carry_scope_fence() -> None:
    """Every role's render contains the standard gate-behavior reminders."""
    for role in ("architect", "engineer", "reviewer"):
        out = render(template_for(role, issue=148, pr=149))
        # The four L0 fence rules, baked in as data, must appear in every render.
        assert "granted prefixes" in out
        assert "`cd`" in out
        assert "--body-file" in out
        assert "git grep" in out
        # ...alongside the role's own scope fence.
        assert "Scope discipline" in out


def test_render_has_canonical_banner() -> None:
    """Each role's render starts with its banner and ends with the agent trailer.

    v1.1 (#161): the canonical banner (first line) + ``<!-- agent: role -->``
    trailer (last line) per AGENTS.md § Comment signatures, so provenance tooling
    and ``build_state``'s ``archi_plan_posted`` key match orchestrator-emitted text.
    """
    expected = {
        "architect": "🧠 **ARCHI (agent-1)**",
        "engineer": "🔧 **ENGIN (agent-2)**",
        "reviewer": "🔎 **REV (agent-3)**",
    }
    for role, banner in expected.items():
        out = render(template_for(role, issue=161, pr=162))
        lines = out.split("\n")
        assert lines[0].startswith(banner), f"{role} banner missing on first line"
        assert lines[-1] == f"<!-- agent: {role} -->", f"{role} trailer not last line"


def test_render_without_envelope_unchanged() -> None:
    """No envelope → byte-identical v1.1 body (back-compat); no signed wrapping.

    ``render(spec)`` and ``render(spec, envelope=None)`` must agree, and neither
    may carry the ``MAW-SIGNED`` header — the unsigned path is untouched by #166.
    """
    spec = template_for("engineer", issue=166, pr=167)
    body = render(spec)
    assert render(spec, envelope=None) == body
    assert "MAW-SIGNED" not in body
    # Still the v1.1 shape: banner first line, agent trailer last line.
    assert body.startswith("🔧 **ENGIN (agent-2)**")
    assert body.rstrip().endswith("<!-- agent: engineer -->")


def test_render_with_envelope_has_verify_step() -> None:
    """With an envelope → verify-first Step 0 + reject-on-invalid, wrapping the
    verbatim canonical body beneath a ``MAW-SIGNED`` header (#166).

    The signed payload (``envelope.steps``) is what the agent acts on, so it must
    appear verbatim; the Step-0 instruction (which is NOT in the signed bytes)
    must name the verify call, the pubkey path, and the STOP/reject behavior.
    """
    spec = template_for("engineer", issue=166, pr=167)
    body = render(spec)
    env = MissionEnvelope(
        issue=166,
        agent=2,
        steps=body,
        ts="2026-06-11T00:00:00+00:00",
        nonce="deadbeef",
        sig="ff" * 8,
    )
    out = render(spec, envelope=env)

    # Verify-first Step 0 + reject-on-invalid.
    assert "Step 0" in out
    assert "verify_mission" in out
    assert "BST_OPERATOR_PUBKEY_PATH" in out
    assert "MISSION-REJECTED" in out
    assert "STOP" in out

    # MAW-SIGNED header carries the envelope's signed fields.
    assert "MAW-SIGNED" in out
    assert "issue: 166" in out
    assert "nonce: deadbeef" in out
    assert "sig: " + "ff" * 8 in out

    # The exact canonical body is wrapped verbatim (signed payload == acted-on).
    assert body in out
    # render(spec, envelope=) defers entirely to render_signed(envelope).
    assert out == render_signed(env)


def test_render_is_pure() -> None:
    """Static guard: templates.py imports no IO modules and makes no IO calls.

    Unlike ``mission.py``, this module's *data* deliberately names shell commands
    — the gate-behavior fences encode ``git`` / ``gh`` / ``uv run``, ``git grep``
    not bare ``grep``, and the no-``tmux``-probing scope rule — so a raw
    substring scan would false-positive on the very fence content the module
    exists to encode. The real invariant the plan asks for is structural: no
    IO/subprocess/network/clock **imports** and no IO **call** patterns. We prove
    it by parsing the source: imports must stay within a pure allowlist, and no
    builtin IO/eval call form may appear.
    """
    source = inspect.getsource(templates_mod)

    imported_top: set[str] = set()
    imported_modules: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported_top.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported_top.add(node.module.split(".")[0])
            imported_modules.add(node.module)
    # Stdlib-only at the top level, plus ``bst_coffee`` — permitted SOLELY for the
    # TYPE_CHECKING type ref to the pure ``MissionEnvelope`` that ``render`` now
    # wraps (#166). None of these is an IO module; the real IO guard is the
    # forbidden-call substring scan below.
    allowed_top = {"__future__", "dataclasses", "typing", "bst_coffee"}
    leaked = imported_top - allowed_top
    assert not leaked, f"templates.py must import only {allowed_top}; found: {sorted(leaked)}"
    # Any ``bst_coffee`` import must be the PURE P0 sibling only — never the impure
    # orchestrator or any IO-bearing module — so the no-coupling intent survives
    # even though the reference is type-only.
    bst_modules = {m for m in imported_modules if m.split(".")[0] == "bst_coffee"}
    assert bst_modules <= {"bst_coffee.maw.mission"}, (
        f"templates.py may only type-ref the pure mission sibling; found: {sorted(bst_modules)}"
    )

    # Call/usage patterns that signal IO or dynamic execution — none rely on
    # words that legitimately appear in the fence data (which has no parens).
    forbidden_calls = [
        "subprocess",
        "os.system",
        "open(",
        "exec(",
        "eval(",
        "socket",
        "urllib",
        "requests",
        "send-keys",
    ]
    present = [tok for tok in forbidden_calls if tok in source]
    assert not present, f"templates.py must stay pure; found IO patterns: {present}"


def test_no_unrelated_modifications() -> None:
    """Branch diff vs main only touches the MAW templates surface (#148).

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
        # P3 token-shim (#185) — gh-shim + git-credential-broker + cron artifact.
        "scripts/shim/gh",
        "scripts/shim/broker-token",
        "scripts/shim/git-credential-broker",
        "scripts/install-token-cron.sh",
        "tests/test_gh_shim.py",
        "knowledge/playbooks/fenced-pane-operations.md",
        # P5 fence-native mailbox (#182) — one-pass scope-guard closure.
        "src/bst_coffee/maw/mailbox.py",
        "tests/test_maw_mailbox.py",
        # P4 maw status board (#169) — one-pass scope-guard closure.
        "src/bst_coffee/maw/status.py",
        "tests/test_maw_status.py",
        "src/bst_coffee/maw/__init__.py",
        "src/bst_coffee/maw/orchestrator.py",
        "src/bst_coffee/maw/controller.py",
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
        # P2 mission templates (#148): pure scope-fenced render core.
        "src/bst_coffee/maw/templates.py",
        "tests/test_maw_templates.py",
        "src/bst_coffee/maw/__init__.py",
        # P-BRAIN v1 orchestrator (#151): thin impure loop-driver shell
        "src/bst_coffee/maw/orchestrator.py",
        "tests/test_maw_orchestrator.py",
        "pyproject.toml",
        "uv.lock",
        "CHANGELOG.md",
        "knowledge/playbooks/mission-authoring.md",
        # feat/hook-uv-broken-failclosed-144 (#144): L0 wrapper uv-broken hardening.
        "scripts/bst-pre-tool-use.sh",
        "tests/test_l0_hook_wrapper.py",
        # Cumulative scope-guard updates in adjacent test files (one-pass rule).
        "tests/test_maw_controller.py",
        "tests/test_banner_extension.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_one_pane_rule.py",
        "tests/test_pipeline_runner.py",
    }
    if not files & expected:
        pytest.skip("not on the MAW templates PR branch (expected files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
