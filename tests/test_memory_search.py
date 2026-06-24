"""Tests for the pure memory-retrieval core — Phase-2.1 of #207 (#243).

``search_memory`` is a PURE core: no IO, no clock, no network — ``now`` is
injected, so every test is deterministic. Entries are constructed in-memory as the
shape :func:`bst_coffee.memory.parse.derive_row` produces; one test exercises the
real parser (inline-flow tags) end-to-end without touching the filesystem. The
parser-move regression (``memory/INDEX.md`` stays byte-identical) is asserted by
the existing ``tests/test_memory_index.py::test_index_is_fresh``.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from bst_coffee.memory.parse import derive_row, sections_from_markdown
from bst_coffee.memory.search import Hit, search_memory

# A fixed injected clock — recency is computed against this, never the wall-clock.
NOW = datetime(2026, 6, 20, tzinfo=UTC)


def _entry(
    name: str,
    *,
    desc: str = "",
    type: str = "decision",
    role: str | None = None,
    created_at: str | None = None,
    tags: list[str] | None = None,
    refs: list[str] | None = None,
    title: str | None = None,
    link: str | None = None,
) -> dict[str, Any]:
    """Build one parsed-entry dict (the shape ``derive_row`` returns)."""
    return {
        "name": name,
        "desc": desc,
        "type": type,
        "role": role,
        "created_at": created_at,
        "tags": tags or [],
        "refs": refs or [],
        "title": title,
        "link": link or f"../memory.md#{name}",
    }


# --- determinism ------------------------------------------------------------


def test_scoring_is_deterministic_with_injected_now() -> None:
    """Same (entries, query, now) → identical ranked output, twice (byte-stable)."""
    entries = [
        _entry("a", desc="maw security gate", created_at="2026-06-10"),
        _entry("b", desc="maw mailbox", created_at="2026-06-01"),
        _entry("c", desc="coffee export", created_at="2026-05-01"),
    ]
    first = search_memory(entries, "maw security", now=NOW)
    second = search_memory(entries, "maw security", now=NOW)
    assert first == second
    assert [h.name for h in first] == ["a", "b"]  # 'c' has zero overlap → dropped


def test_hit_fields_are_populated() -> None:
    """A hit carries name / type / desc / link / float score from the entry."""
    entry = _entry("n", desc="alpha", type="decision", link="../memory.md#n")
    (hit,) = search_memory([entry], "alpha", now=NOW)
    assert (hit.name, hit.type, hit.desc, hit.link) == (
        "n",
        "decision",
        "alpha",
        "../memory.md#n",
    )
    assert isinstance(hit.score, float)


# --- recency: tie-breaks, never dominates -----------------------------------


def test_recency_breaks_ties_at_equal_overlap() -> None:
    """Equal keyword overlap → the newer entry ranks first."""
    older = _entry("older", desc="alpha beta", created_at="2026-01-01")
    newer = _entry("newer", desc="alpha beta", created_at="2026-06-19")
    result = search_memory([older, newer], "alpha beta", now=NOW)
    assert [h.name for h in result] == ["newer", "older"]
    assert result[0].score > result[1].score


def test_stronger_overlap_beats_recency() -> None:
    """A higher-overlap OLD entry outranks a lower-overlap BRAND-NEW one.

    Recency is bounded below one overlap unit, so 2 matches (old) > 1 match (new).
    """
    fresh_weak = _entry("fresh", desc="alpha", created_at="2026-06-20")  # == now
    old_strong = _entry("strong", desc="alpha beta", created_at="2020-01-01")
    result = search_memory([fresh_weak, old_strong], "alpha beta", now=NOW)
    assert result[0].name == "strong"
    assert result[0].score >= 2.0 and result[1].score < 2.0


def test_missing_created_at_gets_zero_recency() -> None:
    """No `created_at` → recency weight 0 (score is the raw overlap count)."""
    (hit,) = search_memory([_entry("x", desc="alpha beta")], "alpha", now=NOW)
    assert hit.score == 1.0


# --- keyword overlap --------------------------------------------------------


def test_overlap_matches_across_all_searchable_fields() -> None:
    """Query terms match name / desc / title / source_refs / tags."""
    entry = _entry(
        "identity-gate",
        desc="build_state gating",
        title="P6 identity authority",
        tags=["governance"],
        refs=["#205"],
    )
    # one term per field: name, title, tag, ref
    assert search_memory([entry], "identity", now=NOW)  # name + title
    assert search_memory([entry], "governance", now=NOW)  # tag
    assert search_memory([entry], "205", now=NOW)  # source_ref (# stripped)
    assert search_memory([entry], "gating", now=NOW)  # description


def test_overlap_is_case_insensitive_and_multi_term() -> None:
    """Matching lowercases both sides; more matched terms → higher score."""
    entry = _entry("e", desc="Alpha BETA Gamma")
    assert search_memory([entry], "ALPHA", now=NOW)
    one = search_memory([_entry("o", desc="alpha")], "alpha beta", now=NOW)[0]
    two = search_memory([_entry("t", desc="alpha beta")], "alpha beta", now=NOW)[0]
    assert two.score > one.score  # 2 overlaps > 1 overlap


# --- filters (AND, with legacy-alias reconciliation) ------------------------


def test_type_filter_reconciles_legacy_alias() -> None:
    """`type` filter reconciles ADR-0001 legacy aliases both directions."""
    knowledge = _entry("k", desc="alpha", type="knowledge")
    decision = _entry("d", desc="alpha", type="decision")
    # filter legacy 'reference' matches a canonical 'knowledge' entry
    assert [
        h.name
        for h in search_memory(
            [knowledge, decision], "alpha", now=NOW, type="reference"
        )
    ] == ["k"]
    # and filter canonical 'knowledge' matches a legacy-'reference' entry
    legacy = _entry("legacy", desc="alpha", type="reference")
    assert [
        h.name for h in search_memory([legacy], "alpha", now=NOW, type="knowledge")
    ] == ["legacy"]


def test_role_filter_excludes_non_matches() -> None:
    """`role` filter keeps only the matching role (case-insensitive)."""
    arch = _entry("arch", desc="alpha", role="architect")
    eng = _entry("eng", desc="alpha", role="engineer")
    assert [
        h.name for h in search_memory([arch, eng], "alpha", now=NOW, role="ARCHITECT")
    ] == ["arch"]


def test_tags_filter_requires_all_requested() -> None:
    """`tags` filter is AND: the entry must carry every requested tag."""
    both = _entry("both", desc="alpha", tags=["maw", "security"])
    one = _entry("one", desc="alpha", tags=["maw"])
    assert [
        h.name
        for h in search_memory([both, one], "alpha", now=NOW, tags=["maw", "security"])
    ] == ["both"]


def test_filters_combine_and() -> None:
    """type + role + tag AND together; any mismatch excludes the entry."""
    match = _entry("m", desc="alpha", type="decision", role="architect", tags=["maw"])
    wrong = _entry("w", desc="alpha", type="decision", role="engineer", tags=["maw"])
    result = search_memory(
        [match, wrong],
        "alpha",
        now=NOW,
        type="decision",
        role="architect",
        tags=["maw"],
    )
    assert [h.name for h in result] == ["m"]


def test_filter_excludes_entry_lacking_the_field() -> None:
    """When a filter is set, an entry missing that field is dropped."""
    no_role = _entry("x", desc="alpha")  # role=None
    assert search_memory([no_role], "alpha", now=NOW, role="architect") == []


# --- limit ------------------------------------------------------------------


def test_limit_caps_to_highest_scored() -> None:
    """At most `limit` hits, taking the top-scored (here: most recent at equal overlap)."""
    entries = [
        _entry(f"e{i}", desc="alpha", created_at=f"2026-06-{i + 1:02d}")
        for i in range(5)
    ]
    result = search_memory(entries, "alpha", now=NOW, limit=2)
    assert len(result) == 2
    assert [h.name for h in result] == ["e4", "e3"]  # newest two


# --- empty / no-match / robustness ------------------------------------------


def test_empty_query_returns_empty() -> None:
    assert search_memory([_entry("a", desc="alpha")], "", now=NOW) == []


def test_no_entries_returns_empty() -> None:
    assert search_memory([], "alpha", now=NOW) == []


def test_no_match_returns_empty() -> None:
    assert search_memory([_entry("a", desc="alpha")], "zzzz", now=NOW) == []


def test_header_only_minimal_entry_does_not_crash() -> None:
    """An entry missing created_at / tags / role / refs / title ranks keyword-only."""
    minimal = {"name": "h", "desc": "alpha beta", "type": "—", "link": "x"}
    (hit,) = search_memory([minimal], "alpha", now=NOW)
    assert hit.name == "h"
    assert hit.score == 1.0  # 1 overlap, no recency


# --- parser integration (inline-flow tags), no file IO ----------------------


def test_inline_flow_tags_parsed_and_filterable() -> None:
    """The real parser handles inline-flow `tags: [a, b, c]`; search can filter on them."""
    md = (
        "## #1 — Alpha entry (2026-06-10)\n"
        "---\n"
        "name: rrr-1-alpha\n"
        'description: "alpha thing"\n'
        "metadata:\n"
        "  type: decision\n"
        "  role: architect\n"
        '  created_at: "2026-06-10"\n'
        "  tags: [maw, security, l0]\n"
        "---\n\nbody\n"
    )
    entries = [
        derive_row(s) for s in sections_from_markdown(md, link_target="../memory.md")
    ]
    assert entries[0]["tags"] == ["maw", "security", "l0"]
    assert [
        h.name for h in search_memory(entries, "alpha", now=NOW, tags=["maw", "l0"])
    ] == ["rrr-1-alpha"]
    # a tag the entry lacks excludes it
    assert search_memory(entries, "alpha", now=NOW, tags=["nope"]) == []


def test_returns_hit_namedtuples() -> None:
    """Results are `Hit` namedtuples (stable, comparable) — supports == determinism."""
    (hit,) = search_memory([_entry("a", desc="alpha")], "alpha", now=NOW)
    assert isinstance(hit, Hit)
