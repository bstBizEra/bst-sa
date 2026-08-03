"""Tests for PaneGate serialization and drive_many (P7/ADR-0006 implementation)."""

from __future__ import annotations

import subprocess
import threading
import time
from pathlib import Path
from unittest.mock import patch

import pytest

from bst_coffee.maw.concurrency import PaneGate, drive_many
from bst_coffee.maw.orchestrator import DriveResult

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_pane_gate_serializes_concurrent_dispatches() -> None:
    """PaneGate prevents two threads from holding the gate simultaneously."""
    gate = PaneGate()
    log: list[str] = []
    _log_lock = threading.Lock()

    entered = threading.Event()
    release = threading.Event()

    def holder() -> None:
        with gate:
            with _log_lock:
                log.append("A-in")
            entered.set()
            release.wait(timeout=2.0)
            with _log_lock:
                log.append("A-out")

    def waiter() -> None:
        entered.wait(timeout=1.0)
        with gate, _log_lock:
            log.append("B-in")

    t1 = threading.Thread(target=holder, daemon=True)
    t2 = threading.Thread(target=waiter, daemon=True)
    t1.start()
    t2.start()

    entered.wait(timeout=1.0)
    time.sleep(0.05)  # let waiter block on acquire

    with _log_lock:
        snap = list(log)
    assert "B-in" not in snap, (
        f"gate did not serialize: B entered while A held gate; log={snap}"
    )

    release.set()
    t1.join(timeout=2.0)
    t2.join(timeout=2.0)

    assert "A-out" in log and "B-in" in log, f"threads did not complete: {log}"
    assert log.index("A-out") < log.index("B-in"), (
        f"B entered before A exited — gate failed to serialize: {log}"
    )


def test_drive_many_concurrent_execution() -> None:
    """drive_many calls drive() once per issue and collects all results."""
    seen: list[int] = []
    seen_lock = threading.Lock()

    def fake_drive(issue, *, reader, dispatcher, max_iterations, dry_run):
        with seen_lock:
            seen.append(issue)
        return DriveResult(actions=[], halt="done", pr=None)

    with patch("bst_coffee.maw.concurrency.drive", side_effect=fake_drive):
        results = drive_many(
            [1, 2],
            reader=object(),
            dispatcher=object(),
            max_iterations=5,
        )

    assert sorted(seen) == [1, 2]
    assert len(results) == 2
    assert all(r.halt == "done" for r in results)


def test_drive_many_failure_isolation() -> None:
    """A drive() exception returns halt='error'; sibling issues complete normally."""

    def fake_drive(issue, *, reader, dispatcher, max_iterations, dry_run):
        if issue == 99:
            raise RuntimeError("injected failure")
        return DriveResult(actions=[], halt="done", pr=None)

    with patch("bst_coffee.maw.concurrency.drive", side_effect=fake_drive):
        results = drive_many(
            [1, 99],
            reader=object(),
            dispatcher=object(),
            max_iterations=5,
        )

    assert len(results) == 2
    assert results[0].halt == "done"  # issue 1 succeeded
    assert results[1].halt == "error"  # issue 99 failed
    assert results[1].actions == []
    assert results[1].pr is None


def test_drive_many_dry_run_propagation() -> None:
    """dry_run kwarg is forwarded verbatim to every drive() call."""
    seen_dry: list[bool] = []

    def fake_drive(issue, *, reader, dispatcher, max_iterations, dry_run):
        seen_dry.append(dry_run)
        return DriveResult(actions=[], halt="done", pr=None)

    with patch("bst_coffee.maw.concurrency.drive", side_effect=fake_drive):
        drive_many(
            [7],
            reader=object(),
            dispatcher=object(),
            max_iterations=3,
            dry_run=False,
        )

    assert seen_dry == [False]


def test_drive_many_order_preserved() -> None:
    """Results are in input order even when issue-1 finishes last (event-coordinated).

    issue-1 is structurally blocked until issues 3 and 2 have both returned,
    proving that drive_many preserves input order regardless of completion order
    without relying on time.sleep.
    """
    release_1 = threading.Event()
    n_fast_done = 0
    _lock = threading.Lock()

    def fake_drive(issue, *, reader, dispatcher, max_iterations, dry_run):
        nonlocal n_fast_done
        if issue == 1:
            release_1.wait(timeout=2.0)
        else:
            with _lock:
                n_fast_done += 1
                if n_fast_done >= 2:  # both issues 3 and 2 done
                    release_1.set()
        return DriveResult(actions=[], halt=f"done-{issue}", pr=None)

    with patch("bst_coffee.maw.concurrency.drive", side_effect=fake_drive):
        results = drive_many(
            [3, 1, 2],
            reader=object(),
            dispatcher=object(),
            max_iterations=5,
        )

    assert [r.halt for r in results] == ["done-3", "done-1", "done-2"]


def test_drive_many_empty_issues() -> None:
    """Empty issues list returns [] without calling drive()."""
    with patch("bst_coffee.maw.concurrency.drive") as mock_drive:
        results = drive_many(
            [],
            reader=object(),
            dispatcher=object(),
            max_iterations=5,
        )

    assert results == []
    mock_drive.assert_not_called()


def test_no_unrelated_modifications() -> None:
    """Branch diff vs origin/main only touches the drive_many implementation surface."""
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
        # test(maw): #368 replace time-based ordering proof with event coordination.
        "tests/test_maw_concurrency.py",
        # chore(lint): #8 M-LINT-1 final PR — extend-exclude emptied, this file
        # reformatted + SIM117 fixed, CHANGELOG entry.
        "pyproject.toml",
        "CHANGELOG.md",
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
        "memory/INDEX.md",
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
    anchor = frozenset({"tests/test_maw_concurrency.py"})
    if not files & anchor:
        pytest.skip("not on the fix-368-order-test branch (anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
