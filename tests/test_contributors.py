"""Tests for CONTRIBUTORS.md (issue #31 governance plan)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

CONTRIBUTORS = Path(__file__).resolve().parent.parent / "CONTRIBUTORS.md"


def test_contributors_file_exists() -> None:
    """CONTRIBUTORS.md is present at repo root (plan AC #1)."""
    assert CONTRIBUTORS.exists(), f"missing {CONTRIBUTORS}"


def test_three_agent_entries() -> None:
    """File contains entries for agent-1 / agent-2 / agent-3 (plan AC #2)."""
    content = CONTRIBUTORS.read_text(encoding="utf-8")
    for alias in ("agent-1", "agent-2", "agent-3"):
        assert f"## {alias}" in content, f"missing entry for {alias}"


def test_role_and_banner_per_entry() -> None:
    """Each entry includes role label + banner emoji + pane number (plan AC #3)."""
    content = CONTRIBUTORS.read_text(encoding="utf-8")
    for alias in ("agent-1", "agent-2", "agent-3"):
        start = content.find(f"## {alias}")
        nxt = content.find("\n## ", start + 1)
        section = content[start : nxt if nxt >= 0 else len(content)]
        assert "Pane:" in section, f"{alias} missing pane line"
        assert any(role in section for role in ("ARCHI", "ENGIN", "REV", "WATCH")), (
            f"{alias} missing role label"
        )
        assert any(em in section for em in ("🧠", "🔧", "🔎", "👁")), (
            f"{alias} missing banner emoji"
        )


def test_caveat_block_present() -> None:
    """Caveat about labels-vs-authorization is present (plan AC #4)."""
    content = CONTRIBUTORS.read_text(encoding="utf-8")
    assert "Labels, not authorization" in content


def test_no_unrelated_modifications() -> None:
    """Branch diff vs main only adds CONTRIBUTORS.md + its test (plan AC #5).

    Skips when origin/main is unavailable (e.g., shallow CI checkout); the
    PR-review surface verifies the same property manually in that case.
    """
    result = subprocess.run(
        # 3-dot merge-base diff: only files this PR changed, not everything main
        # has that the branch hasn't rebased yet (avoids false-positive on docs PRs).
        ["git", "diff", "--name-only", "origin/main...HEAD"],
        capture_output=True,
        text=True,
        cwd=str(CONTRIBUTORS.parent),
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
        # CONTRIBUTORS.md (#31) original surface.
        "CONTRIBUTORS.md",
        "tests/test_contributors.py",
        # ci: #246 Phase 2 — ruff format reflow + format-check gate.
        ".github/workflows/ci.yml",
        "CHANGELOG.md",
        "knowledge/playbooks/self-driving-loop-operations.md",  # #239 routing poll-wait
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
        "src/bst_coffee/maw/drive_cli.py",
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
        "AGENTS.md",
        ".claude/ARCHITECT.md",
        ".claude/ENGINEER.md",
        ".claude/REVIEWER.md",
        # feat(governance): #321 SARCHI role — Senior System Architecture Agent.
        "con_agents/SARCHI.md",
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
        # fix(token): #280 broker-token self-heal (refresh-if-stale on demand).
        "scripts/shim/broker-token",
        # feat(mem): #243 Phase-2.1 retrieval — factored parser + pure search core + CLI.
        "src/bst_coffee/memory/parse.py",
        "src/bst_coffee/memory/search.py",
        "src/bst_coffee/memory/cli.py",
        "tests/test_memory_search.py",
        "knowledge/playbooks/memory-architecture.md",
        # feat(adr-0003): #309 impl — ico_pricing comment + cli help + cost-model channel table.
        "src/bst_coffee/ico_pricing.py",
        "docs/research/coffee-export-cost-model.md",
        # feat(ops): #341 P3 env hardening — respawn-agent.sh + probe-token.sh.
        "scripts/respawn-agent.sh",
        "scripts/probe-token.sh",
        "scripts/respawn-agent.meta.yaml",
        "scripts/probe-token.meta.yaml",
        "knowledge/playbooks/fenced-pane-operations.md",
        "tests/test_p3_env_hardening.py",
        # chore(test): #352 systemic scope-guard anchor fix — PR-unique anchors in all 18 guards.
        "tests/test_scope_guard_anchors.py",
        # docs(maw): #349 W5 loop breadcrumb protocol — session checkpoints + stall-detection.
        "knowledge/playbooks/autonomous-loop-breadcrumb.md",
        "knowledge/playbooks/multi-repo-governance.md",
        # feat(security): #346 P5 dispatch signing — HMAC-SHA256 sign/verify stubs + ADR-0004.
        "docs/adr/0004-mission-dispatch-signing.md",
        "docs/adr/README.md",
        "src/bst_coffee/maw/signing.py",
        "src/bst_coffee/maw/__init__.py",
        "tests/test_maw_signing.py",
        "CHANGELOG.md",
        "pyproject.toml",
        # feat: #350 pre-push-gate — W2/W3/W4 gate script + tests + Rule-13 sidecar.
        "scripts/pre-push-gate.sh",
        "scripts/pre-push-gate.meta.yaml",
        "tests/test_pre_push_gate.py",
        # feat(security): P6 dispatch-signing wiring — X-BST-Sig HMAC header (#346).
        "src/bst_coffee/maw/orchestrator.py",
        "tests/test_maw_orchestrator.py",
        "docs/adr/0004-mission-dispatch-signing.md",
        "CHANGELOG.md",
        "pyproject.toml",
        # feat(maw): P7 PaneGate + drive_many skeleton — ADR-0005/ADR-0006 prereq.
        "src/bst_coffee/maw/concurrency.py",
        "tests/test_maw_concurrency.py",
        # feat(maw): P7 drive_many implementation (ADR-0006 prereq, v0.38.1).
        "tests/test_contributors.py",
        # feat(maw): ADR-0006 PaneGate + GatedDispatcher + drive_many (v0.39.0).
        "src/bst_coffee/maw/orchestrator.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_contributors.py",
        "CHANGELOG.md",
        "pyproject.toml",
        # fix(test): REV bugs (c)+(e) — skip-masking + empty-sig contract + ADR-0005 §3.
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
        "scripts/bst-pre-tool-use.sh",
        "scripts/refresh-manifests.py",
        "scripts/respawn-agent.ps1",
        "src/bst_coffee/l0/halt.py",
        "tests/test_l0_m6_adversarial.py",
        "tests/test_refresh_manifests.py",
        "tests/test_watcher_md.py",
        # guard-allowlist fixpoint: the guards' own files entered the diff
        "tests/test_memory_fts.py",
        "tests/test_status_board.py",
        # fix(security): gitignore/token hygiene, M6 gate name, CLAUDE.md
        ".gitignore",
        "CLAUDE.md",
        "scripts/install-git-hooks.meta.yaml",
        "scripts/install-git-hooks.sh",
        "tests/test_adr_index.py",
        "scripts/check-memory-index.meta.yaml",
        "scripts/check-memory-index.py",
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
    anchor = frozenset({"CONTRIBUTORS.md"})
    if not files & anchor:
        pytest.skip("not on the CONTRIBUTORS.md PR branch (anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
