"""Pure ranked search over parsed git-native memory entries — Phase-2.1 of #207 (#243).

:func:`search_memory` ranks already-parsed memory entries (from
:mod:`bst_coffee.memory.parse`) by **keyword overlap + a bounded recency
tie-break**, after **AND-filtering** on ``type`` / ``role`` / ``tags``. It is a
PURE core: no IO, no network, no clock — ``now`` is **injected**, so the same
``(entries, query, now)`` is byte-deterministic. The thin shell (``cli.py``)
supplies the files and the wall-clock.

Heavy retrieval (vector / semantic embeddings) stays **DEFERRED to Phase 2.2**
with its own trigger (a concrete keyword-miss-of-a-semantically-relevant-decision
incident, or the archive past ~2–3k lines) — no new deps, no embeddings here.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any, NamedTuple


class Hit(NamedTuple):
    """One ranked result — enough to print and jump to the ``memory.md`` section."""

    name: str
    type: str
    desc: str
    link: str
    score: float


# ADR-0001 legacy `type` aliases → canonical, so a filter and an entry written in
# either vocabulary reconcile (e.g. filter `reference` matches an entry `knowledge`).
_TYPE_ALIASES = {
    "user": "user-preference",
    "feedback": "user-preference",
    "reference": "knowledge",
    "project": "project",
}

# Recency only TIE-BREAKS: its max (0.5) is strictly < one keyword-overlap unit
# (1.0), so one extra matched term always outranks any recency advantage. It decays
# with age, so a newer entry edges out an older one only at EQUAL keyword overlap.
_RECENCY_MAX = 0.5
_RECENCY_TAU_DAYS = 30.0


def _canon_type(value: str | None) -> str | None:
    """Canonicalize a `type` token via the ADR-0001 legacy aliases. Pure."""
    if value is None:
        return None
    v = value.strip().lower()
    if not v or v == "—":
        return None
    return _TYPE_ALIASES.get(v, v)


def _tokens(text: str) -> set[str]:
    """Lowercase + split on non-alphanumerics → the set of keyword tokens. Pure."""
    return {t for t in re.split(r"[^a-z0-9]+", text.lower()) if t}


def _aware(dt: datetime) -> datetime:
    """Treat a naive datetime as UTC, so injected `now` and `created_at` compare."""
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _parse_dt(value: Any) -> datetime | None:
    """Parse an ISO-8601 date / datetime (ADR-0001 `created_at`), else ``None``. Pure."""
    if not value:
        return None
    s = str(value).strip().strip('"').strip("'")
    if not s:
        return None
    for candidate in (s.replace("Z", "+00:00"), s[:10]):
        try:
            return _aware(datetime.fromisoformat(candidate))
        except ValueError:
            continue
    return None


def _recency_weight(created_at: Any, now: datetime) -> float:
    """Bounded, decaying recency weight in ``[0, _RECENCY_MAX]``; missing → ``0``. Pure."""
    dt = _parse_dt(created_at)
    if dt is None:
        return 0.0
    age_days = (now - dt).total_seconds() / 86400.0
    if age_days < 0.0:  # future-stamped (clock skew) → treat as brand-new
        age_days = 0.0
    return _RECENCY_MAX / (1.0 + age_days / _RECENCY_TAU_DAYS)


def _entry_text(entry: dict[str, Any]) -> str:
    """The searchable text of an entry: name + desc + title + source_refs + tags. Pure."""
    parts: list[str] = [
        str(entry.get("name") or ""),
        str(entry.get("desc") or ""),
        str(entry.get("title") or ""),
    ]
    parts.extend(str(r) for r in (entry.get("refs") or []))
    parts.extend(str(t) for t in (entry.get("tags") or []))
    return " ".join(parts)


def _created_sort_key(entry: dict[str, Any]) -> float:
    """Sort key for the recency tie-break: newer first; missing `created_at` last."""
    dt = _parse_dt(entry.get("created_at"))
    return float("inf") if dt is None else -dt.timestamp()


def search_memory(
    entries: list[dict[str, Any]],
    query: str,
    *,
    now: datetime,
    type: str | None = None,
    role: str | None = None,
    tags: list[str] | None = None,
    limit: int = 10,
) -> list[Hit]:
    """Rank ``entries`` for ``query`` — AND-filter, then keyword + recency score. Pure.

    ``entries`` are parsed rows from :func:`bst_coffee.memory.parse.derive_row`
    (passed in — no IO here). ``now`` is injected (no wall-clock), so output is
    deterministic for a given ``(entries, query, now)``.

    Filters (all optional, AND-combined; an entry lacking the field is excluded
    when that filter is set): ``type`` reconciles ADR-0001 legacy aliases
    (``reference``↔``knowledge`` etc.); ``role`` is exact (case-insensitive);
    ``tags`` requires the entry to carry **all** requested tags.

    Score = ``keyword_overlap + recency_weight``: the overlap count of query tokens
    vs the entry's searchable text dominates; recency only **tie-breaks** (bounded
    below one overlap unit). Survivors (overlap ≥ 1) are ranked score-desc, then
    ``created_at`` desc, then ``name`` asc (stable), and the top ``limit`` returned.
    """
    q_tokens = _tokens(query or "")
    want_type = _canon_type(type)
    want_role = role.strip().lower() if role and role.strip() else None
    want_tags = {t.strip().lower() for t in (tags or []) if t and t.strip()}
    now_aware = _aware(now)

    scored: list[tuple[float, float, str, int, Hit]] = []
    for idx, entry in enumerate(entries):
        if want_type is not None and _canon_type(entry.get("type")) != want_type:
            continue
        if want_role is not None:
            role_val = entry.get("role")
            if not role_val or str(role_val).strip().lower() != want_role:
                continue
        if want_tags:
            entry_tags = {str(t).strip().lower() for t in (entry.get("tags") or [])}
            if not want_tags <= entry_tags:
                continue
        overlap = len(q_tokens & _tokens(_entry_text(entry)))
        if overlap <= 0:
            continue
        score = float(overlap) + _recency_weight(entry.get("created_at"), now_aware)
        hit = Hit(
            name=str(entry.get("name") or ""),
            type=str(entry.get("type") or "—"),
            desc=str(entry.get("desc") or ""),
            link=str(entry.get("link") or ""),
            score=score,
        )
        # Sort key: score desc, then created_at desc, then name asc, then input order.
        scored.append((-score, _created_sort_key(entry), hit.name, idx, hit))

    scored.sort(key=lambda row: (row[0], row[1], row[2], row[3]))
    ranked = [row[4] for row in scored]
    if limit is not None and limit >= 0:
        ranked = ranked[:limit]
    return ranked
