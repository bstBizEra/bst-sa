"""Shared, pure Markdown-memory parser — Phase-2.1 of #207 (issue #243).

Factored out of ``scripts/gen-memory-index.py`` so the section/front-matter parser
is the **one** place that knows "how a memory section is parsed". Both the index
generator and the retrieval core (``search.py``, via the CLI) read structured
entries from these same functions — one source of truth, no second parser to rot.

Everything here is **pure**: deterministic string/list functions with no IO, no
network, no clock. :func:`parse_frontmatter` is extended **additively** over the
#210 version to also capture ``metadata.role`` / ``created_at`` / ``tags`` /
``title`` (the generator ignores the new fields, so its ``INDEX.md`` output stays
byte-identical; search reads them). Header-only sections (no front-matter) yield
``role=None`` / ``created_at=None`` / ``tags=[]`` / ``title=None`` and never crash.
"""

from __future__ import annotations

import re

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


def _parse_inline_list(value: str) -> list[str]:
    """Parse a YAML inline-flow list ``[a, b, c]`` → ``['a', 'b', 'c']``. Pure.

    Tolerant: strips an optional ``[ ]`` wrapper, splits on commas, unquotes and
    trims each item, and drops empties (so ``[]`` → ``[]``). This is the form
    ``tags``/``source_refs`` take inline in ``memory.md`` (e.g. ``[maw, l0, security]``).
    """
    value = value.strip()
    if value.startswith("[") and value.endswith("]"):
        value = value[1:-1]
    return [item for raw in value.split(",") if (item := _unquote(raw.strip()))]


def parse_frontmatter(body_lines: list[str]) -> dict | None:
    """Parse a leading ADR-0001 YAML front-matter block, else ``None``. Pure.

    Minimal, stdlib-only parser for the fields the index + search read: top-level
    ``name`` / ``description`` and ``metadata.{type, source_refs, role, created_at,
    tags, title}``. ``source_refs`` is a block list; ``tags`` is inline-flow
    ``[a, b, c]`` in ``memory.md`` (block form also tolerated). Anything else is
    ignored. Returns ``None`` when the body does not open with a terminated
    ``---`` … ``---`` block — keeping the utility dependency-free so it can't rot.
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

    out: dict = {
        "name": None,
        "type": None,
        "description": None,
        "source_refs": [],
        "role": None,
        "created_at": None,
        "tags": [],
        "title": None,
    }
    in_metadata = False
    in_refs = False
    in_tags = False
    for line in block:
        stripped = line.strip()
        if not stripped:
            continue
        # Continuation of a block list (``- item``) for refs or tags.
        if in_refs and stripped.startswith("- "):
            out["source_refs"].append(_unquote(stripped[2:]))
            continue
        if in_tags and stripped.startswith("- "):
            out["tags"].append(_unquote(stripped[2:]))
            continue
        in_refs = False
        in_tags = False
        indent = len(line) - len(line.lstrip())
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
            elif key == "role":
                out["role"] = _unquote(val)
            elif key == "created_at":
                out["created_at"] = _unquote(val)
            elif key == "title":
                out["title"] = _unquote(val)
            elif key == "source_refs":
                if val:  # inline form: source_refs: ["#1", "#2"]
                    out["source_refs"].extend(_parse_inline_list(val))
                else:  # block form: a list of `- "#NNN"` lines follows
                    in_refs = True
            elif key == "tags":
                if val:  # inline-flow form (as written in memory.md)
                    out["tags"].extend(_parse_inline_list(val))
                else:  # block form: a list of `- tag` lines follows
                    in_tags = True
    return out


def derive_row(section: dict) -> dict:
    """Derive one structured entry from a section. Pure, deterministic.

    ``section`` is ``{"header": str, "body": list[str], "link_target": str}``
    (as produced by :func:`sections_from_markdown`). Prefers ADR-0001 front-matter
    when present, else derives every field from the header. The first five keys
    (``name`` / ``type`` / ``desc`` / ``refs`` / ``link``) are what the index
    renders; ``role`` / ``created_at`` / ``tags`` / ``title`` are extra fields the
    retrieval core reads (the index ignores them, so its output is unchanged).
    """
    header = section["header"]
    fm = parse_frontmatter(section["body"])
    if fm is not None:
        name = fm["name"] or slug(header)
        type_ = fm["type"] or "—"
        desc = fm["description"] or header
        refs = list(fm["source_refs"])
        role = fm["role"]
        created_at = fm["created_at"]
        tags = list(fm["tags"])
        title = fm["title"]
    else:
        name = slug(header)
        type_ = "—"
        desc = header
        refs = extract_refs(header)
        role = None
        created_at = None
        tags = []
        title = None
    return {
        "name": name,
        "type": type_,
        "desc": desc,
        "refs": refs,
        "link": f"{section['link_target']}#{github_anchor(header)}",
        "role": role,
        "created_at": created_at,
        "tags": tags,
        "title": title,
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
