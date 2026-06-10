"""Migrate memory.md H2 sections into a MemoryStore SQLite database.

Usage:
    uv run python3 scripts/migrate_memory_md.py [memory.md] [memory.db]
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from bst_coffee.memory.store import MemoryStore


def parse_sections(text: str) -> list[tuple[str, str]]:
    """Return (heading, body) pairs for each H2 section that has non-empty body."""
    sections: list[tuple[str, str]] = []
    pattern = re.compile(r"^## (.+)$", re.MULTILINE)
    matches = list(pattern.finditer(text))
    for i, m in enumerate(matches):
        heading = m.group(1).strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        if body:
            sections.append((heading, body))
    return sections


def migrate(md_path: Path, db_path: Path) -> int:
    text = md_path.read_text(encoding="utf-8")
    sections = parse_sections(text)
    store = MemoryStore(db_path)
    for heading, body in sections:
        store.add(topic=heading, content=body, source_task="migrate_memory_md")
    return len(sections)


def main() -> None:
    md_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("memory.md")
    db_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("memory.db")
    count = migrate(md_path, db_path)
    print(f"Migrated {count} sections from {md_path} → {db_path}")


if __name__ == "__main__":
    main()
