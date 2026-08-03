#!/usr/bin/env python3
"""Regenerate ``memory/INDEX.md`` — the bounded-cost query index over ``memory.md``.

Phase-1 task 2 of #207 (issue #210), Option B (index-first): ``memory.md`` stays
the canonical, byte-stable source of truth; this utility emits a compact,
regenerable *view* (``memory/INDEX.md``) so an agent reads the index then jumps to
the one section it needs (via the Read tool's offset/limit) instead of loading the
whole ~745-line archive. The index is **never** a second source of truth — if it
is stale or deleted, re-run this script; git + ``memory.md`` remain canonical.

Design (per ADR-0001 / the approved plan):

- **Pure core** — :func:`sections_from_markdown`, :func:`derive_row`,
  :func:`render_index`, and their helpers are deterministic, idempotent string
  functions with **no IO, no network, no clock**. Rendering the same input twice
  is byte-identical, which is what makes the freshness drift-guard test honest.
- **Thin IO wrapper** — :func:`main` (guarded by ``__main__``) is the only place
  that reads/writes files. It reads ``memory.md`` (and, forward-compatibly, any
  ``memory/rrr-*.md`` per-entry files once the Option-A split lands — one
  generator serves both layouts) and writes ``memory/INDEX.md``.

Per section (split on ``^## `` headers): if an ADR-0001 YAML front-matter block is
present, read ``name`` / ``metadata.type`` / ``description`` / ``metadata.source_refs``
from it; otherwise derive them from the header line (a kebab ``name``, the header
title as the one-line description, ``type`` ``—``, and ``#NNN`` / ``PR #MMM`` refs
regex-extracted from the header). The link is a GitHub heading anchor into the
source file. This "prefer front-matter, else derive from header" rule is the
bridge to the no-rewrite constraint: the index works today on header-only entries
and silently enriches as the task-3 backfill adds front-matter.

The section/front-matter parser was **factored** into
:mod:`bst_coffee.memory.parse` (#243, Phase 2.1) so this generator and the
retrieval core share one parser. This file keeps only the index-specific bits —
the ``BANNER``, the table renderer, and the thin IO ``main`` — and imports the
pure parser functions (re-exported here for the existing test imports).
"""

from __future__ import annotations

from bst_coffee.memory.parse import (
    derive_row,
    extract_refs,
    github_anchor,
    parse_frontmatter,
    sections_from_markdown,
    slug,
)

# Re-export the factored parser names so importers of this script (the freshness
# drift-guard test) keep resolving ``gen.<fn>`` after the move. Listing them in
# ``__all__`` also marks the otherwise-unused imports as intentional re-exports.
__all__ = [
    "BANNER",
    "extract_refs",
    "slug",
    "github_anchor",
    "parse_frontmatter",
    "derive_row",
    "sections_from_markdown",
    "render_index",
    "build_index",
    "main",
]

# The generated-file banner. Regeneration command is named verbatim so a reader
# who edits the wrong file (or sees a stale index) knows exactly how to fix it.
#
# Deliberately argument-free. The banner used to read `... . memory.md`, which was
# harmless only because main() discarded both arguments. Now that they are
# honoured, that form depends on the caller's cwd: run from scripts/ it would
# write scripts/memory/INDEX.md and leave the real index stale. The bare form
# targets this file's own repository from anywhere, and matches what
# test_index_is_fresh already tells you to run when it fails.
BANNER = (
    "<!-- GENERATED — DO NOT EDIT. Regenerate: uv run python "
    "scripts/gen-memory-index.py + git stay canonical. -->"
)


def _cell(text: str) -> str:
    """Escape a markdown table cell so embedded ``|`` can't break the table. Pure."""
    return text.replace("|", "\\|")


def render_index(sections: list[dict]) -> str:
    """Render the full ``memory/INDEX.md`` text from sections. Pure, idempotent.

    Banner + a single markdown table (name · type · one-line desc · source_refs ·
    link) in archive order. The same ``sections`` always render byte-identically.
    """
    lines = [
        BANNER,
        "",
        "# Memory Index",
        "",
        "Queryable, bounded-cost index over `memory.md` (read this, then jump to the",
        "one section you need). Generated — see the banner above to regenerate.",
        "",
        "| name | type | description | source_refs | link |",
        "| --- | --- | --- | --- | --- |",
    ]
    for section in sections:
        row = derive_row(section)
        refs = ", ".join(row["refs"])
        link = f"[{row['link']}]({row['link']})"
        lines.append(
            f"| {_cell(row['name'])} | {_cell(row['type'])} | {_cell(row['desc'])} "
            f"| {_cell(refs)} | {link} |"
        )
    return "\n".join(lines) + "\n"


def build_index(
    memory_text: str, rrr_files: list[tuple[str, str]] | None = None
) -> str:
    """Compose the index from the root archive plus any per-entry files. Pure.

    ``memory_text`` is ``memory.md``'s content (linked via ``../memory.md``);
    ``rrr_files`` is an optional ``(filename, text)`` list for future
    ``memory/rrr-*.md`` per-entry files (linked same-dir). One generator, both
    layouts. Kept pure so the freshness test reproduces it without IO.
    """
    sections = sections_from_markdown(memory_text, link_target="../memory.md")
    for filename, text in rrr_files or []:
        sections.extend(sections_from_markdown(text, link_target=filename))
    return render_index(sections)


def main(argv: list[str] | None = None) -> int:
    """Thin IO wrapper: read ``memory.md`` (+ any ``memory/rrr-*.md``), write INDEX.

    The only impure seam — all path/file IO lives here, behind ``__main__``.

    Usage: ``gen-memory-index.py [repo_root] [memory_md]``

    Both arguments are optional and default to this file's own repository, so a
    bare invocation behaves exactly as before. They are honoured rather than
    ignored: the banner in the generated index has always advertised
    ``gen-memory-index.py . memory.md``, and until 2026-08-03 those two arguments
    did nothing at all — the paths were derived from ``__file__`` regardless. A
    caller that passed a different root got the real repository's index rewritten
    instead, silently. Documented arguments that are discarded are worse than no
    arguments, because they invite exactly that mistake.
    """
    import glob
    import sys
    from pathlib import Path

    args = list(sys.argv[1:] if argv is None else argv)
    default_root = Path(__file__).resolve().parent.parent
    repo_root = Path(args[0]).resolve() if args else default_root
    memory_md = Path(args[1]).resolve() if len(args) > 1 else repo_root / "memory.md"
    memory_text = memory_md.read_text(encoding="utf-8")
    rrr_files: list[tuple[str, str]] = []
    for path in sorted(glob.glob(str(repo_root / "memory" / "rrr-*.md"))):
        rrr_files.append((Path(path).name, Path(path).read_text(encoding="utf-8")))

    out_path = repo_root / "memory" / "INDEX.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(build_index(memory_text, rrr_files), encoding="utf-8")
    print(
        f"wrote {out_path.relative_to(repo_root)} ({len(rrr_files)} rrr file(s) merged)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
