"""M2 — MCP server wrapping MemoryStore (remember / recall / search_memory)."""

from __future__ import annotations

import dataclasses
import os
from pathlib import Path

from fastmcp import FastMCP

from bst_coffee.memory.store import MemoryRecord, MemoryStore

_DB_PATH = Path(os.environ.get("BST_MEMORY_DB", "memory.db"))
_STORE: MemoryStore | None = None


def _get_store() -> MemoryStore:
    global _STORE
    if _STORE is None:
        _STORE = MemoryStore(_DB_PATH)
    return _STORE


def _to_dict(rec: MemoryRecord) -> dict:
    return dataclasses.asdict(rec)


mcp = FastMCP("bst-memory")


@mcp.tool()
def remember(topic: str, content: str, source_task: str = "") -> dict:
    """Store a memory record and return it as JSON."""
    return _to_dict(_get_store().add(topic, content, source_task))


@mcp.tool()
def recall(topic: str) -> dict | None:
    """Retrieve a memory record by exact topic, or null if absent."""
    rec = _get_store().get(topic)
    return _to_dict(rec) if rec else None


@mcp.tool()
def search_memory(query: str) -> list[dict]:
    """Search memory records by keyword in topic or content (case-insensitive)."""
    return [_to_dict(r) for r in _get_store().search(query)]


if __name__ == "__main__":
    mcp.run()
