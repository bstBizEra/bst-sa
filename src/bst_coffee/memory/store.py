"""M1 memory store — SQLite-backed, no external dependencies."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path


@dataclass(frozen=True)
class MemoryRecord:
    id: int
    topic: str
    content: str
    source_task: str
    created_at: str


_SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    topic   TEXT NOT NULL,
    content TEXT NOT NULL,
    source  TEXT NOT NULL DEFAULT '',
    created TEXT NOT NULL
);
"""

# External-content FTS5 index, trigger-synced (M-TOK-1 plan, issue #1).
_FTS_SCHEMA = """
CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
    topic, content,
    content='memories', content_rowid='id'
);
CREATE TRIGGER IF NOT EXISTS memories_fts_ai AFTER INSERT ON memories BEGIN
    INSERT INTO memories_fts(rowid, topic, content)
    VALUES (new.id, new.topic, new.content);
END;
CREATE TRIGGER IF NOT EXISTS memories_fts_ad AFTER DELETE ON memories BEGIN
    INSERT INTO memories_fts(memories_fts, rowid, topic, content)
    VALUES ('delete', old.id, old.topic, old.content);
END;
CREATE TRIGGER IF NOT EXISTS memories_fts_au AFTER UPDATE ON memories BEGIN
    INSERT INTO memories_fts(memories_fts, rowid, topic, content)
    VALUES ('delete', old.id, old.topic, old.content);
    INSERT INTO memories_fts(rowid, topic, content)
    VALUES (new.id, new.topic, new.content);
END;
"""


class MemoryStore:
    def __init__(self, db_path: Path | str = ":memory:") -> None:
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.execute(_SCHEMA)
        self._fts5 = self._migrate_fts()
        self._conn.commit()

    def _migrate_fts(self) -> bool:
        """Create the FTS5 index if absent; backfill pre-FTS databases.

        Idempotent (probes sqlite_master). False on FTS5-less builds.
        """
        exists = self._conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'memories_fts'"
        ).fetchone()
        if exists is not None:
            return True
        try:
            self._conn.executescript(_FTS_SCHEMA)
            self._conn.execute(
                "INSERT INTO memories_fts(memories_fts) VALUES('rebuild')"
            )
        except sqlite3.OperationalError:
            return False
        return True

    def add(self, topic: str, content: str, source_task: str = "") -> MemoryRecord:
        now = datetime.now(UTC).isoformat()
        cur = self._conn.execute(
            "INSERT INTO memories (topic, content, source, created) VALUES (?, ?, ?, ?)",
            (topic, content, source_task, now),
        )
        self._conn.commit()
        return MemoryRecord(
            id=cur.lastrowid,
            topic=topic,
            content=content,
            source_task=source_task,
            created_at=now,
        )

    def get(self, topic: str) -> MemoryRecord | None:
        row = self._conn.execute(
            "SELECT id, topic, content, source, created FROM memories WHERE topic = ? LIMIT 1",
            (topic,),
        ).fetchone()
        if row is None:
            return None
        return MemoryRecord(
            id=row[0],
            topic=row[1],
            content=row[2],
            source_task=row[3],
            created_at=row[4],
        )

    def search(self, query: str) -> list[MemoryRecord]:
        """BM25-ranked FTS5 search with the legacy LIKE path as backstop.

        Fallback ladder: no FTS5 -> LIKE; FTS returns 0 rows -> LIKE (keeps
        recall a strict superset of the pre-FTS substring behaviour).
        Tie-break is id ASC so equal-score results are byte-deterministic.
        """
        if self._fts5:
            # Single quoted phrase: injection-safe against FTS5 operators.
            phrase = '"' + query.replace('"', '""') + '"'
            try:
                rows = self._conn.execute(
                    "SELECT m.id, m.topic, m.content, m.source, m.created"
                    " FROM memories_fts JOIN memories m ON m.id = memories_fts.rowid"
                    " WHERE memories_fts MATCH ?"
                    " ORDER BY bm25(memories_fts) ASC, m.id ASC",
                    (phrase,),
                ).fetchall()
            except sqlite3.OperationalError:
                rows = []
            if rows:
                return [
                    MemoryRecord(
                        id=r[0],
                        topic=r[1],
                        content=r[2],
                        source_task=r[3],
                        created_at=r[4],
                    )
                    for r in rows
                ]
        like = f"%{query}%"
        rows = self._conn.execute(
            "SELECT id, topic, content, source, created FROM memories"
            " WHERE topic LIKE ? COLLATE NOCASE OR content LIKE ? COLLATE NOCASE"
            " ORDER BY id ASC",
            (like, like),
        ).fetchall()
        return [
            MemoryRecord(
                id=r[0], topic=r[1], content=r[2], source_task=r[3], created_at=r[4]
            )
            for r in rows
        ]

    def all(self) -> list[MemoryRecord]:
        rows = self._conn.execute(
            "SELECT id, topic, content, source, created FROM memories ORDER BY id"
        ).fetchall()
        return [
            MemoryRecord(
                id=r[0], topic=r[1], content=r[2], source_task=r[3], created_at=r[4]
            )
            for r in rows
        ]
