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
"""

from __future__ import annotations

import re

# The generated-file banner. Regeneration command is named verbatim so a reader
# who edits the wrong file (or sees a stale index) knows exactly how to fix it.
BANNER = (
    "<!-- GENERATED — DO NOT EDIT. Regenerate: uv run python "
    "scripts/gen-memory-index.py . memory.md + git stay canonical. -->"
)

# (PR-prefixed?) issue/PR reference like `#205` or `PR #206` — anchored on the `#`.
_REF_RE = re.compile(r"(PR\s*)?#(\d+)")


def extract_refs(header: str) -> list[str]:
    """Regex-extract ``#NNN`` / ``PR #MMM`` references from a header, in order.

    A ``PR``-prefixed match renders as ``PR#MMM``; a bare one as ``#NNN``. Pure.
    """
    refs: list[str] = []
    for pr_prefix, num in _REF_RE.findall(header):
        refs.append((f"PR#{num}") if pr_prefix else (f"#{num}"))
    return refs


def slug(text: str) -> str:
    """A clean kebab slug: lowercase, runs of non-alphanumerics → single ``-``.

    Used for a derived entry ``name`` (e.g. ``#44 / PR #46 — L0-G1 …`` →
    ``44-pr-46-l0-g1-…``). Distinct from :func:`github_anchor`, which must mirror
    GitHub's anchor algorithm byte-for-byte. Pure.
    """
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def github_anchor(text: str) -> str:
    """Mirror GitHub's heading-anchor algorithm for a header title. Pure.

    Lowercase, drop every char that is not a word char / space / hyphen (so ``#``,
    ``/``, ``—``, ``()`` vanish), then spaces → hyphens. Multiple spaces are **not**
    collapsed (``a / b`` → ``a--b``), matching GitHub, so the anchors actually
    resolve in ``memory.md``.
    """
    text = text.lower()
    text = re.sub(r"[^\w\s-]", "", text)
    return text.replace(" ", "-")


def _unquote(value: str) -> str:
    """Strip one layer of matching single/double quotes from a scalar. Pure."""
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def parse_frontmatter(body_lines: list[str]) -> dict | None:
    """Parse a leading ADR-0001 YAML front-matter block, else ``None``. Pure.

    Minimal, stdlib-only parser for exactly the fields the index reads: top-level
    ``name`` / ``description`` and ``metadata.type`` / ``metadata.source_refs``
    (a block list). Anything else is ignored. Returns ``None`` when the section
    body does not open with a terminated ``---`` … ``---`` block — keeping the
    utility dependency-free so it can't rot.
    """
    i = 0
    while i < len(body_lines) and body_lines[i].strip() == "":
        i += 1
    if i >= len(body_lines) or body_lines[i].strip() != "---":
        return None
    j = i + 1
    block: list[str] = []
    while j < len(body_lines) and body_lines[j].strip() != "---":
        block.append(body_lines[j])
        j += 1
    if j >= len(body_lines):
        return None  # unterminated → treat as no front-matter (fail-safe)

    out: dict = {"name": None, "type": None, "description": None, "source_refs": []}
    in_metadata = False
    in_refs = False
    for line in block:
        stripped = line.strip()
        if not stripped:
            continue
        indent = len(line) - len(line.lstrip())
        if in_refs and stripped.startswith("- "):
            out["source_refs"].append(_unquote(stripped[2:]))
            continue
        in_refs = False
        key, _, val = stripped.partition(":")
        key = key.strip()
        val = val.strip()
        if indent == 0:
            in_metadata = key == "metadata"
            if key == "name":
                out["name"] = _unquote(val)
            elif key == "description":
                out["description"] = _unquote(val)
        elif in_metadata:
            if key == "type":
                out["type"] = _unquote(val)
            elif key == "source_refs":
                in_refs = True
    return out


def derive_row(section: dict) -> dict:
    """Derive one index row from a section. Pure, deterministic.

    ``section`` is ``{"header": str, "body": list[str], "link_target": str}``
    (as produced by :func:`sections_from_markdown`). Prefers ADR-0001 front-matter
    when present, else derives every field from the header.
    """
    header = section["header"]
    fm = parse_frontmatter(section["body"])
    if fm is not None:
        name = fm["name"] or slug(header)
        type_ = fm["type"] or "—"
        desc = fm["description"] or header
        refs = list(fm["source_refs"])
    else:
        name = slug(header)
        type_ = "—"
        desc = header
        refs = extract_refs(header)
    return {
        "name": name,
        "type": type_,
        "desc": desc,
        "refs": refs,
        "link": f"{section['link_target']}#{github_anchor(header)}",
    }


def sections_from_markdown(text: str, *, link_target: str) -> list[dict]:
    """Split markdown into ``## `` sections (preamble dropped). Pure.

    Each section is ``{"header": <text after '## '>, "body": <lines until the next
    '## '>, "link_target": link_target}``. ``link_target`` is the relative path the
    anchor links resolve against (``../memory.md`` for the root archive, or the
    same-dir filename for a future ``memory/rrr-*.md`` per-entry file).
    """
    sections: list[dict] = []
    current: dict | None = None
    for line in text.splitlines():
        if line.startswith("## "):
            current = {
                "header": line[3:].strip(),
                "body": [],
                "link_target": link_target,
            }
            sections.append(current)
        elif current is not None:
            current["body"].append(line)
    return sections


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


def main() -> int:
    """Thin IO wrapper: read ``memory.md`` (+ any ``memory/rrr-*.md``), write INDEX.

    The only impure seam — all path/file IO lives here, behind ``__main__``. Paths
    resolve from this file's location, so it runs correctly regardless of cwd.
    """
    import glob
    from pathlib import Path

    repo_root = Path(__file__).resolve().parent.parent
    memory_text = (repo_root / "memory.md").read_text(encoding="utf-8")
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
