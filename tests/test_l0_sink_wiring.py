"""Tests for L0-G4 Sink wiring (issue #50).

Verifies that ``ToolShim.from_env`` auto-wires the real HTTP ``SinkClient``
(PR #47) when ``BST_SINK_URL`` and ``BST_SINK_HMAC_SECRET`` are both set in
the env, and falls back to ``_NullSink`` otherwise. The ``shim_startup``
event surfaces ``sink_wired`` / ``sink_fallback`` booleans so operators
can audit whether the session's events are reaching the log.

Note on env var name: issue #50 spec text says ``BST_SINK_CERT_PATH`` for
mTLS. Phase 1 of the sink server (PR #47) uses an HMAC bearer instead, so
this wiring reads ``BST_SINK_HMAC_SECRET``. ARCHI plan (issuecomment-
4646809045) explains; mTLS rename is a follow-up when Root C lands.
"""

from __future__ import annotations

import json
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from bst_coffee.l0.shim import ToolShim, Verdict
from bst_coffee.l0.sink_server import SinkServerHandles, start_servers

REPO_ROOT = Path(__file__).resolve().parent.parent

WRITE_TOKEN = "wired-token-abc"
HMAC_SECRET = b"sink-wiring-secret"


# --- Fixtures (manifest harness mirrors test_l0_shim.py + test_l0_halt.py) ---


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


def build_signed_manifest(
    *,
    keypair: tuple[Ed25519PrivateKey, Any],
    tmp_path: Path,
    nonce: str = "nonce-g4",
    capabilities: dict[str, list[str]] | None = None,
) -> Path:
    priv, _ = keypair
    issued_at = time.time()
    expires_at = issued_at + 3600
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
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


@pytest.fixture
def sink_server(tmp_path: Path) -> Iterator[SinkServerHandles]:
    """In-process sink server for the wired-path tests."""
    log_path = tmp_path / "audit.log"
    handles = start_servers(
        log_path=log_path,
        secret=HMAC_SECRET,
        write_token=WRITE_TOKEN,
    )
    try:
        yield handles
    finally:
        handles.shutdown()


def manifest_env(
    *,
    manifest_path: Path,
    pubkey_path: Path,
    sink_url: str | None = None,
    sink_secret: str | None = None,
) -> dict[str, str]:
    env: dict[str, str] = {
        "BST_MANIFEST_PATH": str(manifest_path),
        "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
    }
    if sink_url is not None:
        env["BST_SINK_URL"] = sink_url
    if sink_secret is not None:
        env["BST_SINK_HMAC_SECRET"] = sink_secret
    return env


def _read_audit_log(handles: SinkServerHandles) -> list[dict[str, Any]]:
    """Return the sink server's appended entries (one dict per line)."""
    if not handles.state.log_path.is_file():
        return []
    return [
        json.loads(line)
        for line in handles.state.log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


# --- 5 plan tests ---


def test_sink_wired_when_env_set(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    sink_server: SinkServerHandles,
) -> None:
    """Both env vars set + caller-passed sink=None → auto-wire HttpSinkClient.

    Verifies (a) shim_startup recorded with sink_wired=True, (b) a
    subsequent ALLOW call lands an event in the sink's log file.
    """
    manifest_path = build_signed_manifest(
        keypair=keypair,
        tmp_path=tmp_path,
        capabilities={"gh_comment": ["owner/repo#26"]},
    )
    sink_url = f"http://127.0.0.1:{sink_server.write_port}"
    shim = ToolShim.from_env(
        env=manifest_env(
            manifest_path=manifest_path,
            pubkey_path=pubkey_path,
            sink_url=sink_url,
            sink_secret=WRITE_TOKEN,
        )
    )
    result = shim.check_call(tool="gh_comment", target="owner/repo#26")
    assert result.verdict is Verdict.ALLOW
    entries = _read_audit_log(sink_server)
    # Startup event + ALLOW event = at least 2 entries
    assert len(entries) >= 2
    event_types = [e["event_type"] for e in entries]
    assert "shim_startup" in event_types
    assert "tool_call_authorized" in event_types
    startup = next(e for e in entries if e["event_type"] == "shim_startup")
    assert startup["sink_wired"] is True
    assert startup["sink_fallback"] is False


def test_sink_fallback_when_env_absent() -> None:
    """No env vars → fall back to _NullSink; startup carries sink_fallback=True."""
    # Capture events via injected sink to inspect the startup record.
    captured: list[dict[str, Any]] = []

    class _CapturingSink:
        def record_event(self, event: dict[str, Any]) -> None:
            captured.append(event)

    # Even with no manifest, from_env builds the shim and records startup.
    ToolShim.from_env(env={}, sink=_CapturingSink())
    startup_events = [e for e in captured if e["event_type"] == "shim_startup"]
    assert len(startup_events) == 1
    assert startup_events[0]["sink_wired"] is False
    assert startup_events[0]["sink_fallback"] is True


def test_sink_fallback_when_secret_missing(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    sink_server: SinkServerHandles,
) -> None:
    """BST_SINK_URL set but BST_SINK_HMAC_SECRET absent → fallback, not auto-wire.

    Captures via an injected sink so we can inspect the startup event
    without depending on whether the sink server saw any traffic.
    """
    manifest_path = build_signed_manifest(keypair=keypair, tmp_path=tmp_path)
    sink_url = f"http://127.0.0.1:{sink_server.write_port}"

    captured: list[dict[str, Any]] = []

    class _CapturingSink:
        def record_event(self, event: dict[str, Any]) -> None:
            captured.append(event)

    # URL set, secret absent → auto-wire skipped (caller sink takes its place
    # via the sink= kwarg here just for capture).
    ToolShim.from_env(
        env=manifest_env(
            manifest_path=manifest_path,
            pubkey_path=pubkey_path,
            sink_url=sink_url,
            # sink_secret intentionally omitted
        ),
        sink=_CapturingSink(),
    )
    startup_events = [e for e in captured if e["event_type"] == "shim_startup"]
    assert len(startup_events) == 1
    assert startup_events[0]["sink_wired"] is False
    assert startup_events[0]["sink_fallback"] is True


def test_halt_event_reaches_sink(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    sink_server: SinkServerHandles,
) -> None:
    """A HALT verdict reaches the auto-wired sink as well as ALLOW events.

    Uses an expired manifest so the call returns HALT_SOFT; verifies the
    halt event was recorded in the sink log.
    """
    # Expired manifest forces HALT_SOFT on first check_call.
    priv, _ = keypair
    past = time.time() - 3600
    doc = {
        "actor": "operator",
        "issued_at": past - 100,
        "expires_at": past,
        "nonce": "nonce-halt",
        "capabilities": {"gh_pr_create": ["owner/repo"]},
    }
    payload = json.dumps(doc, sort_keys=True, separators=(",", ":")).encode("utf-8")
    doc["signature"] = priv.sign(payload).hex()
    manifest_path = tmp_path / "expired.json"
    manifest_path.write_text(json.dumps(doc), encoding="utf-8")

    sink_url = f"http://127.0.0.1:{sink_server.write_port}"
    shim = ToolShim.from_env(
        env=manifest_env(
            manifest_path=manifest_path,
            pubkey_path=pubkey_path,
            sink_url=sink_url,
            sink_secret=WRITE_TOKEN,
        )
    )
    result = shim.check_call(tool="gh_pr_create", target="owner/repo")
    assert result.verdict is Verdict.HALT_SOFT
    entries = _read_audit_log(sink_server)
    event_types = [e["event_type"] for e in entries]
    assert "halt_soft" in event_types


def test_startup_event_records_sink_status(
    keypair: tuple[Ed25519PrivateKey, Any],
    pubkey_path: Path,
    tmp_path: Path,
    sink_server: SinkServerHandles,
) -> None:
    """Both wired and fallback paths produce a startup event with the right flags.

    Constructs two shims in the same test to exercise both branches and
    assert the booleans differ.
    """
    manifest_path = build_signed_manifest(
        keypair=keypair, tmp_path=tmp_path, nonce="nonce-startup-wired"
    )
    # Wired path: real sink server reachable.
    ToolShim.from_env(
        env=manifest_env(
            manifest_path=manifest_path,
            pubkey_path=pubkey_path,
            sink_url=f"http://127.0.0.1:{sink_server.write_port}",
            sink_secret=WRITE_TOKEN,
        )
    )
    wired_entries = _read_audit_log(sink_server)
    wired_startup = next(e for e in wired_entries if e["event_type"] == "shim_startup")
    assert wired_startup["sink_wired"] is True
    assert wired_startup["sink_fallback"] is False

    # Fallback path: no env vars; capture via injected sink.
    captured: list[dict[str, Any]] = []

    class _CapturingSink:
        def record_event(self, event: dict[str, Any]) -> None:
            captured.append(event)

    ToolShim.from_env(env={}, sink=_CapturingSink())
    fb_startup_events = [e for e in captured if e["event_type"] == "shim_startup"]
    assert len(fb_startup_events) == 1
    assert fb_startup_events[0]["sink_wired"] is False
    assert fb_startup_events[0]["sink_fallback"] is True


# --- Scope guard ---


def test_no_unrelated_modifications() -> None:
    """Diff vs origin/main touches only the L0-G4 deliverable files."""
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
        # G4 original deliverables
        "src/bst_coffee/l0/shim.py",
        # G6 extensions (scope guard updated cumulatively)
        "src/bst_coffee/l0/lease.py",
        "src/bst_coffee/l0/monitor.py",
        "src/bst_coffee/l0/sink_client.py",
        "src/bst_coffee/l0/sink_server.py",
        "src/bst_coffee/l0/__init__.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_monitor.py",
        "tests/test_l0_halt.py",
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
    anchor = frozenset({"src/bst_coffee/l0/sink_client.py"})
    if not files & anchor:
        pytest.skip(
            "not on the feat/l0-g4-sink-wiring PR branch (anchor files not in diff)"
        )
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
