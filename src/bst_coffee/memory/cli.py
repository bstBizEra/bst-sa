"""Thin CLI shell for memory retrieval — ``bst-maw-memory search`` (#243, Phase 2.1).

The **only** impure seam: reads ``memory.md`` (+ any ``memory/rrr-*.md``) via the
shared parser, stamps ``now = datetime.now(UTC)``, calls the pure
:func:`bst_coffee.memory.search.search_memory` core, and prints the ranked hits.
No scoring / filtering logic lives here — IO + clock only.
"""

from __future__ import annotations

import argparse
import glob
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from bst_coffee.memory.parse import derive_row, sections_from_markdown
from bst_coffee.memory.search import Hit, search_memory


def _repo_root() -> Path:
    """Repo root from this file: ``src/bst_coffee/memory/cli.py`` → ``parents[3]``.

    The git-native memory (``memory.md`` + ``memory/``) is canonical and lives at
    the repo root, mirroring how ``scripts/gen-memory-index.py`` resolves paths.
    """
    return Path(__file__).resolve().parents[3]


def _load_entries(root: Path) -> list[dict[str, Any]]:
    """Read + parse every memory section (root archive + any per-entry rrr files)."""
    entries: list[dict[str, Any]] = []
    memory_md = root / "memory.md"
    if memory_md.exists():
        for section in sections_from_markdown(
            memory_md.read_text(encoding="utf-8"), link_target="../memory.md"
        ):
            entries.append(derive_row(section))
    for path in sorted(glob.glob(str(root / "memory" / "rrr-*.md"))):
        text = Path(path).read_text(encoding="utf-8")
        for section in sections_from_markdown(text, link_target=Path(path).name):
            entries.append(derive_row(section))
    return entries


def _format(hit: Hit) -> str:
    """One hit as three lines: score+name+type, the description, then the link."""
    return (
        f"{hit.score:6.3f}  {hit.name}  ·  {hit.type}\n"
        f"        {hit.desc}\n"
        f"        {hit.link}"
    )


def main(argv: list[str] | None = None) -> int:
    """Parse args, load + search the git-native memory, print ranked hits."""
    parser = argparse.ArgumentParser(
        prog="bst-maw-memory",
        description="Search the git-native memory (memory.md + memory/rrr-*.md).",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    search_p = sub.add_parser("search", help="rank memory entries for a query")
    search_p.add_argument("query", help="search terms (keyword overlap)")
    search_p.add_argument(
        "--type", help="filter by ADR-0001 type (legacy aliases reconciled)"
    )
    search_p.add_argument("--role", help="filter by author role (e.g. architect)")
    search_p.add_argument(
        "--tag",
        action="append",
        dest="tags",
        metavar="TAG",
        help="require this tag (repeatable; AND across tags)",
    )
    search_p.add_argument(
        "--limit", type=int, default=10, help="max hits to print (default 10)"
    )
    args = parser.parse_args(argv)

    entries = _load_entries(_repo_root())
    hits = search_memory(
        entries,
        args.query,
        now=datetime.now(UTC),
        type=args.type,
        role=args.role,
        tags=args.tags,
        limit=args.limit,
    )
    if not hits:
        print("No matching memory entries.")
        return 0
    print(f"{len(hits)} hit(s):")
    for hit in hits:
        print(_format(hit))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
