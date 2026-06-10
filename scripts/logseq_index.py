"""Index a Logseq vault: walk *.md files, extract title/path/word_count, output JSON.

Usage:
    python3 scripts/logseq_index.py [--vault-path ./logseq/pages/]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


def extract_title(content: str, stem: str) -> str:
    """Return first # heading text, or file stem if none found."""
    m = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
    return m.group(1).strip() if m else stem


def index_vault(vault_path: Path) -> list[dict]:
    entries: list[dict] = []
    for md_file in sorted(vault_path.rglob("*.md")):
        content = md_file.read_text(encoding="utf-8", errors="replace")
        rel = md_file.relative_to(vault_path)
        entries.append(
            {
                "title": extract_title(content, md_file.stem),
                "path": rel.as_posix(),
                "word_count": len(content.split()),
            }
        )
    return entries


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Index a Logseq vault to JSON.")
    parser.add_argument(
        "--vault-path",
        default="./logseq/pages/",
        help="Root directory to walk for *.md files (default: ./logseq/pages/)",
    )
    args = parser.parse_args(argv)
    vault_path = Path(args.vault_path)
    json.dump(index_vault(vault_path), sys.stdout, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
