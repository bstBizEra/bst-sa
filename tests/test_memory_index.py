"""Tests for scripts/gen-memory-index.py — the bounded-cost memory index (#210).

Phase-1 task 2 of #207 (Option B, index-first). The asserted core
(``render_index`` / ``derive_row`` / ``sections_from_markdown`` and helpers) is
pure: deterministic, idempotent, no IO/network/clock. The freshness test is the
honesty drift-guard — it re-renders the index over the REAL ``memory.md`` and
asserts byte-equality with the committed ``memory/INDEX.md``, so any append that
forgets to regenerate fails CI with a copy-pasteable fix command.

The generator lives under ``scripts/`` with a hyphenated filename (not an
importable module name), so it is loaded from its path via importlib.
"""

from __future__ import annotations

import ast
import glob
import importlib.util
import inspect
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "gen-memory-index.py"


def _load_module():
    """Load the hyphen-named generator from its file path (no __main__ run)."""
    spec = importlib.util.spec_from_file_location("gen_memory_index", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


gen = _load_module()


def test_header_parsing_extracts_refs() -> None:
    """A header-only section derives name (kebab), the header as desc, and refs.

    ``#NNN`` / ``PR #MMM`` are regex-extracted into ``source_refs`` in order, and
    the link is a GitHub-accurate anchor into the source file.
    """
    text = "## #205 / PR #206 — Identity gating\n\nsome prose\n"
    sections = gen.sections_from_markdown(text, link_target="../memory.md")
    assert len(sections) == 1
    row = gen.derive_row(sections[0])

    assert row["name"] == "205-pr-206-identity-gating"
    assert row["type"] == "—"
    assert row["desc"] == "#205 / PR #206 — Identity gating"
    assert row["refs"] == ["#205", "PR#206"]
    assert row["link"] == "../memory.md#205--pr-206--identity-gating"


def test_frontmatter_overrides_header() -> None:
    """A section WITH ADR-0001 front-matter yields front-matter fields, not header-derived."""
    text = (
        "## #999 / PR #1000 — Plain header title\n"
        "---\n"
        "name: rrr-205-identity-gated-authority\n"
        'description: "Custom description from front-matter"\n'
        "metadata:\n"
        "  type: decision\n"
        "  source_refs:\n"
        '    - "#205"\n'
        '    - "PR#206"\n'
        "---\n"
        "\nprose body\n"
    )
    sections = gen.sections_from_markdown(text, link_target="../memory.md")
    row = gen.derive_row(sections[0])

    assert row["name"] == "rrr-205-identity-gated-authority"
    assert row["type"] == "decision"
    assert row["desc"] == "Custom description from front-matter"
    assert row["refs"] == ["#205", "PR#206"]
    # The link still anchors on the real header (front-matter does not move it).
    assert row["link"] == "../memory.md#999--pr-1000--plain-header-title"


def test_render_is_idempotent() -> None:
    """Rendering the same sections twice is byte-identical (a deterministic view)."""
    text = "## #1 — Alpha\n\nx\n\n## #2 — Beta\n\ny\n"
    sections = gen.sections_from_markdown(text, link_target="../memory.md")
    first = gen.render_index(sections)
    second = gen.render_index(sections)
    assert first == second
    # build_index is the full composition and must be idempotent too.
    assert gen.build_index(text) == gen.build_index(text)


@pytest.mark.self_description
def test_index_is_fresh() -> None:
    """The committed memory/INDEX.md equals a fresh render over the real memory.md.

    Mirrors the IO wrapper exactly (memory.md + any memory/rrr-*.md), so a stale
    index — an append that forgot to regenerate — fails here with the fix command.
    """
    memory_text = (REPO_ROOT / "memory.md").read_text(encoding="utf-8")
    rrr_files = [
        (Path(p).name, Path(p).read_text(encoding="utf-8"))
        for p in sorted(glob.glob(str(REPO_ROOT / "memory" / "rrr-*.md")))
    ]
    expected = gen.build_index(memory_text, rrr_files)
    committed = (REPO_ROOT / "memory" / "INDEX.md").read_text(encoding="utf-8")
    assert committed == expected, (
        "memory/INDEX.md is stale — regenerate with: "
        "uv run python scripts/gen-memory-index.py"
    )


def test_main_writes_to_the_root_it_is_given(tmp_path: Path) -> None:
    """The advertised arguments must actually select the target.

    The banner in every generated index reads
    ``gen-memory-index.py . memory.md``, and until 2026-08-03 both arguments were
    discarded — ``main`` derived every path from ``__file__``. Anything calling it
    with a different root got the *real* repository's index rewritten instead,
    silently. That is how a read-only freshness check nearly became a mutation:
    a first attempt at the W4 gate regenerated "into a scratch directory" and
    would have overwritten memory/INDEX.md on every pre-push.

    Documented arguments that are discarded are worse than no arguments, because
    they invite exactly that mistake.
    """
    root = tmp_path / "repo"
    (root / "memory").mkdir(parents=True)
    (root / "memory.md").write_text(
        "# memory\n\n## Status\n\nfixture\n", encoding="utf-8"
    )

    real_index = (REPO_ROOT / "memory" / "INDEX.md").read_text(encoding="utf-8")

    assert gen.main([str(root), str(root / "memory.md")]) == 0

    written = (root / "memory" / "INDEX.md").read_text(encoding="utf-8")
    assert written, "the index must be written under the given root"
    assert written == gen.build_index("# memory\n\n## Status\n\nfixture\n", [])
    assert (REPO_ROOT / "memory" / "INDEX.md").read_text(
        encoding="utf-8"
    ) == real_index, (
        "generating into another root must not touch this repository's index"
    )


@pytest.mark.self_description
def test_the_banner_command_is_cwd_independent() -> None:
    """The banner must not tell a reader to run the cwd-dependent form.

    It used to read ``gen-memory-index.py . memory.md``, which was harmless only
    because the arguments were discarded. Once they were honoured that same line
    became a footgun: run from ``scripts/`` it writes ``scripts/memory/INDEX.md``
    and leaves the real index stale — which is exactly what happened while
    verifying the fix.

    The bare form resolves from the script's own location and is correct from any
    directory. This test exists because the regression is silent: the wrong index
    still gets written, just somewhere nobody looks.
    """
    banner = gen.BANNER
    assert "gen-memory-index.py" in banner
    command = banner.split("gen-memory-index.py", 1)[1]
    leading = command.split("+", 1)[0].strip()
    assert not leading, (
        f"the banner passes {leading!r} to the generator, which makes the command "
        f"depend on the caller's cwd. Keep it argument-free."
    )


def test_main_reads_the_memory_file_it_is_given(tmp_path: Path) -> None:
    """The second argument selects the source, not just the destination."""
    root = tmp_path / "repo"
    (root / "memory").mkdir(parents=True)
    elsewhere = tmp_path / "other-memory.md"
    elsewhere.write_text("# memory\n\n## Elsewhere\n\nsourced\n", encoding="utf-8")

    assert gen.main([str(root), str(elsewhere)]) == 0

    written = (root / "memory" / "INDEX.md").read_text(encoding="utf-8")
    assert "elsewhere" in written.lower(), (
        f"index should derive from the given memory.md; got:\n{written}"
    )


def test_core_has_no_io() -> None:
    """Static guard: the module's top-level imports are pure (no IO modules).

    The only impure seam is ``main()``, which imports ``glob`` / ``pathlib``
    *inside* the function — so the module top level imports nothing but
    ``__future__`` and the **factored pure parser** ``bst_coffee.memory.parse``
    (#243; itself imports only ``re``). We also scan each pure function's source
    for IO/clock call tokens.
    """
    source = SCRIPT.read_text(encoding="utf-8")
    # Only module-level (col_offset == 0) imports count as the core's surface;
    # main()'s glob/pathlib imports are indented inside the function.
    tree = ast.parse(source)
    core_imports = {
        a.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import) and node.col_offset == 0
        for a in node.names
    }
    core_imports |= {
        node.module.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module and node.col_offset == 0
    }
    assert core_imports <= {"__future__", "re", "bst_coffee"}, (
        f"core imports IO: {sorted(core_imports)}"
    )

    forbidden = [
        "open(",
        "subprocess",
        "socket",
        "urllib",
        "requests",
        ".read_text",
        ".write_text",
        "glob.",
        "datetime",
        "time.",
        "Path(",
    ]
    pure_fns = [
        gen.extract_refs,
        gen.slug,
        gen.github_anchor,
        gen.parse_frontmatter,
        gen.derive_row,
        gen.sections_from_markdown,
        gen.render_index,
        gen.build_index,
    ]
    for fn in pure_fns:
        fn_src = inspect.getsource(fn)
        present = [tok for tok in forbidden if tok in fn_src]
        assert not present, f"{fn.__name__} must stay pure; found: {present}"


def test_no_unrelated_modifications() -> None:
    """Branch diff vs main only touches the memory-index surface (#210)."""
    import subprocess

    import pytest

    result = subprocess.run(
        # 3-dot merge-base diff: only files this PR changed (mirrors test_contributors fix).
        ["git", "diff", "--name-only", "origin/main...HEAD"],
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
        "docs/adr/README.md",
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
        # feat/memory-index-210 (#210): bounded-cost index + generator + sidecar + tests.
        "scripts/gen-memory-index.py",
        "scripts/gen-memory-index.meta.yaml",
        "memory/INDEX.md",
        "memory.md",
        "tests/test_memory_index.py",
        "pyproject.toml",
        "uv.lock",
        "CHANGELOG.md",
        # One-pass scope-guard updates across the firing guards.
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
        "tests/test_maw_orchestrator.py",
        "tests/test_maw_status.py",
        "tests/test_maw_templates.py",
        "tests/test_one_pane_rule.py",
        "tests/test_pipeline_runner.py",
        # docs(memory): #212 memory-architecture playbook (Phase 1 task 4 of #207).
        "knowledge/playbooks/memory-architecture.md",
        # feat(maw): #216 rrr-coverage advisory on the P4 status board.
        "src/bst_coffee/maw/status.py",
        "src/bst_coffee/maw/orchestrator.py",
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
        "knowledge/playbooks/fenced-pane-operations.md",
        "knowledge/playbooks/multi-repo-governance.md",
        # feat(ops): #341 P3 env hardening — respawn-agent.sh + probe-token.sh.
        "scripts/respawn-agent.sh",
        "scripts/probe-token.sh",
        "scripts/respawn-agent.meta.yaml",
        "scripts/probe-token.meta.yaml",
        "tests/test_p3_env_hardening.py",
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
    anchor = frozenset(
        {"scripts/gen-memory-index.py", "scripts/gen-memory-index.meta.yaml"}
    )
    if not files & anchor:
        pytest.skip("not on the memory-index PR branch (anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
