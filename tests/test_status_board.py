"""Tests for the P4 bst-coffee status board subcommand (#337).

#443 added the second half. Until then this file imported three pure helpers and
never once executed `status`, so the shipped subcommand could point at
`BizEraERP/bst-coffee` — a repository that has never existed — and render every
404 as "(no open missions), RC=0" without a single test noticing. The board's
one job is to tell an operator what is true, and it reported "all clear" from a
position of total blindness.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from bst_coffee.cli import (
    DEFAULT_STATUS_REPO,
    _build_parser,
    _count_rrr_rows,
    _render_status_board,
    _status_ci_label,
    main,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_fetch_missions_empty() -> None:
    """No open missions → board shows sentinel, no crash."""
    board = _render_status_board(
        missions=[], prs=[], rrr_count=0, last_commit="abc1234"
    )
    assert "no open missions" in board
    assert "Status Board" in board


#: From `gh pr view 464 --json statusCheckRollup` on 2026-08-08, a PR whose
#: three checks were all green. Hand-writing the fixture is how #449 survived —
#: the old test asserted `{"state": "SUCCESS"}` and passed for months, while the
#: shape `gh` actually returns has no `state` key at all and rendered `CI ?` on
#: every pull request since this repo moved to GitHub Actions.
#:
#: The literal below is **generated from the captured JSON, not transcribed**,
#: because the first attempt at this fixture *was* transcribed and got two of
#: three entries wrong: the windows and lint job IDs were invented (both 404 on
#: `gh api actions/jobs/<id>`) and four timestamps were off by seconds. REV
#: caught it by resolving every URL. Behaviour was unaffected — the code reads
#: only `conclusion`, `status` and `state` — but a fixture whose header says
#: "captured" and whose body is typed is the same defect one layer out. All
#: three `/job/<id>` values here resolve and their names match.
_REAL_CHECK_RUNS_ALL_GREEN = [
    {
        "__typename": "CheckRun",
        "completedAt": "2026-08-08T02:33:12Z",
        "conclusion": "SUCCESS",
        "detailsUrl": "https://github.com/bstBizEra/bst-sa/actions/runs/31235178618/job/93046210415",
        "name": "pytest (ubuntu-latest)",
        "startedAt": "2026-08-08T02:32:13Z",
        "status": "COMPLETED",
    },
    {
        "__typename": "CheckRun",
        "completedAt": "2026-08-08T02:33:47Z",
        "conclusion": "SUCCESS",
        "detailsUrl": "https://github.com/bstBizEra/bst-sa/actions/runs/31235178618/job/93046210414",
        "name": "pytest (windows-latest)",
        "startedAt": "2026-08-08T02:32:14Z",
        "status": "COMPLETED",
    },
    {
        "__typename": "CheckRun",
        "completedAt": "2026-08-08T02:32:24Z",
        "conclusion": "SUCCESS",
        "detailsUrl": "https://github.com/bstBizEra/bst-sa/actions/runs/31235178618/job/93046210396",
        "name": "lint + format + types",
        "startedAt": "2026-08-08T02:32:12Z",
        "status": "COMPLETED",
    },
]

#: A `CheckRun` mid-flight: GitHub sets `conclusion` to null until the job ends,
#: so progress has to be read from `status`. Derived from the payload above by
#: the one transformation GitHub itself applies while a job is running.
_REAL_CHECK_RUN_IN_PROGRESS = {
    "__typename": "CheckRun",
    "completedAt": None,
    "conclusion": None,
    "detailsUrl": "https://github.com/bstBizEra/bst-sa/actions/runs/31235178618/job/93046210415",
    "name": "pytest (ubuntu-latest)",
    "startedAt": "2026-08-08T02:32:13Z",
    "status": "IN_PROGRESS",
}

#: The legacy commit-status type. No sample exists in this repo — nothing here
#: posts commit statuses — so the shape is GitHub's documented GraphQL
#: `StatusContext`, and that provenance is stated rather than implied. It is
#: kept because a rollup may legitimately contain both types at once.
_STATUS_CONTEXT_GREEN = {
    "__typename": "StatusContext",
    "context": "legacy/build",
    "state": "SUCCESS",
    "targetUrl": "https://example.invalid/build/1",
}


def test_ci_label_reads_a_real_check_run_conclusion() -> None:
    """The payload `gh` actually returns must render ✓, not ?.

    This is the regression. `_status_ci_label` read `state`; a `CheckRun` has
    `status` and `conclusion` and no `state`, so the set was `{""}`, no branch
    matched, and the function returned its fall-through `CI ?`.
    """
    assert _status_ci_label(_REAL_CHECK_RUNS_ALL_GREEN) == "CI ✓"


def test_ci_label_reports_in_progress_for_an_incomplete_check_run() -> None:
    """A running job has `conclusion: null` — progress lives in `status`."""
    assert _status_ci_label([_REAL_CHECK_RUN_IN_PROGRESS]) == "CI …"


def test_ci_label_reads_a_real_status_context_state() -> None:
    """The legacy type still works; widening must not drop it."""
    assert _status_ci_label([_STATUS_CONTEXT_GREEN]) == "CI ✓"
    assert _status_ci_label([{**_STATUS_CONTEXT_GREEN, "state": "FAILURE"}]) == "CI ✗"
    assert _status_ci_label([{**_STATUS_CONTEXT_GREEN, "state": "PENDING"}]) == "CI …"


def test_ci_label_handles_a_mixed_rollup() -> None:
    """Both types in one rollup, and one failure anywhere wins."""
    assert _status_ci_label([*_REAL_CHECK_RUNS_ALL_GREEN, _STATUS_CONTEXT_GREEN]) == (
        "CI ✓"
    )
    mixed_red = [
        *_REAL_CHECK_RUNS_ALL_GREEN,
        {**_STATUS_CONTEXT_GREEN, "state": "FAILURE"},
    ]
    assert _status_ci_label(mixed_red) == "CI ✗"
    mixed_running = [*_REAL_CHECK_RUNS_ALL_GREEN, _REAL_CHECK_RUN_IN_PROGRESS]
    assert _status_ci_label(mixed_running) == "CI …"


def test_ci_label_says_unknown_only_for_no_readable_checks() -> None:
    """`CI ?` means "nothing to report", never "passed but unparsed".

    A failed *read* and a genuinely empty rollup are both honest unknowns. What
    must never happen again is a green rollup reading as unknown, which the
    first test above pins from the other side.
    """
    assert _status_ci_label([]) == "CI ?"
    assert _status_ci_label([{"__typename": "SomethingNew"}]) == "CI ?"


def test_ci_label_treats_cancelled_and_timed_out_as_failure() -> None:
    """A cancelled job is not a pass. `conclusion` has more words than `state`."""
    for conclusion in ("CANCELLED", "TIMED_OUT", "STARTUP_FAILURE", "ERROR"):
        entry = {**_REAL_CHECK_RUNS_ALL_GREEN[0], "conclusion": conclusion}
        assert _status_ci_label([entry]) == "CI ✗", conclusion


def test_knowledge_health_counts_rows(tmp_path: Path) -> None:
    """_count_rrr_rows counts '| rrr-' prefix rows; missing file → -1."""
    idx = tmp_path / "INDEX.md"
    idx.write_text(
        "| rrr-foo | decision | blah |\n"
        "| rrr-bar | evidence | blah |\n"
        "| other   | decision | blah |\n",
        encoding="utf-8",
    )
    assert _count_rrr_rows(str(idx)) == 2
    assert _count_rrr_rows(str(tmp_path / "nonexistent.md")) == -1


def test_render_board_smoke() -> None:
    """Non-empty input renders a board with all expected section headers."""
    missions = [{"number": 1, "title": "ARCHI: design something"}]
    prs = [
        {
            "number": 10,
            "title": "feat: impl",
            "statusCheckRollup": [{"state": "SUCCESS"}],
            "reviewDecision": "APPROVED",
        }
    ]
    board = _render_status_board(
        missions=missions, prs=prs, rrr_count=5, last_commit="abc1234 feat"
    )
    assert "Status Board" in board
    assert "#   1" in board
    assert "CI ✓" in board
    assert "INDEX rrr rows: 5" in board
    assert "abc1234 feat" in board


# --------------------------------------------------------------------------
# #443 — the subcommand itself, driven through the real parser
# --------------------------------------------------------------------------


def _drive_status(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    argv: list[str] | None = None,
    *,
    api_rc: int = 0,
    api_out: str = "[]",
    pr_rc: int = 0,
    pr_out: str = "[]",
) -> tuple[int, str]:
    """Run `main(["status", …])` with all three shell-outs stubbed.

    `_run_status` does a local `import subprocess` and calls
    `subprocess.run(...)`, so the attribute is resolved on the module object at
    call time and patching it here reaches the real code path — no seam had to
    be added to the CLI to make it testable.
    """
    err = "gh: Not Found (HTTP 404)"

    def fake_run(cmd: list[str], *args: object, **kwargs: object) -> object:
        if cmd[:2] == ["gh", "api"]:
            return subprocess.CompletedProcess(
                cmd, api_rc, api_out, err if api_rc else ""
            )
        if cmd[:2] == ["gh", "pr"]:
            return subprocess.CompletedProcess(cmd, pr_rc, pr_out, err if pr_rc else "")
        if cmd[0] == "git":
            return subprocess.CompletedProcess(cmd, 0, "abc1234 stubbed commit\n", "")
        raise AssertionError(f"unexpected subprocess call: {cmd}")

    monkeypatch.setattr(subprocess, "run", fake_run)
    capsys.readouterr()  # discard anything a previous run in this test left
    rc = main(argv if argv is not None else ["status"])
    captured = capsys.readouterr()
    return rc, captured.out + captured.err


def test_status_runs_through_main(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """AC#3: `status` executes end-to-end via the real argument parser.

    The gap #443 names: `grep -o 'main(\\[[^]]*\\]' tests/*.py` listed report,
    quote, breakeven, --version and --help — never status. Importing the
    helpers exercised the rendering and left the wiring, the parser defaults and
    the exit code untested, which is where the bug actually lived.
    """
    rc, out = _drive_status(
        monkeypatch,
        capsys,
        api_out='[{"number": 7, "title": "ARCHI: plan something"}]',
        pr_out=(
            '[{"number": 12, "title": "fix: a thing", '
            '"statusCheckRollup": [{"state": "SUCCESS"}], '
            '"reviewDecision": "APPROVED"}]'
        ),
    )
    assert rc == 0
    assert "=== bstSA Status Board ===" in out
    assert "#   7  ARCHI: plan something" in out
    assert "#  12  CI ✓  APPROVED  fix: a thing" in out
    assert "UNREACHABLE" not in out
    assert "DEGRADED" not in out


def _pre_push_gate_slug() -> str:
    """The `BST_REPO` default from `scripts/pre-push-gate.sh`, parsed not retyped."""
    text = (REPO_ROOT / "scripts" / "pre-push-gate.sh").read_text(encoding="utf-8")
    match = re.search(r'^REPO="\$\{BST_REPO:-([^}"]+)\}"', text, re.M)
    assert match, "scripts/pre-push-gate.sh no longer declares a BST_REPO default"
    return match.group(1)


def _origin_slug() -> str | None:
    """`owner/repo` from `git remote get-url origin`, or None if unavailable."""
    result = subprocess.run(
        ["git", "remote", "get-url", "origin"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        check=False,
    )
    if result.returncode != 0:
        return None
    match = re.search(r"[:/]([^/:]+/[^/]+?)(?:\.git)?/?$", result.stdout.strip())
    return match.group(1) if match else None


def test_status_default_repo_matches_the_real_remote(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """AC#1 + AC#4: the shipped default names the repo the tooling targets.

    Pinned against the two declarations that already exist rather than a third
    copy of the string. `scripts/pre-push-gate.sh` is repo content and is
    deterministic wherever the suite runs; `git remote get-url origin` is the
    ground truth but is environment state, so it is checked when observable and
    skipped when there is no origin at all. A literal `"bstBizEra/bst-sa"`
    asserted here would have been a third place to go stale — the same shape as
    the bug.

    The default is read off the real parser, not off the constant: the constant
    being right while the `add_argument` call still passed the old literal is
    exactly the state this test has to be able to fail in.
    """
    args = _build_parser().parse_args(["status"])
    assert args.repo == _pre_push_gate_slug(), (
        f"`bst-coffee status` defaults to {args.repo!r} but "
        f"scripts/pre-push-gate.sh targets {_pre_push_gate_slug()!r}"
    )

    origin = _origin_slug()
    if origin is not None:
        assert args.repo == origin, (
            f"`bst-coffee status` defaults to {args.repo!r} but origin is {origin!r}"
        )

    # AC#1, second line: `--help` must describe the default it actually ships
    # with. The two were separate literals and one of them went stale.
    capsys.readouterr()
    with pytest.raises(SystemExit):
        main(["status", "--help"])
    help_text = capsys.readouterr().out
    assert f"default: {args.repo}" in help_text
    assert "BizEraERP/bst-coffee" not in help_text
    assert args.repo == DEFAULT_STATUS_REPO


def test_status_reports_an_unreachable_repo_rather_than_an_empty_board(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """AC#2: a `gh` failure and a quiet repo must not render the same board.

    This is the whole defect. Asserting only that the failure path "prints
    something" would pass even if it printed the healthy-empty board verbatim,
    so the two are rendered here and compared against each other directly.
    """
    fail_rc, fail_out = _drive_status(
        monkeypatch, capsys, ["status", "--repo", "nobody/nothing"], api_rc=1, pr_rc=1
    )
    empty_rc, empty_out = _drive_status(monkeypatch, capsys)

    assert "no open missions" not in fail_out
    assert "no open PRs" not in fail_out
    assert "UNREACHABLE" in fail_out
    assert "DEGRADED" in fail_out
    assert "nobody/nothing" in fail_out
    assert fail_rc != 0

    # The pair-wise property: unknown and empty are distinguishable states.
    assert fail_out != empty_out
    assert fail_rc != empty_rc


def test_status_renders_a_genuinely_empty_board_as_empty(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """AC#2, other side: a reachable repo with nothing open still reads as empty.

    Without this, "make the failure loud" could be satisfied by shouting on
    every run, which is the same loss of signal in the opposite direction.
    """
    rc, out = _drive_status(monkeypatch, capsys)
    assert rc == 0
    assert "(no open missions)" in out
    assert "(no open PRs)" in out
    assert "UNREACHABLE" not in out
    assert "DEGRADED" not in out


def test_no_unrelated_modifications() -> None:
    """Branch diff vs origin/main only touches the P4 status-board surface (#337)."""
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
        # feat(coffee): #337 P4 status board — bst-coffee status subcommand.
        "src/bst_coffee/cli.py",
        "tests/test_status_board.py",
        "memory/INDEX.md",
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
        "tests/test_contributors.py",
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
        "tests/test_pre_push_gate.py",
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
        # Stacked underneath #443, and therefore inside the cumulative diff that
        # `origin/main...HEAD` reports, but authored by neither this branch nor
        # this issue: #445 restored the three console scripts a wholesale
        # pyproject rewrite had deleted, and #446 gave release.yml's test gate
        # the token its tests require. Allowed here so the guard does not fail
        # on work it does not own; each is owned by the guard on its own branch.
        ".github/workflows/release.yml",
        "src/bst_coffee/__main__.py",
        "tests/test_entry_points.py",
        "tests/test_workflow_contracts.py",
        # #443's own version-bump tail. The patch bump to 0.44.2 rewrites the
        # project version recorded in the lockfile, and the self_description
        # marker tests require the same number to appear in the changelog
        # heading and in the two places roadmap.html prints it — so a bump that
        # touched pyproject alone would leave the suite red.
        "CHANGELOG.md",
        "roadmap.html",
        "uv.lock",
    }
    anchor = frozenset({"tests/test_status_board.py"})
    if not files & anchor:
        pytest.skip("not on the P4 status-board PR branch (anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
