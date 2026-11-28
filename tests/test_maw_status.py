"""Tests for the read-only MAW status board — P4 (#169).

The board is a PURE status layer over the loop cores: :func:`summarize` reuses
``build_state`` + ``next_action`` (no new decision logic) and :func:`render_board`
is a deterministic pure function of its input. These tests cover the five plan
acceptance points — the state/seat mapping, the human-gate flag (``await_ci`` is
a machine wait and stays unflagged), board determinism, distinct gate marking,
and module purity. The thin CLI seam (``main``) reads live ``gh`` and is left
uncovered by design, like ``build_state``.
"""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path

import pytest

from bst_coffee.maw import IssueStatus, render_board, summarize
from bst_coffee.maw.status import render_rrr_advisory, rrr_coverage

REPO_ROOT = Path(__file__).resolve().parents[1]


def _author_for(body: str) -> dict:
    """The expected author for a marker body (#205 identity-gating, BL-2 ids).

    The reader's real output carries the REST author (login, numeric id, type),
    and `build_state` requires the marker to be authored by the expected
    identity. Infer it from the marker so these fixtures mirror production (an
    archi-authored plan, an operator-authored +1, a REV-authored verdict) and the
    signals still count.
    """
    if "<!-- agent: architect -->" in body:
        return {"login": "bst-sa-archi[bot]", "id": 293273031, "type": "Bot"}
    if "<!-- founder/operator approval -->" in body:
        return {"login": "bstBizEra", "id": 230689381, "type": "User"}
    if "<!-- agent: reviewer -->" in body:
        return {"login": "bst-sa-rev[bot]", "id": 293419281, "type": "Bot"}
    return {"login": "someone"}


def _raw(
    *,
    comments: list[str],
    number: int,
    title: str,
    state: str = "OPEN",
    pr: dict | None = None,
) -> dict:
    """Build a combined issue+PR ``gh`` JSON dict shaped like the reader's output."""
    return {
        "issue": {
            "number": number,
            "title": title,
            "state": state,
            "comments": [{"body": b, "author": _author_for(b)} for b in comments],
        },
        "pr": pr,
    }


def test_summarize_maps_state() -> None:
    """An approved plan with no PR yet maps to route_build at ENGIN's seat 2."""
    raw = _raw(
        number=169,
        title="maw status board",
        comments=["<!-- agent: architect -->", "<!-- founder/operator approval -->"],
        pr=None,
    )

    status = summarize(raw)

    assert isinstance(status, IssueStatus)
    assert status.issue == 169
    assert status.title == "maw status board"
    assert status.state == "building"
    assert status.next_kind == "route_build"
    assert status.next_seat == 2
    assert status.gate is False


def test_summarize_flags_gate() -> None:
    """A posted-but-unapproved plan is the await_approval human gate (gate=True).

    The machine wait ``await_ci`` (PR open, CI pending) must NOT be flagged — the
    board surfaces where a person is owed, not where CI is churning.
    """
    gated = summarize(
        _raw(number=170, title="needs a +1", comments=["<!-- agent: architect -->"])
    )
    assert gated.next_kind == "await_approval"
    assert gated.next_seat is None
    assert gated.gate is True
    assert gated.state == "plan-review"

    ci_wait = summarize(
        _raw(
            number=171,
            title="ci churning",
            comments=[
                "<!-- agent: architect -->",
                "<!-- founder/operator approval -->",
            ],
            pr={
                "number": 5,
                "state": "OPEN",
                "statusCheckRollup": [{"state": "PENDING"}],
            },
        )
    )
    assert ci_wait.next_kind == "await_ci"
    assert ci_wait.gate is False  # machine wait, not a human gate


def _statuses() -> list[IssueStatus]:
    return [
        summarize(
            _raw(number=170, title="needs a +1", comments=["<!-- agent: architect -->"])
        ),
        summarize(
            _raw(
                number=169,
                title="maw status board",
                comments=[
                    "<!-- agent: architect -->",
                    "<!-- founder/operator approval -->",
                ],
            )
        ),
    ]


def test_render_board_deterministic() -> None:
    """Same statuses in -> byte-identical board out (pure, input-ordered)."""
    statuses = _statuses()
    first = render_board(statuses)
    second = render_board(statuses)

    assert first == second
    # Input order is preserved (the gate row #170 precedes #169).
    assert first.index("#170") < first.index("#169")
    assert "legend:" in first
    # Header columns present.
    assert "ISSUE" in first and "STATE" in first and "NEXT" in first


def test_render_board_marks_gates() -> None:
    """A gate row carries the distinct ⚑ marker that a non-gate row never shows."""
    statuses = _statuses()  # #170 is a gate (await_approval), #169 is not (route_build)
    lines = render_board(statuses).splitlines()

    gate_row = next(line for line in lines if "#170" in line)
    nongate_row = next(line for line in lines if "#169" in line)

    assert "⚑" in gate_row
    assert "⚑" not in nongate_row


# --- #216: rrr-coverage advisory (pure core) -------------------------------
#
# A non-blocking advisory listing closed issues with NO rrr SECTION HEADER in
# memory.md. Header-anchored (`^## #NNN`, number-boundary-safe so #205 ≠ #2050),
# never matching prose mentions; makes no "deserves an rrr" judgment. Pure-core
# tests only — the bounded gh-issue-list window lives in the (uncovered) thin shell.


def test_rrr_coverage_present_not_listed() -> None:
    """An issue WITH an rrr section header is covered → not listed."""
    memory = (
        "## #205 / PR #206 — P6 identity-gated authority (2026-06-14)\n\nbody text\n"
    )
    assert rrr_coverage([205], memory) == []


def test_rrr_coverage_absent_listed() -> None:
    """An issue with NO header is missing → listed (input order preserved)."""
    memory = "## #205 / PR #206 — foo\n\nbody\n## #208 — bar\n"
    assert rrr_coverage([218, 205, 221], memory) == [218, 221]


def test_rrr_advisory_empty_is_blank() -> None:
    """No missing issues → empty string (no board noise)."""
    assert render_rrr_advisory([]) == ""


def test_rrr_coverage_header_not_prose() -> None:
    """A #NNN only in another entry's BODY/prose is NOT coverage; no false header match."""
    memory = (
        "## #205 / PR #206 — foo\n"
        "This entry references #218 in prose and lists - see #221 here.\n"
        "> blockquote mentioning #999\n"
    )
    # #205 has a header (covered); #218/#221/#999 appear only in prose → still missing.
    assert rrr_coverage([205, 218, 221, 999], memory) == [218, 221, 999]


def test_rrr_coverage_number_boundary() -> None:
    """#205 must NOT be matched by a `## #2050` header (non-digit boundary)."""
    memory = "## #2050 — a much later issue\n\nbody\n"
    assert rrr_coverage([205], memory) == [205]  # 205 not covered by 2050
    assert rrr_coverage([2050], memory) == []  # 2050 IS covered by its own header


def test_rrr_advisory_format() -> None:
    """The advisory is the exact one-line, human-triage, not-a-gate string."""
    assert render_rrr_advisory([218, 221]) == (
        "advisory: closed issues without an rrr (triage which deserve one): "
        "#218, #221 — informational, not a gate."
    )


def test_render_board_appends_advisory() -> None:
    """render_board appends the advisory below the legend only when non-empty.

    With no advisory (default) the board is byte-identical to before; with one, the
    plain board is a prefix and the advisory is the last line.
    """
    statuses = _statuses()
    plain = render_board(statuses)
    advisory = "advisory: closed issues without an rrr (triage which deserve one): #218 — informational, not a gate."
    withadv = render_board(statuses, rrr_advisory=advisory)

    assert "advisory:" not in plain
    assert withadv.startswith(plain)
    assert withadv.endswith(advisory + "\n")


def test_status_is_pure() -> None:
    """status.py imports no IO module (subprocess/network/file-write) at all.

    The pure layer (``summarize`` + ``render_board``) must do zero IO. The only
    impure seam, ``main``, reaches the live world solely via ``GitHubReader``
    imported *inside* the function — so the module never names an IO library and
    this AST scan stays clean.
    """
    forbidden = {
        "subprocess",
        "socket",
        "http",
        "urllib",
        "requests",
        "ftplib",
        "smtplib",
        "asyncio",
    }
    source = (REPO_ROOT / "src/bst_coffee/maw/status.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])

    assert not (imported & forbidden), (
        f"status.py imports IO modules: {imported & forbidden}"
    )


def test_no_unrelated_modifications() -> None:
    """Branch diff vs main only touches the P4 status-board surface (#169).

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
        # P4 maw status board (#169): pure status layer + read-only CLI.
        "src/bst_coffee/maw/status.py",
        "tests/test_maw_status.py",
        "src/bst_coffee/maw/__init__.py",
        "src/bst_coffee/maw/orchestrator.py",
        "src/bst_coffee/maw/controller.py",
        # fix/verify-step-uv-run-189 (#189) — Step-0 verify recipe uses `uv run python`.
        "src/bst_coffee/maw/templates.py",
        "pyproject.toml",
        "uv.lock",
        "CHANGELOG.md",
        # Sibling scope guards woken by the shared files above (one-pass rule).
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
    anchor = frozenset({"src/bst_coffee/maw/status.py"})
    if not files & anchor:
        pytest.skip("not on the P4 status-board PR branch (anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
