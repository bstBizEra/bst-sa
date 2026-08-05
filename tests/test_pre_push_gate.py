"""Tests for scripts/pre-push-gate.sh (issue #350 — W2/W3/W4 pre-push gate)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

# Windows: skip the whole module — these cover the POSIX-only layer
# recorded in README's Platform support table (bash scripts, the exec bit,
# and POSIX file modes). Not xfail: on Windows the behaviour under test does
# not exist to be tested.
pytestmark = pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX-only: bash scripts / exec bit / POSIX file modes",
)

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "scripts"
GATE = SCRIPTS / "pre-push-gate.sh"


def _run(
    env_extra: dict[str, str] | None = None,
    args: list[str] | None = None,
    tmp_path: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run the gate script with optional env overrides and CLI args."""
    env = {**os.environ, **(env_extra or {})}
    # Always inject a clean BST_GIT_DIR when tmp_path is given so W2 has no
    # rebase dirs; callers that want W2 to fire must create them explicitly.
    if tmp_path is not None and "BST_GIT_DIR" not in (env_extra or {}):
        env.setdefault("BST_GIT_DIR", str(tmp_path / ".git"))
    return subprocess.run(
        ["bash", str(GATE)] + (args or []),
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


def test_gate_is_executable() -> None:
    """pre-push-gate.sh must exist and have execute permission."""
    assert GATE.exists(), "pre-push-gate.sh not found"
    assert GATE.stat().st_mode & 0o111, "pre-push-gate.sh is not executable"


def test_meta_yaml_exists() -> None:
    """Rule-13 sidecar pre-push-gate.meta.yaml must exist."""
    assert (SCRIPTS / "pre-push-gate.meta.yaml").exists()


def test_w2_fails_on_rebase_merge_dir(tmp_path: Path) -> None:
    """W2: exit 1 and print FAIL when .git/rebase-merge/ is present."""
    fake_git = tmp_path / "fake_git"
    (fake_git / "rebase-merge").mkdir(parents=True)
    result = _run(
        env_extra={"BST_GIT_DIR": str(fake_git), "BST_STAGED_FILES": ""},
    )
    assert result.returncode == 1
    assert "W2" in result.stderr and "FAIL" in result.stderr


def test_w2_fails_on_rebase_apply_dir(tmp_path: Path) -> None:
    """W2: exit 1 when .git/rebase-apply/ is present (non-interactive rebase)."""
    fake_git = tmp_path / "fake_git"
    (fake_git / "rebase-apply").mkdir(parents=True)
    result = _run(
        env_extra={"BST_GIT_DIR": str(fake_git), "BST_STAGED_FILES": ""},
    )
    assert result.returncode == 1
    assert "W2" in result.stderr and "FAIL" in result.stderr


def test_w4_passes_when_both_staged(tmp_path: Path) -> None:
    """W4: exit 0 when memory.md and memory/INDEX.md are both staged."""
    result = _run(
        env_extra={"BST_STAGED_FILES": "memory.md\nmemory/INDEX.md"},
        tmp_path=tmp_path,
    )
    assert result.returncode == 0
    assert "W4" in result.stdout and "OK" in result.stdout


def test_w3_fails_on_non_clean_mergeable_state(tmp_path: Path) -> None:
    """W3: exit 1 when BST_MERGEABLE is not 'clean' and --pr is supplied."""
    result = _run(
        env_extra={"BST_STAGED_FILES": "", "BST_MERGEABLE": "dirty"},
        args=["--pr", "999"],
        tmp_path=tmp_path,
    )
    assert result.returncode == 1
    assert "W3" in result.stderr and "FAIL" in result.stderr


def test_w4_passes_when_the_index_is_current_but_unstaged(tmp_path: Path) -> None:
    """A memory.md edit outside the indexed sections must not be unpushable.

    "INDEX staged" was a proxy for "INDEX fresh". Editing the Status header or the
    promoted-rules ledger changes memory.md but not the index, so regenerating
    produced no diff, nothing could be staged, and the only way past the gate was
    --no-verify — which also disables W2 and W3. A gate that can only be obeyed by
    switching it off is worse than no gate.

    W4 now delegates to ``test_index_is_fresh``, which owns the staleness contract;
    the negative case is covered there rather than duplicated here.
    """
    result = _run(env_extra={"BST_STAGED_FILES": "memory.md"}, tmp_path=tmp_path)

    assert result.returncode == 0, f"stdout={result.stdout!r} stderr={result.stderr!r}"
    assert "W4" in result.stdout and "current" in result.stdout


# --- install-git-hooks.sh: arming the gate -------------------------------


REPO_ROOT = Path(__file__).resolve().parents[1]
INSTALLER = REPO_ROOT / "scripts" / "install-git-hooks.sh"


def _install(hooks_dir: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", str(INSTALLER), *args],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        env={**os.environ, "BST_HOOKS_DIR": str(hooks_dir)},
    )


def test_installer_writes_an_executable_pre_push_hook(tmp_path: Path) -> None:
    """The gate existed and was tested for weeks while .git/hooks stayed empty.

    A gate that is written but never armed enforces nothing, so the installer's
    only real job is that the hook lands and is runnable.
    """
    hooks = tmp_path / "hooks"
    result = _install(hooks)

    assert result.returncode == 0, result.stderr
    hook = hooks / "pre-push"
    assert hook.exists()
    assert os.access(hook, os.X_OK), "hook must be executable or git ignores it"
    assert "pre-push-gate.sh" in hook.read_text(encoding="utf-8")


def test_installing_twice_is_idempotent(tmp_path: Path) -> None:
    hooks = tmp_path / "hooks"
    assert _install(hooks).returncode == 0
    first = (hooks / "pre-push").read_text(encoding="utf-8")
    assert _install(hooks).returncode == 0
    assert (hooks / "pre-push").read_text(encoding="utf-8") == first


def test_installer_refuses_to_clobber_a_foreign_hook(tmp_path: Path) -> None:
    """An operator's own hook is left alone.

    Overwriting someone's pre-push hook to install a convenience is not a trade
    this script gets to make silently — the refusal is the feature.
    """
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    foreign = hooks / "pre-push"
    foreign.write_text("#!/bin/sh\necho mine\n", encoding="utf-8")

    result = _install(hooks)

    assert result.returncode == 1
    assert "REFUSED" in result.stderr
    assert foreign.read_text(encoding="utf-8") == "#!/bin/sh\necho mine\n"


def test_force_replaces_a_foreign_hook(tmp_path: Path) -> None:
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    (hooks / "pre-push").write_text("#!/bin/sh\necho mine\n", encoding="utf-8")

    assert _install(hooks, "--force").returncode == 0
    assert "pre-push-gate.sh" in (hooks / "pre-push").read_text(encoding="utf-8")


def test_uninstall_removes_only_our_hook(tmp_path: Path) -> None:
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    foreign = hooks / "pre-push"
    foreign.write_text("#!/bin/sh\necho mine\n", encoding="utf-8")

    assert _install(hooks, "--uninstall").returncode == 0
    assert foreign.exists(), "a hook we did not install must survive --uninstall"

    assert _install(hooks, "--force").returncode == 0
    assert _install(hooks, "--uninstall").returncode == 0
    assert not (hooks / "pre-push").exists()


def test_the_installed_hook_fails_the_push_when_the_gate_fails(
    tmp_path: Path,
) -> None:
    """A gate that warns and lets the push through is a log line, not a gate.

    Drives the real hook with a stale rebase state (W2) and asserts a non-zero
    exit, which is what git reads to abort the push.
    """
    hooks = tmp_path / "hooks"
    assert _install(hooks).returncode == 0
    fake_git = tmp_path / "fake-git"
    (fake_git / "rebase-merge").mkdir(parents=True)

    result = subprocess.run(
        ["bash", str(hooks / "pre-push")],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        env={**os.environ, "BST_GIT_DIR": str(fake_git)},
    )

    assert result.returncode != 0, (
        f"a failing gate must abort the push; got exit 0. stderr={result.stderr!r}"
    )


def test_the_installed_hook_reports_a_missing_gate_instead_of_dying(
    tmp_path: Path,
) -> None:
    """A clone predating the gate must not have every push blocked by a stack trace.

    The absence is reported on stderr and the push proceeds — loud, not silent,
    and not fatal.
    """
    hooks = tmp_path / "hooks"
    assert _install(hooks).returncode == 0
    empty_repo = tmp_path / "empty"
    empty_repo.mkdir()
    subprocess.run(["git", "init", "-q", "."], cwd=str(empty_repo), check=True)

    result = subprocess.run(
        ["bash", str(hooks / "pre-push")],
        capture_output=True,
        text=True,
        cwd=str(empty_repo),
    )

    assert result.returncode == 0
    assert "SKIPPED" in result.stderr


def test_no_unrelated_modifications() -> None:
    """Branch diff vs main only touches the pre-push-gate surface (#350).

    Anchor: scripts/pre-push-gate.sh (PR-unique; not in the 18 shared guard
    test files — satisfies AGENTS.md § Scope guard skip-anchor rule).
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
        # feat: #350 pre-push-gate — W2/W3/W4 gate script + tests + Rule-13 sidecar.
        "scripts/pre-push-gate.sh",
        "scripts/pre-push-gate.meta.yaml",
        "tests/test_pre_push_gate.py",
        # Scope guard whitelist update.
        "tests/test_contributors.py",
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
        "tests/test_banner_extension.py",
        "tests/test_cli.py",
        "tests/test_consolidate.py",
        "tests/test_csv_io.py",
        "tests/test_drive_cli.py",
        "tests/test_fx_cache.py",
        "tests/test_gh_shim.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_hook_wrapper.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_m6_adversarial.py",
        "tests/test_l0_monitor.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_log_emit.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_maw_status.py",
        "tests/test_maw_templates.py",
        "tests/test_one_pane_rule.py",
        "tests/test_p3_env_hardening.py",
        "tests/test_pipeline.py",
        "tests/test_pipeline_runner.py",
        "tests/test_quote_cli.py",
        "tests/test_refresh_manifests.py",
        "tests/test_refresh_role_tokens.py",
        "tests/test_release.py",
        "tests/test_report_cli.py",
        "tests/test_watcher_md.py",
        # guard-allowlist fixpoint: the guards' own files entered the diff
        "tests/test_maw_concurrency.py",
        "tests/test_maw_controller.py",
        "tests/test_maw_mailbox.py",
        "tests/test_memory_fts.py",
        "tests/test_memory_index.py",
        "tests/test_scope_guard_anchors.py",
        "tests/test_status_board.py",
        # fix(security): gitignore/token hygiene, M6 gate name, CLAUDE.md
        ".gitignore",
        "CLAUDE.md",
        "tests/test_maw_mission_schema.py",
        "docs/adr/README.md",
        "scripts/install-git-hooks.meta.yaml",
        "scripts/install-git-hooks.sh",
        "tests/test_adr_index.py",
        "memory.md",
        "scripts/check-memory-index.meta.yaml",
        "scripts/check-memory-index.py",
        "tests/test_self_description.py",
        "scripts/fix_mcp_gitea_tokens.meta.yaml",
        "scripts/fix_mcp_gitea_tokens.sh",
        "scripts/gen-memory-index.py",
        "scripts/refresh-gitea-mirror.meta.yaml",
        "scripts/refresh-gitea-mirror.sh",
        "scripts/win-hosts.sh",
        "scripts/win-ps.sh",
        "scripts/win-service.sh",
        "memory/INDEX.md",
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
        # W5 (#405): the gate gained a manifest-expiry countdown, so the checker
        # it calls and that checker's tests arrive with it. All three are new
        # files for the one warden — this is the warden's own diff, not scope
        # creep riding along on it. The sidecar is required by Rule 13a, which
        # test_script_retention.py above enforces for any tracked script.
        "scripts/check-manifest-expiry.py",
        "scripts/check-manifest-expiry.meta.yaml",
        "tests/test_manifest_expiry.py",
        # The #420 warden remediation, this guard's own slice. AGENTS.md:68's
        # amendment is corrected (core.sharedRepository does NOT cover
        # linked-worktree metadata, so the promoted sg bst-agent rule is
        # un-demoted); roadmap.html's two exact counts become floors after REV
        # found both false; test_guard_rationale.py loses two bypasses.
        "AGENTS.md",
        "roadmap.html",
        "tests/test_guard_rationale.py",
        # The v0.42.1 bump this branch carries. #429 is a one-PR task, so the
        # bump lands here rather than at rrr — and a bump is never one file:
        # pyproject drags CHANGELOG and uv.lock behind it, and uv.lock is
        # regenerated rather than edited (AGENTS.md:61's own worked example).
        "CHANGELOG.md",
        "uv.lock",
    }
    anchor = frozenset({"scripts/pre-push-gate.sh"})
    if not files & anchor:
        pytest.skip("not on the pre-push-gate branch (anchor file not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"


# ── W5 / W6: the two advisory wardens ───────────────────────────────────────────
# Both report a host condition the pusher cannot fix from inside the push, so
# neither may change the exit code. That property is the point of the design and
# is asserted directly below — a warden that quietly started blocking would send
# people to --no-verify, which disables W2, W3 and W4 as well.


@pytest.mark.parametrize(
    ("exit_code", "marker"),
    [
        ("0", "[OK]   W5"),
        ("10", "[WARN] W5"),
        ("11", "[WARN] W5"),
        ("12", "[SKIP] W5"),
        ("13", "[SKIP] W5"),  # keys dir unreadable — a malfunction, not "none here"
        ("99", "[SKIP] W5"),  # any unknown code is a fault, never a verdict
        # The codes below are NOT the checker's. 2 is what python3 returns for a
        # missing script and argparse for a bad flag; 1 is a bare exception.
        # While the checker used 0-3 these landed on "an L0 manifest has
        # EXPIRED" and sent the operator to re-sign a fence nothing had opened.
        # A malfunction must never be reported as a verdict.
        ("1", "[SKIP] W5"),
        ("2", "[SKIP] W5"),
        ("127", "[SKIP] W5"),
    ],
)
def test_w5_reports_every_expiry_state(exit_code: str, marker: str) -> None:
    """The checker's exit code is an interface; the gate must map all of it."""
    result = _run({"BST_MANIFEST_EXIT": exit_code})
    assert marker in result.stdout + result.stderr


@pytest.mark.parametrize(
    ("mode", "marker"),
    [
        ("group", "[OK]   W6"),
        ("0660", "[OK]   W6"),  # git also accepts an octal mode
        ("660", "[OK]   W6"),  # …with or without the leading zero
        ("", "[WARN] W6"),  # never set — the #413 state
        ("umask", "[WARN] W6"),  # git's explicit "not shared" value
        # Octal modes are checked digit by digit. These are legal git values
        # whose GROUP field carries no write bit — i.e. the #413 state spelled
        # differently. The first W6 matched [0-7][0-7][0-7]* and reported OK for
        # all three, green-lighting exactly what it exists to catch. A repo with
        # 0640 creates refs/heads/feat as drwxr-s---, which is the shape that
        # blocked a fenced seat at `git branch`.
        ("0640", "[WARN] W6"),
        ("0600", "[WARN] W6"),
        ("777junk", "[WARN] W6"),
        # 0620 gives the group write but NOT read, so git makes the directory
        # drwx-wS--- — the group cannot enter it and therefore cannot create a
        # ref. Testing the write bit alone called this OK, the same failure as
        # 0640. Creating a ref needs group rw, and git derives directory x from
        # the read bit.
        ("0620", "[WARN] W6"),
        # git's real vocabulary, matched the way git matches it. Only the
        # BOOLEANS are case-insensitive; the named modes go through strcmp. An
        # earlier fix lower-cased everything and pinned ("GROUP", OK) here —
        # wrong in the worst direction: git dies with "fatal: bad boolean config
        # value 'GROUP'", so the gate printed its healthiest verdict over a repo
        # where every git command fails. Verified one fresh repo per value
        # against git 2.34.1; all 22 now agree with git.
        ("GROUP", "[WARN] W6"),
        ("ALL", "[WARN] W6"),
        ("World", "[WARN] W6"),
        ("TRUE", "[OK]   W6"),  # booleans ARE case-insensitive
        ("yes", "[OK]   W6"),
        ("on", "[OK]   W6"),
        ("1", "[OK]   W6"),
        ("2", "[OK]   W6"),
        ("0", "[WARN] W6"),
        ("everybody", "[OK]   W6"),
        ("07777", "[OK]   W6"),
        ("off", "[WARN] W6"),
        # git REQUIRES the owner field to be rw and fatals on 0060. Checking
        # only the group bits called it healthy.
        ("0060", "[WARN] W6"),
    ],
)
def test_w6_reports_shared_repository_mode(mode: str, marker: str) -> None:
    """`umask` must warn: it is a real git value that means NOT shared.

    Treating any non-empty setting as fine would report OK on the one
    configuration that reintroduces #413 deliberately.
    """
    result = _run({"BST_SHARED_MODE": mode})
    assert marker in result.stdout + result.stderr


# --- W8: safe.directory must not disable the ownership fence (#429) ---
#
# The fence around agents/1-3 IS the "dubious ownership" refusal: the worktrees
# are owned by bst-agent, so a coach-shell git command inside one dies. One
# safe.directory line turns that off for one path.
#
# Measured 2026-08-04: ~/.gitconfig named agents/2, so seats 1 and 3 refused a
# vily git command and seat 2 accepted it — all three owned by bst-agent, and
# nothing anywhere reported the difference.


@pytest.mark.parametrize(
    ("safe_dirs", "marker"),
    [
        # Clean: entries for OTHER repos are none of this gate's business.
        ("", "[OK]   W8"),
        ("/mnt/c/laragon/www/bstAH", "[OK]   W8"),
        ("/opt/other-repo\n/srv/thing", "[OK]   W8"),
        # The repo root itself, and any path under it.
        ("{root}", "[WARN] W8"),
        ("{root}/agents/2", "[WARN] W8"),
        ("{root}/agents/1/.wt-x", "[WARN] W8"),
        # `*` disables ownership checking everywhere, which is strictly worse
        # than naming this repo, so it must not slip through a path-prefix test.
        ("*", "[WARN] W8"),
        # A path that merely SHARES A PREFIX is not inside the repo.
        # "<root>-legacy".startswith("<root>") is True, and a naive
        # prefix check would warn about an unrelated repo — noise that trains
        # people to ignore the line.
        ("{root}-legacy", "[OK]   W8"),
        # Mixed: one bad entry among good ones must still fire.
        ("/opt/other\n{root}/agents/2\n/srv/x", "[WARN] W8"),
    ],
)
def test_w8_reports_safe_directory_entries_inside_the_repo(
    safe_dirs: str, marker: str
) -> None:
    """Entries inside the repo warn; entries elsewhere, and near-misses, do not.

    `{root}` is substituted with the ACTUAL repo root. Hardcoding /opt/bst-sa
    passed locally and failed in CI, where the checkout lives under
    /home/runner/work — the test was asserting about this machine rather than
    about the gate. CI is the only place the two paths differ, so it was the
    only thing that could catch it.
    """
    resolved = safe_dirs.replace("{root}", str(REPO_ROOT)).replace("\\n", "\n")
    result = _run({"BST_SAFE_DIRS": resolved})
    assert marker in result.stdout + result.stderr, (
        f"safe.directory={resolved!r} expected {marker}"
    )


def test_w8_never_blocks_the_push() -> None:
    """Advisory, like W5 and W6.

    Only the operator can edit ~/.gitconfig, so failing here would block an
    agent on something it cannot fix and teach --no-verify — which switches off
    W2, W3 and W4 as well. A gate that can only be obeyed by being disabled is
    worse than no gate.
    """
    result = _run({"BST_SAFE_DIRS": f"{REPO_ROOT}/agents/2", "BST_MANIFEST_EXIT": "0"})
    assert "[WARN] W8" in result.stderr
    assert result.returncode == 0


@pytest.mark.parametrize(
    "env",
    [
        {"BST_MANIFEST_EXIT": "11"},  # a manifest has expired
        {"BST_SHARED_MODE": ""},  # sharedRepository unset
        {"BST_MANIFEST_EXIT": "11", "BST_SHARED_MODE": ""},  # both at once
    ],
)
def test_the_advisory_wardens_never_change_the_exit_code(env: dict[str, str]) -> None:
    """Advisory means advisory — verified, not just written in a comment."""
    assert _run(env).returncode == 0
