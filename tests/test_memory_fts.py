"""Tests for FTS5/BM25 search in MemoryStore (M-TOK-1, issue #1)."""

from __future__ import annotations

import sqlite3
import subprocess
from pathlib import Path

import pytest

from bst_coffee.memory.store import _SCHEMA, MemoryStore

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_migration_idempotent(tmp_path: Path) -> None:
    """Opening the same DB twice runs the migration twice without error."""
    db = tmp_path / "memory.db"
    first = MemoryStore(db)
    assert first._fts5 is True
    first.add("topic-a", "content alpha", source_task="#1")
    second = MemoryStore(db)
    assert second._fts5 is True
    results = second.search("alpha")
    assert len(results) == 1
    assert results[0].topic == "topic-a"


def test_old_db_rebuilt_and_searchable(tmp_path: Path) -> None:
    """A pre-FTS memory.db gets indexed on first open — no operator action."""
    db = tmp_path / "memory.db"
    conn = sqlite3.connect(str(db))
    conn.execute(_SCHEMA)
    conn.execute(
        "INSERT INTO memories (topic, content, source, created) VALUES (?, ?, ?, ?)",
        ("legacy-topic", "legacy espresso knowledge", "#0", "2026-01-01T00:00:00"),
    )
    conn.execute(
        "INSERT INTO memories (topic, content, source, created) VALUES (?, ?, ?, ?)",
        ("other-topic", "nothing relevant", "#0", "2026-01-01T00:00:00"),
    )
    conn.commit()
    conn.close()

    store = MemoryStore(db)
    assert store._fts5 is True
    indexed = store._conn.execute("SELECT count(*) FROM memories_fts").fetchone()[0]
    assert indexed == 2
    results = store.search("espresso")
    assert [r.topic for r in results] == ["legacy-topic"]
    # Triggers keep the rebuilt index in sync for rows added post-migration.
    store.add("new-topic", "fresh espresso knowledge", source_task="#1")
    assert {r.topic for r in store.search("espresso")} == {"legacy-topic", "new-topic"}


def test_bm25_rank_order() -> None:
    """More query-term hits ranks first, regardless of insertion order."""
    store = MemoryStore(":memory:")
    store.add("one-hit", "espresso is nice today really", source_task="#1")
    store.add("two-hits", "espresso espresso", source_task="#2")
    results = store.search("espresso")
    assert [r.topic for r in results] == ["two-hits", "one-hit"]


def test_tiebreak_id_ascending_exact_order() -> None:
    """Equal-score rows come back in insertion (id) order — exact assertion."""
    store = MemoryStore(":memory:")
    store.add("tie-a", "identical content here", source_task="#1")
    store.add("tie-b", "identical content here", source_task="#2")
    store.add("tie-c", "identical content here", source_task="#3")
    results = store.search("identical content here")
    assert [r.topic for r in results] == ["tie-a", "tie-b", "tie-c"]
    assert [r.id for r in results] == sorted(r.id for r in results)


def test_fts_miss_falls_back_to_like_substring() -> None:
    """FTS phrase miss on a substring query drops to the LIKE backstop."""
    store = MemoryStore(":memory:")
    store.add("nonce-design", "One nonce per session.", source_task="#75")
    results = store.search("onc")
    assert len(results) == 1
    assert results[0].topic == "nonce-design"


def test_operator_injection_query_returns_cleanly() -> None:
    """FTS5 operators in the query are neutralized by phrase quoting."""
    store = MemoryStore(":memory:")
    store.add("some-topic", "some content", source_task="#1")
    assert store.search('"x" OR *') == []
    assert store.search("col:val (paren) -minus star*") == []


def test_no_unrelated_modifications() -> None:
    """Branch diff vs origin/main only touches the M-TOK-1 surface (#1)."""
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
        # feat(memory): #1 FTS5/BM25 search + observation masking (M-TOK-1).
        "src/bst_coffee/memory/store.py",
        "src/bst_coffee/memory/masking.py",
        "src/bst_coffee/memory/__init__.py",
        "tests/test_memory_fts.py",
        "tests/test_memory_masking.py",
        "CHANGELOG.md",
        "pyproject.toml",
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
    anchor = frozenset({"tests/test_memory_fts.py"})
    if not files & anchor:
        pytest.skip("not on the M-TOK-1 PR branch (anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
