"""Tests for the pure MAW mission-template core (#148).

Covers render determinism, the three role templates' sacred-gate markers
(architect STOPs for +1, engineer switches off before merge, reviewer comments
and never merges), the standard gate-behavior reminders carried by every role, a
static purity guard on the module source, and the one-pass scope guard.
"""

from __future__ import annotations

import ast
import contextlib
import inspect
import io
import os
import subprocess
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from bst_coffee.maw import (
    MissionEnvelope,
    MissionSpec,
    render,
    render_signed,
    sign_mission,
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


def test_reviewer_template_casts_verdict_not_merge() -> None:
    """The reviewer render casts a real review verdict and still never merges (#205).

    Pre-#205 it posted a `--comment` verdict; now REV is a distinct actor and casts
    a real `gh pr review --approve` / `--request-changes`. The sacred-gate "never
    merge (merge is the human gate)" is preserved — an approving review is NOT a
    merge.
    """
    out = render(template_for("reviewer", issue=148, pr=149))
    lowered = out.lower()
    assert "--approve" in lowered
    assert "--request-changes" in lowered
    assert "never merge" in lowered


def test_reviewer_template_emits_real_approve() -> None:
    """#205 Part 2: the reviewer step emits real `--approve`/`--request-changes` verbs.

    The verdict step (not the sacred-gate line) must name both review verbs, and the
    marker line is KEPT in the verdict body (≥2 occurrences across the render, the
    #199 comment-marker fallback) — proving the switch from `--comment` is real but
    the marker discipline survives.
    """
    out = render(template_for("reviewer", issue=205, pr=206))
    steps_region = out.split("Steps:", 1)[1]
    assert "gh pr review --approve" in steps_region
    assert "gh pr review --request-changes" in steps_region
    # The reviewer marker stays in the verdict body (step + trailer) → ≥2 times.
    assert out.count("<!-- agent: reviewer -->") >= 2


def test_architect_step_emits_marker() -> None:
    """#192 Part 3: the architect's plan step instructs emitting the role marker.

    ``build_state`` keys ``archi_plan_posted`` off ``<!-- agent: architect -->`` in
    the agent's POSTED comment, so the step must tell the agent to emit it. The
    marker therefore appears at least twice in the render: once in the step
    instruction, once as the mission's own trailer (last line).
    """
    out = render(template_for("architect", issue=192, pr=193))
    assert out.count("<!-- agent: architect -->") >= 2
    # The marker is named inside the numbered Steps section, not only the trailer.
    steps_region = out.split("Steps:", 1)[1].rsplit("<!-- agent: architect -->", 1)[0]
    assert "<!-- agent: architect -->" in steps_region


def test_reviewer_step_emits_marker() -> None:
    """#192 Part 3: the reviewer's verdict step instructs emitting the role marker.

    Forward-looking symmetry with the architect plan marker; the engineer
    deliberately has NO step marker (its work is detected structurally via the PR).
    """
    out = render(template_for("reviewer", issue=192, pr=193))
    assert out.count("<!-- agent: reviewer -->") >= 2
    steps_region = out.split("Steps:", 1)[1].rsplit("<!-- agent: reviewer -->", 1)[0]
    assert "<!-- agent: reviewer -->" in steps_region

    # The engineer asymmetry (operator-confirmed): no marker in its step text —
    # only the single mission trailer, so the count stays at exactly one.
    eng = render(template_for("engineer", issue=192, pr=193))
    assert eng.count("<!-- agent: engineer -->") == 1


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

    # #189/#192: Step 0 runs under the GRANTED `uv run` prefix (never the
    # fence-denied `python3`), pinned to the canonical repo (#192 Part 2), and
    # disambiguates the mission-envelope verifier from the L0 `l0/shim.py` one.
    assert (
        "uv run --project /opt/bst-sa python - <<'PY'" in out
    )  # exact granted run command
    # No line may *invoke* python3 (a warning that names it in prose is fine).
    assert not any(line.strip().startswith("python3") for line in out.splitlines())
    assert "bst_coffee.maw.verify_mission" in out
    assert "l0/shim.py" in out

    # MAW-SIGNED header carries the envelope's signed fields.
    assert "MAW-SIGNED" in out
    assert "issue: 166" in out
    assert "nonce: deadbeef" in out
    assert "sig: " + "ff" * 8 in out

    # The exact canonical body is wrapped verbatim (signed payload == acted-on).
    assert body in out
    # render(spec, envelope=) defers entirely to render_signed(envelope).
    assert out == render_signed(env)


def test_step0_invokes_canonical_project() -> None:
    """#192 Part 2: Step 0 pins the verify to the canonical repo, not the worktree.

    The invocation must be ``uv run --project /opt/bst-sa python`` — the granted
    ``uv run`` prefix, resolving ``verify_mission`` from the operator-controlled
    main checkout (staleness-proof + a stronger trust root than the agent's own,
    possibly-tampered worktree). The ``_VERIFY_RECIPE`` body itself is unchanged.
    """
    spec = template_for("engineer", issue=192, pr=193)
    env = MissionEnvelope(
        issue=192,
        agent=2,
        steps=render(spec),
        ts="2026-06-13T00:00:00+00:00",
        nonce="deadbeef",
        sig="ff" * 8,
    )
    out = render(spec, envelope=env)

    assert "uv run --project /opt/bst-sa python - <<'PY'" in out
    # The canonical project path is named on the invocation line specifically.
    invocation = next(line for line in out.splitlines() if line.startswith("uv run"))
    assert "--project /opt/bst-sa" in invocation
    # The recipe body is untouched — still the same verify call, byte-for-byte.
    for recipe_line in templates_mod._VERIFY_RECIPE.splitlines():
        assert recipe_line in out


# --- #189: prove the Step-0 recipe actually verifies, end-to-end ---------------
#
# The bug that #189 fixes was not a typo to reword but a *runnability* failure: an
# agent must be able to run Step 0 and reach ``ok=True`` for a genuine mission and
# ``ok=False`` for a tampered one. These tests SIGN a real envelope, render the
# signed dispatch, then execute the literal ``_VERIFY_RECIPE`` against it.

_TEST_SEAT = 2


def _make_keys() -> tuple[bytes, bytes]:
    """Return (private_pem, public_pem) for a fresh Ed25519 operator key."""
    private_key = Ed25519PrivateKey.generate()
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return private_pem, public_pem


def _signed_dispatch(
    private_pem: bytes, *, agent: int = _TEST_SEAT
) -> tuple[str, MissionEnvelope]:
    """Sign a real engineer mission and return its rendered signed-dispatch text."""
    body = render(template_for("engineer", issue=189, pr=190))
    unsigned = MissionEnvelope(
        issue=189,
        agent=agent,
        steps=body,
        ts="2026-06-12T00:00:00+00:00",
        nonce="0123456789abcdef",
        sig="",
    )
    signed = sign_mission(unsigned, private_pem)
    return render_signed(signed), signed


def _run_recipe(mission_text: str, pubkey_path: Path, *, seat: int = _TEST_SEAT) -> str:
    """Execute the literal Step-0 recipe in-process; return its stdout (e.g. 'ok True').

    Uses the module's ``_VERIFY_RECIPE`` verbatim (only ``<YOUR-SEAT>`` filled in,
    exactly as the agent would), so the test proves the SHIPPED recipe, not a copy.
    """
    recipe = templates_mod._VERIFY_RECIPE.replace("<YOUR-SEAT>", str(seat))
    Path("mission.txt").write_text(
        mission_text, encoding="utf-8"
    )  # recipe reads cwd-relative mission.txt
    os.environ["BST_OPERATOR_PUBKEY_PATH"] = str(pubkey_path)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        exec(compile(recipe, "<verify-recipe>", "exec"), {})  # noqa: S102 — runs the shipped recipe text
    return buf.getvalue().strip()


def test_step0_recipe_verifies_genuine_mission(tmp_path, monkeypatch) -> None:
    """The shipped Step-0 recipe prints ``ok True`` for a genuinely-signed mission."""
    private_pem, public_pem = _make_keys()
    pub_path = tmp_path / "operator.pub.pem"
    pub_path.write_bytes(public_pem)
    mission_text, _ = _signed_dispatch(private_pem)

    monkeypatch.chdir(tmp_path)
    assert _run_recipe(mission_text, pub_path) == "ok True"


def test_step0_recipe_rejects_tampered_body(tmp_path, monkeypatch) -> None:
    """Tampering the signed body (one byte in the steps) makes the recipe print ``ok False``."""
    private_pem, public_pem = _make_keys()
    pub_path = tmp_path / "operator.pub.pem"
    pub_path.write_bytes(public_pem)
    mission_text, _ = _signed_dispatch(private_pem)

    # Flip a character inside the signed body (between the BEGIN/END markers).
    tampered = mission_text.replace("ENGIN (agent-2)", "ENGIN (agent-9)")
    assert tampered != mission_text  # the tamper actually landed inside the body

    monkeypatch.chdir(tmp_path)
    assert _run_recipe(tampered, pub_path) == "ok False"


def test_step0_recipe_rejects_tampered_signature(tmp_path, monkeypatch) -> None:
    """Corrupting the ``sig`` header line makes the recipe print ``ok False``."""
    private_pem, public_pem = _make_keys()
    pub_path = tmp_path / "operator.pub.pem"
    pub_path.write_bytes(public_pem)
    mission_text, signed = _signed_dispatch(private_pem)

    # Flip the first hex digit of the signature (still valid hex, wrong value).
    flipped = "0" if signed.sig[0] != "0" else "1"
    tampered = mission_text.replace(
        f"sig: {signed.sig}", f"sig: {flipped}{signed.sig[1:]}"
    )
    assert tampered != mission_text

    monkeypatch.chdir(tmp_path)
    assert _run_recipe(tampered, pub_path) == "ok False"


def test_step0_recipe_rejects_wrong_key(tmp_path, monkeypatch) -> None:
    """A genuine signature checked against a DIFFERENT operator key → ``ok False``."""
    private_pem, _ = _make_keys()
    _, other_public_pem = _make_keys()  # unrelated key
    pub_path = tmp_path / "operator.pub.pem"
    pub_path.write_bytes(other_public_pem)
    mission_text, _ = _signed_dispatch(private_pem)

    monkeypatch.chdir(tmp_path)
    assert _run_recipe(mission_text, pub_path) == "ok False"


def test_step0_recipe_runs_under_uv_run_python(tmp_path) -> None:
    """The recipe form is runnable under the granted ``uv run python`` prefix (#189).

    Proves the exact dispatched command shape works: feed the recipe to
    ``uv run python -`` (stdin), reading the saved ``mission.txt`` from cwd, with
    the project resolved so ``bst_coffee`` imports. Skips only if ``uv`` is
    unavailable in the environment.
    """
    private_pem, public_pem = _make_keys()
    pub_path = tmp_path / "operator.pub.pem"
    pub_path.write_bytes(public_pem)
    mission_text, _ = _signed_dispatch(private_pem)
    (tmp_path / "mission.txt").write_text(mission_text, encoding="utf-8")
    recipe = templates_mod._VERIFY_RECIPE.replace("<YOUR-SEAT>", str(_TEST_SEAT))

    try:
        result = subprocess.run(
            ["uv", "run", "--project", str(REPO_ROOT), "python", "-"],
            input=recipe,
            text=True,
            capture_output=True,
            cwd=str(tmp_path),
            env={**os.environ, "BST_OPERATOR_PUBKEY_PATH": str(pub_path)},
            check=False,
        )
    except FileNotFoundError:
        pytest.skip("uv not available in this environment")
    assert result.returncode == 0, (
        f"uv run failed (rc={result.returncode}):\n{result.stderr.strip()[:400]}"
    )
    assert "ok True" in result.stdout


def test_render_signed_empty_sig_includes_step0_block() -> None:
    """render_signed with sig='' still emits the Step-0 verify block (fail-closed).

    ADR-0005 §3 (corrected): the Step-0 block is NOT omitted when sig is empty;
    it is always present so that verification runs and returns ok False, preventing
    silent acceptance of an unsigned mission.
    """
    env = MissionEnvelope(
        issue=42,
        agent=2,
        steps="PLAN BODY",
        ts="2026-06-26T00:00:00+00:00",
        nonce="cafebabe",
        sig="",
    )
    out = render_signed(env)
    assert "Step 0" in out, "Step-0 block must be present even for empty sig"
    assert "MAW-SIGNED" in out
    assert "verify_mission" in out


def test_render_signed_empty_sig_fails_verification(tmp_path, monkeypatch) -> None:
    """render_signed with sig='' produces 'ok False' when the Step-0 recipe runs.

    Confirms the fail-closed contract: an empty signature triggers the verify
    block, and verification fails rather than silently succeeding.
    """
    _, public_pem = _make_keys()
    pub_path = tmp_path / "operator.pub.pem"
    pub_path.write_bytes(public_pem)
    monkeypatch.chdir(tmp_path)
    env = MissionEnvelope(
        issue=42,
        agent=_TEST_SEAT,
        steps="PLAN BODY",
        ts="2026-06-26T00:00:00+00:00",
        nonce="cafebabe",
        sig="",
    )
    mission_text = render_signed(env)
    assert _run_recipe(mission_text, pub_path) == "ok False"


# --- P7 (#378): render_signed hmac_hex parameter --------------------------------


def test_render_signed_without_hmac_unchanged() -> None:
    """render_signed(env) and render_signed(env, hmac_hex=None) are byte-identical.

    Confirms backward-compat: callers that don't pass hmac_hex get P6 output.
    """
    env = MissionEnvelope(
        issue=99,
        agent=1,
        steps="UNCHANGED BODY",
        ts="2026-06-27T00:00:00+00:00",
        nonce="deadbeef",
        sig="e" * 88,
    )
    out_default = render_signed(env)
    out_explicit_none = render_signed(env, hmac_hex=None)
    assert out_default == out_explicit_none
    assert not out_default.startswith("X-BST-Sig: ")
    assert "Step 0b" not in out_default
    assert "verify_dispatch" not in out_default
    assert "Step 0" in out_default
    assert "verify_mission" in out_default


def test_render_signed_with_hmac_includes_header_and_step0b() -> None:
    """render_signed(env, hmac_hex=...) prepends X-BST-Sig and appends Step 0b.

    Asserts: correct first line, Step 0 precedes Step 0b, verify_dispatch named,
    SIGNED_BEGIN/END present, no structural regression on Ed25519 Step 0.
    """
    fake_hmac = "a" * 64
    env = MissionEnvelope(
        issue=378,
        agent=2,
        steps="P7 PLAN BODY",
        ts="2026-06-27T00:00:00+00:00",
        nonce="cafecafe",
        sig="f" * 88,
    )
    out = render_signed(env, hmac_hex=fake_hmac)
    first_line = out.split("\n", 1)[0]
    assert first_line == f"X-BST-Sig: {fake_hmac}"
    assert "Step 0b" in out
    assert "verify_dispatch" in out
    assert "MISSION-REJECTED: HMAC mismatch" in out
    # Ed25519 Step 0 still present and precedes Step 0b
    assert "Step 0" in out
    assert "verify_mission" in out
    step0_pos = out.index("Step 0 —")
    step0b_pos = out.index("Step 0b —")
    assert step0_pos < step0b_pos, "Step 0 must appear before Step 0b"
    # Signed body delimiters still correct
    assert "----- BEGIN SIGNED MISSION -----" in out
    assert "----- END SIGNED MISSION -----" in out
    assert out.endswith("----- END SIGNED MISSION -----")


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
    assert not leaked, (
        f"templates.py must import only {allowed_top}; found: {sorted(leaked)}"
    )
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
        "README.md",
        "roadmap.html",
        # feat(mem): #243 Phase-2.1 retrieval — factored parser + pure search core + CLI.
        "src/bst_coffee/memory/parse.py",
        "src/bst_coffee/memory/search.py",
        "src/bst_coffee/memory/cli.py",
        "tests/test_memory_search.py",
        # chore(test): #352 systemic scope-guard anchor fix — PR-unique anchors in all 18 guards.
        "tests/test_scope_guard_anchors.py",
        # fix(test): REV bugs (c)+(e) — skip-masking + empty-sig contract tests + ADR-0005 §3.
        "tests/test_maw_templates.py",
        "docs/adr/0005-p7-step0-agent-verify.md",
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
        # docs(collab): #5 M-BPRO-1 bPro transfer notes (T1+T3).
        "docs/collab/bpro/TRANSFER-001-controller-purity.md",
        "docs/collab/bpro/TRANSFER-003-execution-fencing.md",
        # chore(encoding): repo-wide `encoding="utf-8"` on read_text/write_text
        # after the first Windows CI run (PR #402). Locale-default decoding
        # raised UnicodeDecodeError on cp1252. Cross-cutting by nature — these
        # entries are the cost of that, and are worth revisiting in an rrr:
        # a guard that lists half the repo no longer guards much.
        ".mcp.json",
        "knowledge/playbooks/flowux-skill.md",
        "knowledge/playbooks/uxcss-skill.md",
        "scripts/bst-pre-tool-use.meta.yaml",
        "scripts/bst-pre-tool-use.ps1",
        "scripts/refresh-manifests.py",
        "scripts/respawn-agent.ps1",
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
        # fix(playbooks): #470 the mission fence prescribed a denied git form.
        "tests/test_playbook_seat_commands.py",
        # fix(playbooks): #470 worktree creation is operator work; fence marked.
        "knowledge/playbooks/git-worktree-lifecycle.md",
    }
    anchor = frozenset({"src/bst_coffee/maw/templates.py"})
    if not files & anchor:
        pytest.skip("not on the MAW templates PR branch (anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
