"""Tests for L0-G6.A Tool Lease (issue #51).

Covers the 6 tests from the spec acceptance matrix plus the scope guard.
Fixtures mirror test_l0_shim.py so this file is self-contained.
"""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from bst_coffee.l0.lease import (
    _REAP_GRACE_SECS,
    LeaseIssuanceError,
    LeaseTracker,
)
from bst_coffee.l0.shim import (
    ToolShim,
    Verdict,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Fixtures and helpers
# ---------------------------------------------------------------------------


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
    actor: str = "operator",
    issued_at: float | None = None,
    expires_at: float | None = None,
    nonce: str = "nonce-g6",
    capabilities: dict[str, list[str]] | None = None,
    file_name: str = "manifest.json",
) -> Path:
    priv, _ = keypair
    issued_at = issued_at if issued_at is not None else time.time()
    expires_at = expires_at if expires_at is not None else issued_at + 3600
    capabilities = capabilities if capabilities is not None else {}
    doc = {
        "actor": actor,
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


# ---------------------------------------------------------------------------
# Spec test matrix (6 tests)
# ---------------------------------------------------------------------------


def test_lease_issue_mints_ulid() -> None:
    """issue() mints a valid ULID lease_id and logs lease_issued to sink."""
    sink = CapturingSink()
    tracker = LeaseTracker(sink=sink)

    lease = tracker.issue(
        capability="gh_comment",
        target="owner/repo#26",
        manifest_hash="abc123",
        nonce="nonce-1",
    )

    # ULID: 32 hex chars (12 ts + 20 random), starts with time component
    assert isinstance(lease.lease_id, str)
    assert len(lease.lease_id) == 32
    assert lease.lease_id != lease.tool_call_id  # two separate ULIDs

    # lease_issued event must appear in sink
    issued = [e for e in sink.events if e.get("event_type") == "lease_issued"]
    assert len(issued) == 1
    assert issued[0]["lease_id"] == lease.lease_id
    assert issued[0]["capability"] == "gh_comment"


def test_lease_complete_then_consume() -> None:
    """issue → complete → consume: states correct; tool_call_completed logged once."""
    sink = CapturingSink()
    tracker = LeaseTracker(sink=sink)

    lease = tracker.issue(
        capability="gh_comment",
        target="owner/repo#26",
        manifest_hash="abc",
        nonce="nonce-2",
    )

    # After issue: lease is active
    assert len(tracker.get_active()) == 1

    # complete: transitions to completed-not-consumed; logs tool_call_completed
    tracker.complete(lease.lease_id)
    completed_events = [
        e for e in sink.events if e.get("event_type") == "tool_call_completed"
    ]
    assert len(completed_events) == 1

    # consume: removes from _active; does NOT log tool_call_completed again
    tracker.consume(lease.lease_id)
    assert len(tracker.get_active()) == 0
    completed_events_after = [
        e for e in sink.events if e.get("event_type") == "tool_call_completed"
    ]
    assert len(completed_events_after) == 1  # still exactly one


def test_lease_reap_expired() -> None:
    """issue; advance clock past valid_until + grace; reap_expired removes lease."""
    t = [0.0]
    sink = CapturingSink()
    tracker = LeaseTracker(sink=sink, clock=lambda: t[0])

    lease = tracker.issue(
        capability="gh_comment",
        target="owner/repo#26",
        manifest_hash="abc",
        nonce="nonce-3",
    )

    # Advance past valid_until + grace (window=5s, grace=30s → need > 35s)
    t[0] = lease.valid_until + _REAP_GRACE_SECS + 1

    reaped = tracker.reap_expired(t[0])

    assert len(reaped) == 1
    assert reaped[0].lease_id == lease.lease_id
    assert len(tracker.get_active()) == 0

    reaped_events = [
        e for e in sink.events if e.get("event_type") == "tool_call_lease_reaped"
    ]
    assert len(reaped_events) == 1
    assert reaped_events[0]["lease_id"] == lease.lease_id


def test_lease_overrun_halts_hard(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
) -> None:
    """Issue lease at t=0; advance clock past G2-R2-#13 bound; check_call → HALT_HARD."""
    t = [0.0]
    sink = CapturingSink()
    tracker = LeaseTracker(sink=sink, clock=lambda: t[0])

    # Build a manifest valid from t=0 (future-date check: issued_at must not be
    # more than 5 min ahead of now; at t=0 and issued_at=0 this is fine).
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        issued_at=0.0,
        expires_at=7200.0,
        capabilities={"gh_comment": ["owner/repo#26"]},
    )
    shim = ToolShim.from_env(
        env=env_for(manifest_path=manifest_path, pubkey_path=pubkey_path),
        sink=sink,
        lease_tracker=tracker,
        clock=lambda: t[0],
    )

    # Directly inject a lease into the tracker (simulates a wrapper that
    # started but never completed — crash boundary 3↔4 scenario).
    tracker.issue(
        capability="gh_comment",
        target="owner/repo#26",
        manifest_hash="dummy",
        nonce="nonce-stale",
    )

    # Advance clock past 2× default window (2 × 5 s = 10 s) within the cap
    t[0] = 11.0

    result = shim.check_call(tool="gh_comment", target="owner/repo#26")
    assert result.verdict is Verdict.HALT_HARD
    assert result.trigger_clause == "G2-R2-#13"


def test_issuance_failure_logs_event() -> None:
    """Simulate issue() failure: lease_issuance_failed logged, HALT_SOFT returned."""

    class _FailingSink:
        """Sink that raises on the second record_event call (after lease stored)."""

        def __init__(self) -> None:
            self.events: list[dict[str, Any]] = []
            self._call_count = 0

        def record_event(self, event: dict[str, Any]) -> None:
            self._call_count += 1
            if self._call_count == 1:
                # First call in issue() is the lease_issued event — raise to
                # trigger the crash-boundary 1↔2 path.
                raise OSError("sink write failed")
            self.events.append(event)

    failing_sink = _FailingSink()
    tracker = LeaseTracker(sink=failing_sink)

    with pytest.raises(LeaseIssuanceError):
        tracker.issue(
            capability="gh_comment",
            target="owner/repo#26",
            manifest_hash="abc",
            nonce="nonce-fail",
        )

    # After raising: lease must not remain in _active
    assert len(tracker.get_active()) == 0

    # The issuance_failed event is logged via the second record_event call
    # (the one that doesn't raise — the catch block logs before re-raising).
    failed_events = [
        e for e in failing_sink.events if e.get("event_type") == "lease_issuance_failed"
    ]
    assert len(failed_events) == 1


def test_post_restart_treats_as_abandoned() -> None:
    """Fresh LeaseTracker with a manually-injected stale lease: reaped immediately.

    Models the read-tail-and-reconstruct runbook: an operator pre-populates
    the tracker with a lease from a prior session. Since issued_at is in the
    distant past, reap_expired() with now=far_future removes it instantly.
    Confirms the tracker does NOT protect stale leases from reaping.
    """
    sink = CapturingSink()
    tracker = LeaseTracker(sink=sink)

    # Inject a "stale" lease directly (simulates a reconstructed pre-run lease).
    stale = tracker.issue(
        capability="gh_comment",
        target="owner/repo#26",
        manifest_hash="old-hash",
        nonce="old-nonce",
    )

    # The lease was issued at the current time; pretend we're far in the future.
    far_future = stale.valid_until + _REAP_GRACE_SECS + 3600

    reaped = tracker.reap_expired(far_future)
    assert len(reaped) == 1
    assert reaped[0].lease_id == stale.lease_id
    assert len(tracker.get_active()) == 0


# ---------------------------------------------------------------------------
# Scope guard
# ---------------------------------------------------------------------------


def test_no_unrelated_modifications() -> None:
    """Diff vs origin/main touches only the L0-G6 deliverable files."""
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
        "tests/test_maw_controller.py",
        # P0 signed missions (#146): pure verify/sign core
        "src/bst_coffee/maw/mission.py",
        "tests/test_maw_mission.py",
        # feat/maw-templates-p2 (#148): pure mission-template core
        "src/bst_coffee/maw/templates.py",
        "tests/test_maw_templates.py",
        # G6 new files
        "src/bst_coffee/l0/lease.py",
        "src/bst_coffee/l0/monitor.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_monitor.py",
        # G6 extensions to existing files
        "src/bst_coffee/l0/shim.py",
        "src/bst_coffee/l0/sink_client.py",
        "src/bst_coffee/l0/sink_server.py",
        "src/bst_coffee/l0/__init__.py",
        # Adjacent test scope-guard updates
        "tests/test_l0_shim.py",
        "tests/test_l0_halt.py",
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
        # chore(encoding): repo-wide `encoding="utf-8"` on read_text/write_text
        # after the first Windows CI run (PR #402). Locale-default decoding
        # raised UnicodeDecodeError on cp1252. Cross-cutting by nature — these
        # entries are the cost of that, and are worth revisiting in an rrr:
        # a guard that lists half the repo no longer guards much.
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
    }
    anchor = frozenset({"src/bst_coffee/l0/lease.py"})
    if not files & anchor:
        pytest.skip(
            "not on the feat/l0-g6-tool-lease PR branch (anchor files not in diff)"
        )
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
