"""Meta-test: assert every test_no_unrelated_modifications scope guard uses a PR-unique anchor.

Rule (AGENTS.md line 62): the anchor set must contain only files unique to that PR's
deliverables — never files shared across branches (e.g., the scope-guard test files
themselves), because any branch that patches those shared files will trip a guard it doesn't own.

The guard list is DISCOVERED, not written down. It was a hardcoded 18 until #404;
by then 27 guards existed and the 9 added since were unchecked, four of them
anchored on their own file. A check that iterates over a list of the things it
was born knowing reports on a subset and reads as a clean bill of health.
"""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
TESTS_DIR = REPO_ROOT / "tests"


def _all_guard_files() -> list[str]:
    """Every guard in the tree, discovered — not a list written down once.

    This used to be a hardcoded set of the 18 guards that existed at #352, and
    the parametrize below iterated over that same set, so the check only ever
    looked at the guards it was born knowing. By 2026-08-05 there were **27**;
    the 9 added since were invisible, and 4 of them anchored on their own file —
    the exact violation, unseen. Discovering the list is the fix, and it is the
    same lesson as W6 matching `[0-7][0-7][0-7]*` and calling `0640` healthy: a
    check that encodes one instance of a rule instead of the rule.
    """
    found = []
    for path in sorted(TESTS_DIR.glob("test_*.py")):
        src = path.read_text(encoding="utf-8")
        if any(
            line.startswith("def test_no_unrelated_modifications")
            for line in src.splitlines()
        ):
            found.append(f"tests/{path.name}")
    return found


SHARED_GUARD_FILES = frozenset(_all_guard_files())


def _extract_anchor_from_source(src: str) -> set[str] | None:
    """Return the anchor frozenset literal contents from a scope guard source, or None."""
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef):
            continue
        if node.name != "test_no_unrelated_modifications":
            continue
        for stmt in ast.walk(node):
            if not isinstance(stmt, ast.Assign):
                continue
            for target in stmt.targets:
                if not (isinstance(target, ast.Name) and target.id == "anchor"):
                    continue
                val = stmt.value
                if not (
                    isinstance(val, ast.Call)
                    and isinstance(val.func, ast.Name)
                    and val.func.id == "frozenset"
                ):
                    continue
                if not val.args:
                    continue
                set_node = val.args[0]
                if not isinstance(set_node, ast.Set):
                    continue
                members: set[str] = set()
                for elt in set_node.elts:
                    if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                        members.add(elt.value)
                return members
    return None


@pytest.mark.parametrize("guard_file", sorted(SHARED_GUARD_FILES))
def test_anchor_does_not_use_shared_guard_files(guard_file: str) -> None:
    """A guard's anchor must not name another guard's file.

    Now parametrized over every discovered guard rather than a hardcoded 18.
    Guards that name THEMSELVES are handled by
    `test_anchor_does_not_use_repo_shared_files` below, which carries the frozen
    violation list — this one stays scoped to naming a *sibling*.
    """
    path = REPO_ROOT / guard_file
    assert path.exists(), f"{guard_file} not found"
    src = path.read_text(encoding="utf-8")
    anchor = _extract_anchor_from_source(src)
    if anchor is None:
        # Two guards use `_p2_anchor` / `p3_anchor` (from the #403 split). The
        # `anchor`-only parser cannot see them, which is one reason they went
        # unchecked; `_anchor_members` below reads every spelling.
        anchor = _anchor_members(src)
    assert anchor, (
        f"{guard_file}: no anchor set found in test_no_unrelated_modifications — "
        "a PR-unique anchor is required (AGENTS.md § Scope guard skip-anchor)."
    )
    bad = (anchor & SHARED_GUARD_FILES) - {guard_file}
    assert not bad, (
        f"{guard_file}: anchor references shared scope-guard files {sorted(bad)}. "
        "Use PR-unique files only (AGENTS.md § Scope guard skip-anchor)."
    )


# --- The blind spot in the check above (#404) ---
#
# `SHARED_GUARD_FILES` WAS a hardcoded list of the 18 guards that existed at
# #352, and the parametrize above iterated over that same list — so the check
# only ever looked at the guards it was born knowing. Measured 2026-08-05,
# before this file was changed:
#
#   27 guards existed; 18 were checked; **9 were invisible**
#   4 of those 9 anchored on THEIR OWN FILE — the exact violation, unseen
#   `AGENTS.md` (26 commits) and `memory.md` (80) were not in the forbidden set,
#     so anchoring on the two most-shared files in the repo passed cleanly
#
# Discovery fixes the first half. The forbidden set below fixes the second.
#
# The rule at AGENTS.md:62 says an anchor must contain "only files unique to that
# PR's deliverables — never files shared across branches". It gives the 18 guard
# files as an EXAMPLE; the check treated the example as the definition. That is
# the same shape as W6 matching `[0-7][0-7][0-7]*` and calling `0640` healthy:
# a check that encodes one instance of a rule rather than the rule.
#
# This does not fix the **9** violations that discovery then surfaced — #404 is
# open about whether enumeration is the right mechanism at all, and re-anchoring
# guards whose originating PR merged months ago is that decision, not a cleanup.
# What this does is **stop the count from growing**: each violation is frozen by
# name with a reason, and a 10th cannot be added.

#: Files every branch touches, so anchoring on one makes a guard fire for work it
#: does not own. Measured by commit count on `origin/main`, not guessed.
_REPO_SHARED_FILES = frozenset(
    {
        "AGENTS.md",
        "memory.md",
        "memory/INDEX.md",
        "pyproject.toml",
        "uv.lock",
        "CHANGELOG.md",
        "README.md",
        "roadmap.html",
    }
)

#: Anchor spellings in use. `anchor` is the convention; the other two are from
#: the #403 split and are invisible to an `anchor`-only parser — which is part of
#: why those guards went unchecked.
_ANCHOR_NAMES = ("anchor", "_p2_anchor", "p3_anchor")

#: Violations that exist today, frozen so they cannot grow. Each says why it is
#: here rather than fixed. Removing an entry is the fix; adding one needs #404's
#: decision first.
_KNOWN_ANCHOR_VIOLATIONS = {
    # Anchors on {AGENTS.md, memory.md}. Every rrr edits memory.md and every
    # release edits its Status line, so this 209-entry guard wakes on work that
    # has nothing to do with the one-pane rule. Tripped exactly that way on the
    # v0.42.0 bump (#432).
    "tests/test_one_pane_rule.py",
    # Anchors on AGENTS.md, so every governance/rule-promotion branch wakes a
    # 208-entry allowlist.
    "tests/test_banner_extension.py",
    # Self-anchored: the guard fires whenever its own file is edited, which is
    # exactly what happens when someone widens its allowlist. All four were added
    # after #352 and were never reached by the parametrize while it ran off a
    # hardcoded list.
    "tests/test_l0_m6_adversarial.py",
    "tests/test_maw_concurrency.py",
    "tests/test_memory_fts.py",
    "tests/test_status_board.py",
    # The #403 split added PR-unique files to these two anchors but LEFT the
    # shared one in, so the fix was partial. Their non-standard variable names
    # (`_p2_anchor`, `p3_anchor`) also made them invisible to the `anchor`-only
    # parser, which is how the partial fix went unnoticed.
    "tests/test_maw_mission_schema.py",
    "tests/test_p3_env_hardening.py",
    # The meta-test that enforces this rule anchors on exactly one file: itself.
    # Recorded rather than quietly fixed, because it is the clearest instance of
    # the pattern this session kept finding — a check written as the fix for the
    # defect it then contained.
    "tests/test_scope_guard_anchors.py",
}


def _anchor_members(src: str) -> set[str]:
    """Anchor contents under any of the spellings actually in use."""
    tree = ast.parse(src)
    members: set[str] = set()
    for node in ast.walk(tree):
        if not (isinstance(node, ast.FunctionDef) and node.name.startswith("test_")):
            continue
        for stmt in ast.walk(node):
            if not isinstance(stmt, ast.Assign):
                continue
            if not any(
                isinstance(t, ast.Name) and t.id in _ANCHOR_NAMES for t in stmt.targets
            ):
                continue
            for elt in ast.walk(stmt.value):
                if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                    members.add(elt.value)
    return members


def test_the_discovery_still_finds_the_guards() -> None:
    """A floor, so a broken discovery cannot silently check nothing.

    Every assertion in this file is parametrized over `_all_guard_files()`. If
    the detection string ever drifts, the parametrize collapses to zero cases
    and the whole file goes green while checking nothing — which is exactly the
    state the hardcoded list left 9 guards in.
    """
    found = _all_guard_files()
    assert len(found) >= 25, (
        f"only {len(found)} scope guards discovered (27 at the time of writing). "
        "The detection has narrowed and most guards are now unchecked."
    )


@pytest.mark.parametrize("guard_file", sorted(_all_guard_files()))
def test_anchor_does_not_use_repo_shared_files(guard_file: str) -> None:
    """No guard may anchor on a file every branch touches, or on itself."""
    src = (REPO_ROOT / guard_file).read_text(encoding="utf-8")
    anchor = _anchor_members(src)
    bad = (anchor & _REPO_SHARED_FILES) | (anchor & {guard_file})
    if guard_file in _KNOWN_ANCHOR_VIOLATIONS:
        assert bad, (
            f"{guard_file} is listed in _KNOWN_ANCHOR_VIOLATIONS but its anchor is "
            "now clean. Remove it from that set — a frozen list that outlives the "
            "problem is how an allowlist becomes decoration."
        )
        return
    assert not bad, (
        f"{guard_file}: anchor references {sorted(bad)}, which every branch "
        "touches, so this guard will fire for work it does not own "
        "(AGENTS.md § Scope guard skip-anchor). Use 2-4 files unique to this "
        "PR's deliverables."
    )


def test_no_unrelated_modifications() -> None:
    """Branch diff vs origin/main only touches the #352 scope-guard anchor fix surface."""
    result = subprocess.run(
        ["git", "diff", "origin/main...HEAD", "--name-only"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        check=False,
    )
    if result.returncode != 0:
        pytest.skip("git diff against origin/main unavailable")
    files = {line.strip() for line in result.stdout.splitlines() if line.strip()}
    expected = {
        # chore(test): #352 systemic scope-guard anchor fix — PR-unique anchors in all 18 guards.
        "tests/test_scope_guard_anchors.py",
        "tests/test_maw_mission_schema.py",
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
        "memory/INDEX.md",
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
        # M-BPRO-1 allowlist sweep touches all precedent guard files.
        "tests/test_p3_env_hardening.py",
        "tests/test_pre_push_gate.py",
        # chore(encoding): repo-wide `encoding="utf-8"` on read_text/write_text
        # after the first Windows CI run (PR #402). Locale-default decoding
        # raised UnicodeDecodeError on cp1252. Cross-cutting by nature — these
        # entries are the cost of that, and are worth revisiting in an rrr:
        # a guard that lists half the repo no longer guards much.
        ".github/workflows/ci.yml",
        ".mcp.json",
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
        "tests/test_l0_hook_wrapper.py",
        "tests/test_l0_m6_adversarial.py",
        "tests/test_l0_monitor.py",
        "tests/test_log_emit.py",
        "tests/test_pipeline.py",
        "tests/test_quote_cli.py",
        "tests/test_refresh_manifests.py",
        "tests/test_refresh_role_tokens.py",
        "tests/test_release.py",
        "tests/test_report_cli.py",
        "tests/test_watcher_md.py",
        # guard-allowlist fixpoint: the guards' own files entered the diff
        "tests/test_maw_concurrency.py",
        "tests/test_memory_fts.py",
        "tests/test_status_board.py",
        # fix(security): gitignore/token hygiene, M6 gate name, CLAUDE.md
        ".gitignore",
        "CLAUDE.md",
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
        "pyproject.toml",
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
    anchor = frozenset({"tests/test_scope_guard_anchors.py"})
    if not files & anchor:
        pytest.skip(
            "not on the scope-guard-anchors PR branch (anchor files not in diff)"
        )
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
