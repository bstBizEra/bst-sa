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


class MemoryStore:
    def __init__(self, db_path: Path | str = ":memory:") -> None:
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.execute(_SCHEMA)
        self._conn.commit()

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
        like = f"%{query}%"
        rows = self._conn.execute(
            "SELECT id, topic, content, source, created FROM memories"
            " WHERE topic LIKE ? COLLATE NOCASE OR content LIKE ? COLLATE NOCASE",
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
