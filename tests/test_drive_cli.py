"""Tests for ``bst-maw-drive`` — the supervised-per-cycle CLI (OS-2 #234).

These are mapping-only: the real :func:`drive` is injected as a fake returning a
fixed :class:`DriveResult`, so the halt-line + exit-code table is asserted with no
live ``gh`` / tmux and no model-A operator-identity pre-flight (model B — the
coach drives legitimately as the BizEraERP delegate).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from bst_coffee.maw import drive_cli
from bst_coffee.maw.controller import Action
from bst_coffee.maw.orchestrator import RETRY_ATTEMPTS, DriveResult


def _fake_drive(result: DriveResult):
    """A ``drive_fn`` stand-in that records its kwargs and returns ``result``."""
    captured: dict = {}

    def run(issue, **kwargs):
        captured["issue"] = issue
        captured.update(kwargs)
        return result

    run.captured = captured  # type: ignore[attr-defined]
    return run


def _run(result: DriveResult, issue: str = "234"):
    """Invoke ``main`` with an injected drive_fn; return (exit_code, drive_fn)."""
    run = _fake_drive(result)
    code = drive_cli.main([issue], reader=object(), dispatcher=object(), drive_fn=run)
    return code, run


def test_await_approval_halts_exit_zero(capsys: pytest.CaptureFixture[str]) -> None:
    """await_approval → the +1 prompt + exit 0 (a clean human gate, not an error)."""
    code, _ = _run(DriveResult([Action("await_approval")], "await_approval", None))
    out = capsys.readouterr().out
    assert code == 0
    assert "HALTED: await_approval" in out
    assert "+1 on #234" in out


def test_await_merge_halts_exit_zero(capsys: pytest.CaptureFixture[str]) -> None:
    """await_merge → the merge prompt naming the PR + exit 0."""
    code, _ = _run(DriveResult([Action("await_merge")], "await_merge", 99))
    out = capsys.readouterr().out
    assert code == 0
    assert "HALTED: await_merge — merge PR #99" in out


def test_done_exit_zero(capsys: pytest.CaptureFixture[str]) -> None:
    """done → the terminal DONE line + exit 0."""
    code, _ = _run(DriveResult([Action("done")], "done", None))
    out = capsys.readouterr().out
    assert code == 0
    assert "DONE: #234" in out


def test_network_halts_nonzero(capsys: pytest.CaptureFixture[str]) -> None:
    """network → a re-runnable failure naming the retry count + non-zero exit."""
    code, _ = _run(DriveResult([], "network", None))
    out = capsys.readouterr().out
    assert code != 0
    assert "HALTED: network" in out
    assert f"after {RETRY_ATTEMPTS} retries" in out
    assert "safe to re-run" in out


def test_stalled_halts_nonzero_naming_kind(capsys: pytest.CaptureFixture[str]) -> None:
    """stalled → names the stuck routing kind (operator-push hint) + non-zero exit."""
    code, _ = _run(DriveResult([Action("route_build", agent=2)], "stalled", 77))
    out = capsys.readouterr().out
    assert code != 0
    assert "HALTED: stalled at route_build on #234" in out
    assert "operator-push" in out


def test_main_drives_real_arguments() -> None:
    """main wires the issue + injected reader/dispatcher into drive (dry_run off)."""
    run = _fake_drive(DriveResult([Action("done")], "done", None))
    reader, dispatcher = object(), object()
    drive_cli.main(["234"], reader=reader, dispatcher=dispatcher, drive_fn=run)
    captured = run.captured  # type: ignore[attr-defined]
    assert captured["issue"] == 234
    assert captured["reader"] is reader
    assert captured["dispatcher"] is dispatcher
    assert captured["dry_run"] is False
    assert captured["max_iterations"] >= 1


def test_usage_error_on_bad_args(capsys: pytest.CaptureFixture[str]) -> None:
    """A missing/non-numeric issue arg → usage on stderr + exit 2 (no drive run)."""
    ran = {"called": False}

    def run(issue, **kwargs):
        ran["called"] = True
        return DriveResult([], "done", None)

    for argv in ([], ["one", "two"], ["abc"]):
        code = drive_cli.main(argv, reader=object(), dispatcher=object(), drive_fn=run)
        assert code == 2, argv
    err = capsys.readouterr().err
    assert "usage: bst-maw-drive" in err
    assert ran["called"] is False


def test_no_operator_preflight_present() -> None:
    """Model B: the CLI source carries NO 'refuse if login==BizEraERP' pre-flight.

    OS-2 Phase A deliberately DROPS model-A credential separation — the coach is the
    legitimate BizEraERP delegate. This guards against a later accidental re-add of
    the model-A gate that would refuse the coach's own drive.
    """
    source = Path(drive_cli.__file__).read_text(encoding="utf-8")
    assert "refuse" not in source.lower()
    # No identity-equality gate on the operator login in the control flow.
    assert "== OPERATOR_LOGIN" not in source
    assert 'login == "BizEraERP"' not in source


def _done_drive():
    """An injected drive_fn that returns immediately (its dispatcher is never used)."""
    return _fake_drive(DriveResult([Action("done")], "done", None))


def test_default_dispatcher_uses_env_window(monkeypatch: pytest.MonkeyPatch) -> None:
    """The default transport targets ``BST_TMUX_WINDOW`` when set (#237 enabler).

    No dispatcher is injected, so ``main`` constructs the default — monkeypatched
    here to capture its kwargs (never touches real tmux). The fake ``drive_fn``
    ignores the dispatcher, so ``dispatch`` is never called: no live tmux/gh.
    """
    captured: dict = {}

    def fake_factory(**kwargs):
        captured.update(kwargs)
        return object()

    monkeypatch.setattr(drive_cli, "make_dispatcher", fake_factory)
    monkeypatch.setenv("BST_TMUX_WINDOW", "ai-bst-sa:0")
    code = drive_cli.main(["237"], reader=object(), drive_fn=_done_drive())
    assert code == 0
    assert captured["window"] == "ai-bst-sa:0"


def test_default_dispatcher_window_defaults_to_brain(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With ``BST_TMUX_WINDOW`` unset, the default window stays ``brain`` (no change)."""
    captured: dict = {}

    def fake_factory(**kwargs):
        captured.update(kwargs)
        return object()

    monkeypatch.setattr(drive_cli, "make_dispatcher", fake_factory)
    monkeypatch.delenv("BST_TMUX_WINDOW", raising=False)
    code = drive_cli.main(["237"], reader=object(), drive_fn=_done_drive())
    assert code == 0
    assert captured["window"] == "brain"


def test_injected_dispatcher_skips_window_construction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An injected dispatcher bypasses the factory entirely — env is irrelevant."""

    def boom(**kwargs):  # pragma: no cover - must never run
        raise AssertionError("dispatcher constructed despite an injected one")

    monkeypatch.setattr(drive_cli, "make_dispatcher", boom)
    monkeypatch.setenv("BST_TMUX_WINDOW", "ai-bst-sa:0")
    code = drive_cli.main(
        ["237"], reader=object(), dispatcher=object(), drive_fn=_done_drive()
    )
    assert code == 0


def test_no_unrelated_modifications() -> None:
    """Branch diff vs main only touches the OS-2 drive-hardening surface (#234/#237)."""
    repo_root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        ["git", "diff", "--name-only", "origin/main", "HEAD"],
        capture_output=True,
        text=True,
        cwd=str(repo_root),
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
        "docs/adr/README.md",
        # docs(adr): #309 ICO-differential default calibration — ADR-0003 doc-only.
        "docs/adr/0003-ico-differential-default.md",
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
        # feat/os2-drive-hardening-234 (#234): orchestrator hardening + bst-maw-drive.
        "src/bst_coffee/maw/orchestrator.py",
        "src/bst_coffee/maw/drive_cli.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_drive_cli.py",
        "knowledge/playbooks/self-driving-loop-operations.md",
        "pyproject.toml",
        "uv.lock",
        "CHANGELOG.md",
        # One-pass scope-guard updates across the firing guards (#234 block added).
        "tests/test_banner_extension.py",
        "tests/test_gh_shim.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_maw_controller.py",
        "tests/test_maw_mailbox.py",
        "tests/test_maw_status.py",
        "tests/test_maw_templates.py",
        "tests/test_memory_index.py",
        "tests/test_one_pane_rule.py",
        "tests/test_pipeline_runner.py",
        # feat(coffee): #235 quote --out CSV line-item breakdown (#228 P2).
        "src/bst_coffee/cli.py",
        "tests/test_quote_cli.py",
        # feat(coffee): #229 DAP-bonded delivery mode (LDC Binh Duong).
        "src/bst_coffee/export_cost.py",
        "src/bst_coffee/config.py",
        "tests/test_export_cost.py",
        "tests/test_config.py",
        "docs/research/coffee-export-cost-model.md",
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
        # fix(token): #280 broker-token self-heal (refresh-if-stale on demand).
        "scripts/shim/broker-token",
        # feat(mem): #243 Phase-2.1 retrieval — factored parser + pure search core + CLI.
        "src/bst_coffee/memory/parse.py",
        "src/bst_coffee/memory/search.py",
        "src/bst_coffee/memory/cli.py",
        "tests/test_memory_search.py",
        "knowledge/playbooks/memory-architecture.md",
        # feat(ops): #341 P3 env hardening — respawn-agent.sh + probe-token.sh.
        "scripts/respawn-agent.sh",
        "scripts/probe-token.sh",
        "scripts/respawn-agent.meta.yaml",
        "scripts/probe-token.meta.yaml",
        "knowledge/playbooks/fenced-pane-operations.md",
        "knowledge/playbooks/multi-repo-governance.md",
        "tests/test_p3_env_hardening.py",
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
        # feat: native Windows support — platform launchers, the gate's
        # PowerShell counterpart, and the transport selection that reaches them.
        "scripts/respawn-agent.ps1",
        "scripts/respawn-agent.meta.yaml",
        ".mcp.json",
        "knowledge/playbooks/flowux-skill.md",
        "knowledge/playbooks/uxcss-skill.md",
        "scripts/bst-pre-tool-use.meta.yaml",
        "scripts/bst-pre-tool-use.ps1",
        "scripts/bst-pre-tool-use.sh",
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
        # #442 restores the three console scripts that 50f6e97 deleted along with
        # the fourth. This guard wakes because drive_cli.py is its own anchor and
        # that module gains an explicit `--help` branch: its argv parsing is
        # hand-rolled, so `--help` was falling through to the usage error and
        # exiting 2. __main__.py needed the same for bst-pipeline, and the
        # entry-point floor is where the deletion becomes visible at all.
        "src/bst_coffee/__main__.py",
        "tests/test_entry_points.py",
        # #444 stacks on that branch, which is why this guard sees both. The
        # release workflow ran its Test gate with no GH_TOKEN, so the suite
        # failed by design under GITHUB_ACTIONS and no tag could ever publish;
        # the new file asserts the token rule over every workflow found on disk
        # rather than over the one that happened to be broken.
        ".github/workflows/release.yml",
        "tests/test_workflow_contracts.py",
    }
    anchor = frozenset({"src/bst_coffee/maw/drive_cli.py"})
    if not files & anchor:
        pytest.skip(
            "not on the os2-drive-hardening PR branch (anchor files not in diff)"
        )
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
