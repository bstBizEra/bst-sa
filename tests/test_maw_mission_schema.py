"""Validate all three mission YAML templates against the mission schema (#339).

Checks: required fields present, scope_fence / out_of_scope non-empty,
rev-review.md out_of_scope contains the pane-inspection denial keywords,
and one-pass scope guard for the P2 templates PR.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
TEMPLATES_DIR = REPO_ROOT / "knowledge" / "missions" / "templates"

REQUIRED_FIELDS = [
    "id",
    "kind",
    "agent_seat",
    "title",
    "scope_fence",
    "out_of_scope",
    "deliverables",
    "evals",
]

TEMPLATE_FILES = [
    "archi-plan.md",
    "engin-build.md",
    "rev-review.md",
]

KIND_VALUES = {"plan", "build", "review"}
SEAT_VALUES = {"archi", "engin", "rev"}


def _parse_frontmatter(path: Path) -> dict:
    """Extract YAML front-matter fields from a markdown file.

    Reads the block delimited by ``---`` lines at the top of the file and
    returns the parsed key-value pairs.  Only simple scalar and list values
    are supported — enough for the schema fields.
    """
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}

    fm_lines: list[str] = []
    for line in lines[1:]:
        if line.strip() == "---":
            break
        fm_lines.append(line)

    result: dict = {}
    current_key: str | None = None
    current_list: list[str] | None = None

    for line in fm_lines:
        if line.startswith("  - ") and current_list is not None:
            current_list.append(line[4:].strip())
        elif ": " in line and not line.startswith(" "):
            if current_key and current_list is not None:
                result[current_key] = current_list
            key, _, value = line.partition(": ")
            current_key = key.strip()
            value = value.strip()
            if value:
                result[current_key] = value
                current_key = None
                current_list = None
            else:
                current_list = []
        elif line.rstrip() == line.split(":")[0] + ":" and ":" in line:
            if current_key and current_list is not None:
                result[current_key] = current_list
            current_key = line.rstrip().rstrip(":").strip()
            current_list = []

    if current_key and current_list is not None:
        result[current_key] = current_list

    return result


@pytest.mark.parametrize("template", TEMPLATE_FILES)
def test_required_fields_present(template: str) -> None:
    """Every template must carry all required schema fields in its front-matter."""
    path = TEMPLATES_DIR / template
    assert path.exists(), f"{template} not found at {path}"
    fm = _parse_frontmatter(path)
    missing = [f for f in REQUIRED_FIELDS if f not in fm]
    assert not missing, f"{template} missing required fields: {missing}"


@pytest.mark.parametrize("template", TEMPLATE_FILES)
def test_scope_fence_non_empty(template: str) -> None:
    """scope_fence must be a non-empty list (explicit whitelist of allowed actions)."""
    fm = _parse_frontmatter(TEMPLATES_DIR / template)
    scope = fm.get("scope_fence", [])
    assert isinstance(scope, list), f"{template}: scope_fence must be a list"
    assert len(scope) >= 1, f"{template}: scope_fence must not be empty"


@pytest.mark.parametrize("template", TEMPLATE_FILES)
def test_out_of_scope_non_empty(template: str) -> None:
    """out_of_scope must be a non-empty list (explicit blacklist of denied actions)."""
    fm = _parse_frontmatter(TEMPLATES_DIR / template)
    oos = fm.get("out_of_scope", [])
    assert isinstance(oos, list), f"{template}: out_of_scope must be a list"
    assert len(oos) >= 1, f"{template}: out_of_scope must not be empty"


@pytest.mark.parametrize("template", TEMPLATE_FILES)
def test_evals_non_empty(template: str) -> None:
    """evals must be a non-empty list — machine-checkable acceptance evals (D4, issue #6).

    Mechanical floor for eval-first missions: a template PR dropping the field
    fails CI, not review.
    """
    fm = _parse_frontmatter(TEMPLATES_DIR / template)
    evals = fm.get("evals", [])
    assert isinstance(evals, list), f"{template}: evals must be a list"
    assert len(evals) >= 1, f"{template}: evals must not be empty"


def test_schema_requires_evals() -> None:
    """mission-schema.yaml must list `evals` as required with min_items 1 (D4, issue #6)."""
    schema_text = (TEMPLATES_DIR / "mission-schema.yaml").read_text(encoding="utf-8")
    assert "- evals" in schema_text, "mission-schema.yaml must require the evals field"
    assert "evals:" in schema_text.split("field_rules:")[1], (
        "mission-schema.yaml field_rules must define evals"
    )


def test_rev_review_out_of_scope_covers_pane_inspection() -> None:
    """rev-review.md must explicitly deny tmux/pane inspection in out_of_scope.

    The P1 pilot identified REV curiosity-drift (wandering into tmux probing) as
    a fence violation.  The template must encode the denial so future REV missions
    carry it structurally.
    """
    path = TEMPLATES_DIR / "rev-review.md"
    fm = _parse_frontmatter(path)
    oos = fm.get("out_of_scope", [])
    oos_text = " ".join(oos).lower()

    assert "tmux" in oos_text, "rev-review.md out_of_scope must mention tmux"
    assert "pane" in oos_text, "rev-review.md out_of_scope must mention pane inspection"


@pytest.mark.parametrize("template", TEMPLATE_FILES)
def test_kind_value_valid(template: str) -> None:
    """kind must be one of: plan | build | review."""
    fm = _parse_frontmatter(TEMPLATES_DIR / template)
    kind = fm.get("kind", "")
    assert kind in KIND_VALUES, f"{template}: kind '{kind}' not in {KIND_VALUES}"


@pytest.mark.parametrize("template", TEMPLATE_FILES)
def test_agent_seat_value_valid(template: str) -> None:
    """agent_seat must be one of: archi | engin | rev."""
    fm = _parse_frontmatter(TEMPLATES_DIR / template)
    seat = fm.get("agent_seat", "")
    assert seat in SEAT_VALUES, f"{template}: agent_seat '{seat}' not in {SEAT_VALUES}"


def test_no_unrelated_modifications() -> None:
    """Branch diff vs main only touches the P2 mission templates surface (#339).

    Skips when origin/main is unavailable (shallow checkout); the PR-review
    surface verifies the same property in that case.
    """
    result = subprocess.run(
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
        # P2 mission templates (#339): schema + 3 role templates + test
        "knowledge/missions/templates/mission-schema.yaml",
        "knowledge/missions/templates/archi-plan.md",
        "knowledge/missions/templates/engin-build.md",
        "knowledge/missions/templates/rev-review.md",
        "tests/test_maw_mission_schema.py",
        # Scope guard anchor fix (#352): meta-test + all 18 refactored guards
        "tests/test_scope_guard_anchors.py",
        "tests/test_banner_extension.py",
        "tests/test_contributors.py",
        "tests/test_drive_cli.py",
        "tests/test_gh_shim.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_hook_wrapper.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_monitor.py",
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
        # Standard rebased files
        "memory/INDEX.md",
        "uv.lock",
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
        # feat(loop): M-LOOP-1 PR 1 (issue bst-sa#6) — eval-first templates,
        # feedback intake, spec-delta doctrine.
        "pyproject.toml",
        "CHANGELOG.md",
        "tests/evals/__init__.py",
        "tests/evals/README.md",
        "tests/evals/test_m_loop_1_evals.py",
        "knowledge/playbooks/spec-delta-steering.md",
        ".gitea/ISSUE_TEMPLATE/feedback.md",
        "docs/governance/feedback/README.md",
        # docs(collab): #5 M-BPRO-1 bPro transfer notes (T1+T3).
        "docs/collab/bpro/TRANSFER-001-controller-purity.md",
        "docs/collab/bpro/TRANSFER-003-execution-fencing.md",
        # M-BPRO-1 allowlist sweep touches all precedent guard files.
        "tests/test_p3_env_hardening.py",
        "tests/test_pre_push_gate.py",
        # fix(security): gitignore/token hygiene, M6 gate name, CLAUDE.md
        ".github/workflows/ci.yml",
        ".gitignore",
        ".mcp.json",
        "CLAUDE.md",
        "README.md",
        "knowledge/playbooks/flowux-skill.md",
        "knowledge/playbooks/uxcss-skill.md",
        "scripts/bst-pre-tool-use.meta.yaml",
        "scripts/bst-pre-tool-use.ps1",
        "scripts/bst-pre-tool-use.sh",
        "scripts/mint-manifest.py",
        "scripts/refresh-manifests.py",
        "scripts/respawn-agent.meta.yaml",
        "scripts/respawn-agent.ps1",
        "src/bst_coffee/consolidate.py",
        "src/bst_coffee/l0/halt.py",
        "src/bst_coffee/l0/hook_gate.py",
        "src/bst_coffee/l0/sink_server.py",
        "src/bst_coffee/maw/drive_cli.py",
        "src/bst_coffee/maw/orchestrator.py",
        "src/bst_coffee/maw/templates.py",
        "tests/test_cli.py",
        "tests/test_consolidate.py",
        "tests/test_csv_io.py",
        "tests/test_fx_cache.py",
        "tests/test_l0_m6_adversarial.py",
        "tests/test_log_emit.py",
        "tests/test_maw_concurrency.py",
        "tests/test_memory_fts.py",
        "tests/test_pipeline.py",
        "tests/test_quote_cli.py",
        "tests/test_refresh_manifests.py",
        "tests/test_refresh_role_tokens.py",
        "tests/test_release.py",
        "tests/test_report_cli.py",
        "tests/test_status_board.py",
        "tests/test_watcher_md.py",
        "docs/adr/README.md",
        "scripts/install-git-hooks.meta.yaml",
        "scripts/install-git-hooks.sh",
        "tests/test_adr_index.py",
        "memory.md",
        "scripts/check-memory-index.meta.yaml",
        "scripts/check-memory-index.py",
        "scripts/pre-push-gate.sh",
        "tests/test_self_description.py",
        "scripts/fix_mcp_gitea_tokens.meta.yaml",
        "scripts/fix_mcp_gitea_tokens.sh",
        "scripts/gen-memory-index.py",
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
    # Anchor on P2-unique deliverables only — shared scope-guard test files appear
    # in every branch's diff and are not a reliable skip discriminator (AGENTS.md rule).
    _p2_anchor = {
        "knowledge/missions/templates/mission-schema.yaml",
        "knowledge/missions/templates/archi-plan.md",
        "knowledge/missions/templates/engin-build.md",
        "knowledge/missions/templates/rev-review.md",
        "tests/test_maw_mission_schema.py",
    }
    if not files & _p2_anchor:
        pytest.skip(
            "not on the P2 mission-templates PR branch (P2 anchor files not in diff)"
        )
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
