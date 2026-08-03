"""Tests for L0-G3 Halt mechanics (issue #49).

The shim verdicts (``HALT_HARD`` / ``HALT_SOFT``) only *name* the disposition;
G3 wires them through a ``HaltControllerProtocol`` that production fulfils
via ``HaltController`` (real ``os.kill`` + drain + exit) and tests fulfil
via ``RecordingHaltController`` (records calls instead of acting).

Plus: HALT_SOFT latches sticky on the shim — once a soft-halt fires, every
subsequent ``check_call`` returns the same sticky result without
re-consulting the manifest.
"""

from __future__ import annotations

import json
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from bst_coffee.l0.halt import (
    DEFAULT_DRAIN_SECS,
    HALT_HARD_EXIT_CODE,
    RecordingHaltController,
    _NullHaltController,
)
from bst_coffee.l0.shim import (
    MissionManifest,
    ToolShim,
    Verdict,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


# --- Fixtures (mirror test_l0_shim.py; keeping this test self-contained) ---


@pytest.fixture
def keypair() -> tuple[Ed25519PrivateKey, Any]:
    priv = Ed25519PrivateKey.generate()
    return priv, priv.public_key()


@pytest.fixture
def pubkey_path(tmp_path: Path, keypair: tuple[Ed25519PrivateKey, Any]) -> Path:
    _, pub = keypair
    path = tmp_path / "operator.pub.pem"
    path.write_bytes(
        pub.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    return path


class CapturingSink:
    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    def record_event(self, event: dict[str, Any]) -> None:
        self.events.append(event)


def build_signed_manifest(
    *,
    keypair: tuple[Ed25519PrivateKey, Any],
    tmp_path: Path,
    issued_at: float | None = None,
    expires_at: float | None = None,
    nonce: str = "nonce-g3",
    capabilities: dict[str, list[str]] | None = None,
    file_name: str = "manifest.json",
) -> Path:
    priv, _ = keypair
    issued_at = issued_at if issued_at is not None else time.time()
    expires_at = expires_at if expires_at is not None else issued_at + 3600
    capabilities = capabilities if capabilities is not None else {}
    doc = {
        "actor": "operator",
        "issued_at": issued_at,
        "expires_at": expires_at,
        "nonce": nonce,
        "capabilities": capabilities,
    }
    payload = json.dumps(doc, sort_keys=True, separators=(",", ":")).encode("utf-8")
    doc["signature"] = priv.sign(payload).hex()
    path = tmp_path / file_name
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def env_for(*, manifest_path: Path, pubkey_path: Path) -> dict[str, str]:
    return {
        "BST_MANIFEST_PATH": str(manifest_path),
        "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
    }


# --- 7 plan tests ---


def test_halt_hard_invokes_controller() -> None:
    """Missing manifest → HALT_HARD → controller.halt_hard called with default drain."""
    sink = CapturingSink()
    controller = RecordingHaltController()
    shim = ToolShim.from_env(env={}, sink=sink, halt_controller=controller)
    result = shim.check_call(tool="gh_pr_create", target="owner/repo")
    assert result.verdict is Verdict.HALT_HARD
    assert controller.hard_calls == [DEFAULT_DRAIN_SECS]
    assert controller.soft_calls == 0


def test_halt_soft_invokes_controller(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Expired manifest → HALT_SOFT → controller.halt_soft called exactly once."""
    past = time.time() - 3600
    manifest_path = build_signed_manifest(
        keypair=keypair, tmp_path=tmp_path, issued_at=past - 100, expires_at=past
    )
    sink = CapturingSink()
    controller = RecordingHaltController()
    shim = ToolShim.from_env(
        env=env_for(manifest_path=manifest_path, pubkey_path=pubkey_path),
        sink=sink,
        halt_controller=controller,
    )
    result = shim.check_call(tool="gh_pr_create", target="owner/repo")
    assert result.verdict is Verdict.HALT_SOFT
    assert controller.soft_calls == 1
    assert controller.hard_calls == []


def test_halt_soft_is_sticky(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Two calls on an expired manifest: both HALT_SOFT; controller called twice."""
    past = time.time() - 3600
    manifest_path = build_signed_manifest(
        keypair=keypair, tmp_path=tmp_path, issued_at=past - 100, expires_at=past
    )
    sink = CapturingSink()
    controller = RecordingHaltController()
    shim = ToolShim.from_env(
        env=env_for(manifest_path=manifest_path, pubkey_path=pubkey_path),
        sink=sink,
        halt_controller=controller,
    )
    r1 = shim.check_call(tool="gh_pr_create", target="owner/repo")
    r2 = shim.check_call(tool="gh_pr_create", target="owner/repo")
    assert r1.verdict is Verdict.HALT_SOFT
    assert r2.verdict is Verdict.HALT_SOFT
    assert controller.soft_calls == 2


def test_halt_soft_blocks_allow(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Sticky soft-halt wins even if a fresh valid manifest is re-injected.

    The shim has no public ``refresh_manifest`` API yet; per the routing brief,
    directly assigning ``shim._manifest = new_manifest`` is acceptable for this
    PR's test. The test asserts that sticky-soft blocks ALLOW even with an
    otherwise-valid manifest.
    """
    past = time.time() - 3600
    expired_manifest_path = build_signed_manifest(
        keypair=keypair, tmp_path=tmp_path, issued_at=past - 100, expires_at=past
    )
    fresh_manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        capabilities={"gh_pr_create": ["owner/repo"]},
        nonce="nonce-fresh",
        file_name="fresh.json",
    )
    sink = CapturingSink()
    controller = RecordingHaltController()
    shim = ToolShim.from_env(
        env=env_for(manifest_path=expired_manifest_path, pubkey_path=pubkey_path),
        sink=sink,
        halt_controller=controller,
    )
    # First call latches sticky soft-halt.
    r1 = shim.check_call(tool="gh_pr_create", target="owner/repo")
    assert r1.verdict is Verdict.HALT_SOFT
    # Inject a fresh valid manifest directly.
    shim._manifest = MissionManifest.load_from_env(
        env=env_for(manifest_path=fresh_manifest_path, pubkey_path=pubkey_path)
    )
    # Second call should STILL HALT_SOFT — sticky wins, not the fresh manifest.
    r2 = shim.check_call(tool="gh_pr_create", target="owner/repo")
    assert r2.verdict is Verdict.HALT_SOFT
    # No ALLOW events recorded.
    assert all(e.get("event_type") != "tool_call_authorized" for e in sink.events)


def test_halt_hard_drain_secs_passed() -> None:
    """drain_secs kwarg on shim flows through to controller.halt_hard(drain_secs)."""
    sink = CapturingSink()
    controller = RecordingHaltController()
    shim = ToolShim.from_env(
        env={}, sink=sink, halt_controller=controller, drain_secs=2.0
    )
    result = shim.check_call(tool="gh_pr_create", target="owner/repo")
    assert result.verdict is Verdict.HALT_HARD
    assert controller.hard_calls == [2.0]


def test_null_halt_controller_no_crash() -> None:
    """Default shim (no halt_controller) doesn't crash on HALT_HARD verdict.

    The default is ``_NullHaltController`` which is a no-op — the verdict is
    still returned, but no process action is taken. Backward-compat invariant
    for PR #46 callers.
    """
    sink = CapturingSink()
    # No halt_controller argument → defaults to _NullHaltController.
    shim = ToolShim.from_env(env={}, sink=sink)
    result = shim.check_call(tool="gh_pr_create", target="owner/repo")
    # Returns normally; no exception. Verdict is HALT_HARD as before.
    assert result.verdict is Verdict.HALT_HARD
    # Confirm the default controller is the null variant.
    assert isinstance(shim._halt_controller, _NullHaltController)


def test_halt_hard_after_halt_soft(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Sticky-soft wins over what would otherwise be HALT_HARD.

    Once in sticky-soft state, a subsequent call that would on a fresh shim
    produce HALT_HARD (e.g. via clock_integrity by mutating the manifest)
    should STILL return HALT_SOFT — the sticky check is first and decisive.
    """
    past = time.time() - 3600
    expired_manifest_path = build_signed_manifest(
        keypair=keypair, tmp_path=tmp_path, issued_at=past - 100, expires_at=past
    )
    sink = CapturingSink()
    controller = RecordingHaltController()
    shim = ToolShim.from_env(
        env=env_for(manifest_path=expired_manifest_path, pubkey_path=pubkey_path),
        sink=sink,
        halt_controller=controller,
    )
    # Latch sticky soft via the expired manifest.
    r1 = shim.check_call(tool="gh_pr_create", target="owner/repo")
    assert r1.verdict is Verdict.HALT_SOFT
    # Now swap in a HALT_HARD-eligible state: clear the manifest entirely so
    # the manifest-None path would normally trigger HALT_HARD.
    shim._manifest = None
    # Second call: sticky-soft wins, NOT halt-hard.
    r2 = shim.check_call(tool="gh_pr_create", target="owner/repo")
    assert r2.verdict is Verdict.HALT_SOFT, (
        f"sticky-soft must beat HALT_HARD; got {r2.verdict!r}"
    )
    # Hard halt was never called.
    assert controller.hard_calls == []


# --- Cross-platform halt (native Windows support) ---


def _run_halt_in_subprocess(platform_value: str | None, drain_secs: float) -> int:
    """Call the real ``halt_hard`` in a child, optionally forcing ``sys.platform``.

    ``halt_hard`` ends its process by design, so it cannot be exercised in the
    test process. The child reports the outcome through its exit status, which
    is exactly the contract under test.

    The platform override is applied *after* the imports: assigning
    ``sys.platform = "win32"`` before them makes stdlib modules (``shutil``)
    try to import ``_winapi`` and fail. halt_hard reads ``sys.platform`` at call
    time, so patching it late still selects the branch under test.
    """
    spoof = f"import sys; sys.platform = {platform_value!r}\n" if platform_value else ""
    program = (
        "from bst_coffee.l0.halt import HaltController\n"
        f"{spoof}"
        f"HaltController(drain_secs={drain_secs!r}).halt_hard()\n"
        "raise SystemExit(0)  # unreachable: halt_hard must never return\n"
    )
    return subprocess.run(
        [sys.executable, "-c", program],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    ).returncode


def test_halt_hard_exits_64_on_windows_without_sigkill() -> None:
    """On win32 the halt path must still end the process with exit 64.

    Windows has no ``signal.SIGKILL``; the pre-existing POSIX sequence raised
    AttributeError there, which on a fail-closed path means the process would
    have *survived* a HALT_HARD verdict. Exit 64 — not 1, not a traceback —
    is the whole guarantee.
    """
    assert _run_halt_in_subprocess("win32", 0.0) == HALT_HARD_EXIT_CODE


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX signal path")
def test_halt_hard_still_terminates_on_posix() -> None:
    """The POSIX SIGTERM → SIGKILL sequence is untouched by the win32 branch.

    With a zero drain the process dies *from SIGTERM*, so the child's status is
    ``-SIGTERM`` rather than 64 — exit 64 is only the fallback for signals that
    failed to deliver. Both are halts; exit 0 is the single forbidden outcome,
    because it would mean ``halt_hard`` returned to its caller.
    """
    rc = _run_halt_in_subprocess(None, 0.0)
    assert rc in (-signal.SIGTERM, -signal.SIGKILL, HALT_HARD_EXIT_CODE), (
        f"POSIX halt must terminate the process; got returncode {rc}"
    )


def test_nonce_log_path_is_not_hardcoded_to_slash_tmp(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """The default nonce log lands in the platform temp dir, not a literal /tmp.

    On Windows a literal ``/tmp/...`` is unwritable, ``_save_nonce_log`` swallows
    the OSError, and replay protection silently degrades to a single call — a
    failure that is invisible in the suite output, which R5 forbids.
    """
    from bst_coffee.l0 import hook_gate

    monkeypatch.delenv("BST_NONCE_LOG_PATH", raising=False)
    # tmp_path rather than a literal POSIX string: Path normalises separators per
    # platform, so a "/some/temp" prefix comparison passes on Linux and fails on
    # Windows for a path that is in fact correct. Compare Paths, not strings.
    fake_tmp = tmp_path / "platform-temp"
    monkeypatch.setattr(hook_gate.tempfile, "gettempdir", lambda: str(fake_tmp))

    path = hook_gate._nonce_log_path()

    assert path.parent == fake_tmp, (
        f"nonce log must sit in the platform temp dir; got {path}"
    )
    assert path.name.startswith("bst-nonce-")


# --- Scope guard ---


def test_no_unrelated_modifications() -> None:
    """Diff vs origin/main touches only the L0-G3 deliverable files."""
    result = subprocess.run(
        ["git", "diff", "--name-only", "origin/main", "HEAD"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        check=False,
    )
    if result.returncode != 0:
        pytest.fail(
            "git diff against origin/main unavailable — add fetch-depth: 0 to CI checkout"
        )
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
        # feat/maw-controller-p1 (#138): pure MAW decision core
        "src/bst_coffee/maw/__init__.py",
        "src/bst_coffee/maw/controller.py",
        # P0 signed missions (#146): pure verify/sign core
        "src/bst_coffee/maw/mission.py",
        "tests/test_maw_mission.py",
        # feat/maw-templates-p2 (#148): pure mission-template core
        "src/bst_coffee/maw/templates.py",
        "tests/test_maw_templates.py",
        "tests/test_maw_controller.py",
        # G3 original deliverables
        "src/bst_coffee/l0/halt.py",
        "src/bst_coffee/l0/shim.py",
        "src/bst_coffee/l0/__init__.py",
        "tests/test_l0_halt.py",
        # G6 extensions (scope guard updated cumulatively)
        "src/bst_coffee/l0/lease.py",
        "src/bst_coffee/l0/monitor.py",
        "src/bst_coffee/l0/sink_client.py",
        "src/bst_coffee/l0/sink_server.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_monitor.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        # CI config (fail-closed fix)
        ".github/workflows/ci.yml",
        # M0-G1 extensions (scope guard updated cumulatively)
        "scripts/mint-manifest.py",
        "scripts/bst-pre-tool-use.sh",
        "src/bst_coffee/l0/hook_gate.py",
        ".claude/settings.json",
        "tests/test_l0_hook_gate.py",
        # feat/hook-fail-closed-139 (#139): wrapper fail-closed test
        "tests/test_l0_hook_wrapper.py",
        # M2 extensions (scope guard updated cumulatively)
        # P-BRAIN v1 orchestrator (#151): thin impure loop-driver shell
        "src/bst_coffee/maw/orchestrator.py",
        "tests/test_maw_orchestrator.py",
        "pyproject.toml",
        "uv.lock",
        "knowledge/playbooks/mission-authoring.md",
        # docs/rrr-130: pilot retro + promotion + playbook
        "AGENTS.md",
        "memory.md",
        "knowledge/playbooks/fenced-pane-operations.md",
        # feat(ops): #341 P3 env hardening — respawn-agent.sh + probe-token.sh.
        "scripts/respawn-agent.sh",
        "scripts/probe-token.sh",
        "scripts/respawn-agent.meta.yaml",
        "scripts/probe-token.meta.yaml",
        "tests/test_p3_env_hardening.py",
        # #192 Part 4 — worktree-freshness drive-precondition playbook.
        "knowledge/playbooks/worktree-freshness.md",
        # feat/bcel-rate-127: live BCEL rate fetcher
        "src/bst_coffee/rate_fetchers.py",
        "tests/test_rate_fetchers.py",
        # feat/report-cli-98: bst-coffee report subcommand
        "src/bst_coffee/cli.py",
        "tests/test_report_cli.py",
        # feat/csv-writer-99: write_price_rows + cumulative guard update
        "CHANGELOG.md",
        "tests/test_banner_extension.py",
        "tests/test_one_pane_rule.py",
        # feat/cli-m8 (#111): __main__ CLI entry point
        "src/bst_coffee/__main__.py",
        "tests/test_cli.py",
        # feat/row-error-tolerance-m7 (#110): csv_io errors collector
        "src/bst_coffee/csv_io.py",
        "tests/test_csv_io.py",
        # feat/log-emit-m5 (#108): emit wiring + cumulative guard update
        "src/bst_coffee/log_emit.py",
        "src/bst_coffee/pipeline_runner.py",
        "tests/test_log_emit.py",
        "tests/test_pipeline_runner.py",
        ".mcp.json",
        "src/bst_coffee/memory/mcp_server.py",
        "scripts/migrate_memory_md.py",
        "tests/test_memory_mcp.py",
        # P6 identity-gated authority (#205): playbook §2 key-path housekeeping fix.
        "knowledge/playbooks/p6-per-role-identities.md",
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
        # feat(coffee): #220 itemized landed-cost model (coffee_cost + tests).
        "src/bst_coffee/coffee_cost.py",
        "tests/test_coffee_cost.py",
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
        # skills: operator-defined playbooks recovered from the pre-sync local
        # branch (2026-07-10) — they existed on no remote and were cherry-picked
        # onto this branch before the cross-platform work began.
        "knowledge/playbooks/flowux-skill.md",
        "knowledge/playbooks/uxcss-skill.md",
        # feat(l0): native Windows support — the PowerShell gate launcher.
        "scripts/bst-pre-tool-use.ps1",
        "scripts/bst-pre-tool-use.meta.yaml",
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
    anchor = frozenset({"src/bst_coffee/l0/halt.py"})
    if not files & anchor:
        pytest.skip("not on the feat/l0-g3-halt PR branch (anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
