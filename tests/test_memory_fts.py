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
    }
    anchor = frozenset({"tests/test_memory_fts.py"})
    if not files & anchor:
        pytest.skip("not on the M-TOK-1 PR branch (anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
