"""Tests for L0-G5 Audit Sink (issue #45).

Server bring-up uses ephemeral ports bound to ``127.0.0.1`` only.
"""

from __future__ import annotations

import json
import socket
import subprocess
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from bst_coffee.l0.sink_client import SinkClient, SinkUnavailableError
from bst_coffee.l0.sink_server import (
    SinkServerHandles,
    start_servers,
    verify_chain,
)

REPO_ROOT = Path(__file__).resolve().parent.parent

WRITE_TOKEN = "write-token-abc"
READ_TOKEN = "read-token-xyz"
HMAC_SECRET = b"shared-secret-bytes"


# --- Fixtures ---


def _free_port() -> int:
    """Ask the OS for a free port on localhost."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def log_path(tmp_path: Path) -> Path:
    return tmp_path / "audit.log"


@pytest.fixture
def servers(log_path: Path) -> Iterator[SinkServerHandles]:
    """Start a sink server pair on ephemeral ports; shutdown after test."""
    handles = start_servers(
        log_path=log_path,
        secret=HMAC_SECRET,
        write_token=WRITE_TOKEN,
        read_token=READ_TOKEN,
    )
    try:
        yield handles
    finally:
        handles.shutdown()


@pytest.fixture
def write_url(servers: SinkServerHandles) -> str:
    return f"http://127.0.0.1:{servers.write_port}"


@pytest.fixture
def read_url(servers: SinkServerHandles) -> str:
    return f"http://127.0.0.1:{servers.read_port}"


@pytest.fixture
def client(write_url: str) -> SinkClient:
    return SinkClient(
        base_url=write_url,
        hmac_secret=WRITE_TOKEN,
        agent_host_id="test-host",
        agent_process_pid=4242,
    )


# --- Helpers ---


def _post(
    *,
    url: str,
    route: str,
    body: dict[str, Any] | None,
    token: str | None,
    method: str = "POST",
) -> tuple[int, dict[str, Any]]:
    headers: dict[str, str] = {"Content-Type": "application/json"}
    if token is not None:
        headers["Authorization"] = "HMAC " + token
    data = json.dumps(body).encode("utf-8") if body is not None else b""
    req = urllib.request.Request(
        url=url + route, data=data, method=method, headers=headers
    )
    try:
        with urllib.request.urlopen(req, timeout=2) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            payload = json.loads(e.read() or b"{}")
        except json.JSONDecodeError:
            payload = {}
        return e.code, payload


# --- Negative-test matrix (10 plan tests) ---


def test_delete_rejected(write_url: str) -> None:
    """Criterion 1 / matrix #1: DELETE on the write port → 405."""
    status, _ = _post(
        url=write_url, route="/log/halt", body=None, token=WRITE_TOKEN, method="DELETE"
    )
    assert status == 405


def test_200_only_after_fsync(client: SinkClient, servers: SinkServerHandles) -> None:
    """Criterion 2 / matrix #2: 200 returns only after os.fsync() succeeded."""
    fsync_calls: list[int] = []

    def tracking_fsync(fd: int) -> None:
        fsync_calls.append(fd)

    servers.state._fsync = tracking_fsync
    ok = client.log_audit({"event_type": "tool_call_authorized", "tool": "test"})
    assert ok is True
    # fsync was called for this entry.
    assert len(fsync_calls) == 1


def test_503_on_fsync_failure(client: SinkClient, servers: SinkServerHandles) -> None:
    """Criterion 2 / matrix #3: fsync raises → 503; client log_audit returns False."""

    def failing_fsync(fd: int) -> None:
        raise OSError("simulated fsync failure")

    servers.state._fsync = failing_fsync
    ok = client.log_audit({"event_type": "tool_call_authorized", "tool": "test"})
    assert ok is False


def test_hmac_chain_integrity(
    client: SinkClient, servers: SinkServerHandles, log_path: Path
) -> None:
    """Criterion 3 / matrix #4: after N entries, verify_chain returns (True, None)."""
    for i in range(10):
        ok = client.log_audit({"event_type": "tool_call_authorized", "i": i})
        assert ok is True
    valid, idx = verify_chain(log_path=log_path, secret=HMAC_SECRET)
    assert valid is True
    assert idx is None
    # Confirm there are actually 10 entries.
    lines = [
        line
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(lines) == 10


def test_chain_break_detected(
    client: SinkClient, servers: SinkServerHandles, log_path: Path
) -> None:
    """Criterion 4 / matrix #5: tampering with entry 3 → verifier reports break at 3."""
    for i in range(5):
        client.log_audit({"event_type": "tool_call_authorized", "i": i})
    # Corrupt entry index 3 (0-based): rewrite its payload but keep its stored hmac.
    lines = log_path.read_text(encoding="utf-8").splitlines()
    entry = json.loads(lines[3])
    entry.setdefault("payload", {})["tampered"] = True
    lines[3] = json.dumps(entry)
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    valid, idx = verify_chain(log_path=log_path, secret=HMAC_SECRET)
    assert valid is False
    assert idx == 3


def test_unavailable_returns_false() -> None:
    """Criterion 5 / matrix #6: unreachable server → log_halt raises SinkUnavailableError."""
    # Bind a port and immediately close it so the URL is guaranteed dead.
    dead_port = _free_port()
    client = SinkClient(
        base_url=f"http://127.0.0.1:{dead_port}",
        hmac_secret=WRITE_TOKEN,
        agent_host_id="test-host",
        agent_process_pid=4242,
        timeout=1.0,
    )
    with pytest.raises(SinkUnavailableError):
        client.log_halt({"event_type": "halt_hard", "reason": "test"})


def test_wrong_token_rejected(write_url: str) -> None:
    """Criterion 8 / matrix #7: wrong HMAC bearer → 401."""
    status, body = _post(
        url=write_url,
        route="/log/audit",
        body={"event_type": "tool_call_authorized"},
        token="not-the-real-token",
    )
    assert status == 401
    assert body.get("error") == "unauthorized"


def test_missing_token_rejected(write_url: str) -> None:
    """Criterion 8 / matrix #8: no Authorization header → 401."""
    status, body = _post(
        url=write_url,
        route="/log/audit",
        body={"event_type": "tool_call_authorized"},
        token=None,
    )
    assert status == 401


def test_entries_identity_bound(
    client: SinkClient, servers: SinkServerHandles, log_path: Path
) -> None:
    """Criterion 6 / matrix #9: every entry includes agent_host_id + received_at."""
    ok = client.log_halt({"event_type": "halt_hard", "reason": "test"})
    assert ok is True
    line = log_path.read_text(encoding="utf-8").splitlines()[0]
    entry = json.loads(line)
    assert entry["agent_host_id"] == "test-host"
    assert entry["agent_process_pid"] == 4242
    assert entry["received_at"]
    assert entry["schema_version"] == "1"
    assert entry["stream"] == "halt"
    assert entry["entry_hmac"].startswith("sha256:")


def test_write_token_denied_on_read_port(read_url: str) -> None:
    """Criterion 7 / matrix #10: presenting the write token on the read port → 401."""
    status, body = _post(
        url=read_url, route="/audit", body=None, token=WRITE_TOKEN, method="GET"
    )
    assert status == 401
    assert body.get("error") == "write_token_on_read_port"


# --- Additional integration checks ---


def test_read_port_accepts_read_token(
    client: SinkClient, servers: SinkServerHandles, read_url: str
) -> None:
    """Round-trip: write via client → read via read-port with read token."""
    client.log_audit({"event_type": "tool_call_authorized", "tool": "test"})
    req = urllib.request.Request(
        url=read_url + "/audit",
        method="GET",
        headers={"Authorization": "HMAC " + READ_TOKEN},
    )
    with urllib.request.urlopen(req, timeout=2) as resp:
        assert resp.status == 200
        lines = [
            line for line in resp.read().decode("utf-8").splitlines() if line.strip()
        ]
    assert len(lines) >= 1
    first = json.loads(lines[0])
    assert first["event_type"] == "tool_call_authorized"


def test_record_event_dispatches_by_event_type(
    client: SinkClient, servers: SinkServerHandles, log_path: Path
) -> None:
    """record_event() routes halt_* event types to /log/halt and others to /log/audit."""
    client.record_event({"event_type": "halt_hard", "reason": "x"})
    client.record_event({"event_type": "tool_call_authorized", "tool": "t"})
    entries = [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    streams = [e["stream"] for e in entries]
    assert streams == ["halt", "audit"]


# --- Port allocation (#424) ---
#
# The read port used to default to ``bound_write_port + 1`` — a specific port
# nobody had reserved. On Windows, WinNAT reserves BLOCKS of the ephemeral
# range, so binding into an excluded block raises WinError 10013 rather than
# EADDRINUSE. It surfaced as a red `windows-latest` job on a docs-only PR.
#
# These assert on the port each server is ASKED for, not the port it ends up
# with. A bound-port assertion cannot express the property: the OS is free to
# hand out two adjacent ports, so `read != write + 1` would be a coin flip and
# would pass for the broken code most of the time.


def _requested_ports(monkeypatch: pytest.MonkeyPatch, **kwargs: Any) -> list[int]:
    """Ports handed to the server constructor, in construction order."""
    import bst_coffee.l0.sink_server as mod

    seen: list[int] = []
    real = mod._ThreadingServer

    class Recording(real):  # type: ignore[valid-type,misc]
        def __init__(self, address: tuple[str, int], handler: Any) -> None:
            seen.append(address[1])
            super().__init__(address, handler)

    monkeypatch.setattr(mod, "_ThreadingServer", Recording)
    handles = mod.start_servers(
        secret=HMAC_SECRET, write_token=WRITE_TOKEN, read_token=READ_TOKEN, **kwargs
    )
    try:
        return seen
    finally:
        handles.shutdown()


def test_read_port_is_allocated_not_derived(
    monkeypatch: pytest.MonkeyPatch, log_path: Path
) -> None:
    """Both ports are requested as 0, so the OS guarantees both."""
    assert _requested_ports(monkeypatch, log_path=log_path) == [0, 0]


def test_explicit_ports_are_honoured(
    monkeypatch: pytest.MonkeyPatch, log_path: Path
) -> None:
    """A caller that pins both numbers still gets exactly those."""
    write, read = _free_port(), _free_port()
    requested = _requested_ports(
        monkeypatch, log_path=log_path, write_port=write, read_port=read
    )
    assert requested == [write, read]


def test_explicit_write_port_does_not_derive_the_read_port(
    monkeypatch: pytest.MonkeyPatch, log_path: Path
) -> None:
    """Pinning the write port must NOT resurrect ``write_port + 1``.

    No caller in this repo passes either parameter, so keeping adjacency for
    the explicit case would preserve the hazard to serve nobody.
    """
    write = _free_port()
    requested = _requested_ports(monkeypatch, log_path=log_path, write_port=write)
    assert requested[0] == write
    assert requested[1] == 0, "read port was derived from the write port again"


def test_both_servers_bind_distinct_usable_ports(log_path: Path) -> None:
    """End-to-end: the handles report two real, different, reachable ports."""
    handles = start_servers(
        log_path=log_path,
        secret=HMAC_SECRET,
        write_token=WRITE_TOKEN,
        read_token=READ_TOKEN,
    )
    try:
        assert handles.write_port != handles.read_port
        assert handles.write_port > 0 and handles.read_port > 0
        request = urllib.request.Request(
            f"http://127.0.0.1:{handles.write_port}/health"
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            assert response.status == 200
    finally:
        handles.shutdown()


# --- Scope guard ---


def test_no_unrelated_modifications() -> None:
    """Diff vs origin/main touches only the L0-G5 deliverable files."""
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
        # G5 original deliverables
        "src/bst_coffee/l0/sink_server.py",
        "src/bst_coffee/l0/sink_client.py",
        "src/bst_coffee/l0/__init__.py",
        "tests/test_l0_sink.py",
        # G6 extensions (scope guard updated cumulatively)
        "src/bst_coffee/l0/lease.py",
        "src/bst_coffee/l0/monitor.py",
        "src/bst_coffee/l0/shim.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_monitor.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_shim.py",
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
    anchor = frozenset(
        {"src/bst_coffee/l0/sink_server.py", "src/bst_coffee/l0/sink_client.py"}
    )
    if not files & anchor:
        pytest.skip("not on the feat/l0-g5-sink PR branch (anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
