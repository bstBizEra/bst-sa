"""USD→LAK FX rate cache (#226): pure decision core + a thin file-IO/clock shell.

Hardens the brittle BCEL scrape. A successful fetch is cached (rate + epoch
timestamp) to a machine-local XDG cache file; within the TTL the cached rate is
served without re-scraping; on a fetch failure the last-good cached rate is used
**before** falling back to ``LAST_KNOWN_RATE``. The decision core
(:func:`cache_status`, :func:`choose_rate`) is **pure with `now` injected** — no
``time.time()``, no real sleep; file IO + the real clock live in
:func:`resolve_rate`'s shell. ``exchange_rate`` / ``bcel_fetcher`` are untouched
(``LAST_KNOWN_RATE`` is imported read-only).
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from typing import TypeGuard

from bst_coffee.exchange_rate import LAST_KNOWN_RATE  # read-only reuse  # noqa: F401

# Default cache freshness window — the rate moves ~daily; 6h balances freshness
# vs re-scrape. Overridable via the [fx].ttl_seconds config (#222 forward-compat).
DEFAULT_TTL_SECONDS: float = 21600.0  # 6 hours


def _is_number(value: object) -> TypeGuard[float]:
    """True for a real int/float (``bool`` is an int subclass — excluded).

    Typed as a ``TypeGuard[float]`` so the cache-status / rate-choice guards narrow
    the ``Any | None`` dict reads to a number for the arithmetic that follows.
    """
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def cache_status(entry: dict | None, now: float, ttl_seconds: float) -> str:
    """``'fresh'`` | ``'stale'`` | ``'miss'`` for a cache entry at ``now`` — PURE.

    ``miss``: ``entry`` is ``None`` or malformed (missing ``rate``/``fetched_at``,
    non-numeric, or ``rate <= 0``). ``fresh``: ``now - fetched_at <= ttl_seconds``
    (inclusive at the boundary). ``stale``: older than the TTL. ``now`` /
    ``fetched_at`` are epoch seconds. No clock — ``now`` is passed in.
    """
    if not isinstance(entry, dict):
        return "miss"
    rate = entry.get("rate")
    fetched_at = entry.get("fetched_at")
    if not _is_number(rate) or rate <= 0 or not _is_number(fetched_at):
        return "miss"
    return "fresh" if (now - fetched_at) <= ttl_seconds else "stale"


def choose_rate(
    status: str,
    entry: dict | None,
    fetch_result: float | None,
    last_known: float,
) -> tuple[float, bool]:
    """Return ``(rate, should_persist)`` for the whole chain — PURE, total.

    ``fresh``                        → ``(entry['rate'], False)`` — no fetch/write.
    ``stale``/``miss`` + good fetch  → ``(fetch_result, True)``  — serve + persist.
    ``stale`` + failed fetch         → ``(entry['rate'], False)`` — last-good cached.
    ``miss``  + failed fetch         → ``(last_known,   False)``  — the constant.

    A ``fetch_result`` that is ``None`` or ``<= 0`` counts as a failure (mirrors
    ``get_usd_lak_rate``'s guard). ``entry`` is a valid dict whenever ``status`` is
    ``fresh``/``stale`` (guaranteed by :func:`cache_status`).
    """
    if status == "fresh":
        return float(entry["rate"]), False  # type: ignore[index]
    if _is_number(fetch_result) and fetch_result > 0:  # good fetch
        return float(fetch_result), True
    if status == "stale":
        return float(entry["rate"]), False  # type: ignore[index]
    return float(last_known), False  # miss + failed fetch


def read_cache(path: str) -> dict | None:
    """Read the cache JSON at ``path``; ``None`` on ANY error — fail-safe, never raises.

    A missing file, corrupt JSON, or a non-object payload all yield ``None`` (the
    field-level shape is validated by :func:`cache_status`). The impure read seam.
    """
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def write_cache(path: str, rate: float, fetched_at: float) -> None:
    """Atomically write ``{rate, fetched_at}`` to ``path`` — best-effort, never raises.

    Creates the parent dir, writes a temp file in the same dir, then ``os.replace``
    (atomic on POSIX). Any write error is **swallowed**: a broken/unwritable cache
    must never break a report (the rate is still returned by the caller).
    """
    try:
        parent = os.path.dirname(path) or "."
        os.makedirs(parent, exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"rate": float(rate), "fetched_at": float(fetched_at)}, fh)
        os.replace(tmp, path)
    except OSError:
        pass  # best-effort cache write — never fatal


def resolve_rate(
    *,
    fetcher: Callable[[], float],
    now: float,
    ttl_seconds: float,
    cache_path: str,
    last_known: float,
    force: bool = False,
) -> float:
    """Resolve the USD→LAK rate via the cache chain — the thin impure shell.

    Reads the cache, classifies it (:func:`cache_status`), and: if **fresh and not
    ``force``**, serves the cached rate WITHOUT calling ``fetcher``; otherwise calls
    ``fetcher`` (an exception or non-positive return is treated as a failed fetch),
    runs :func:`choose_rate`, and persists a good fetch atomically. ``force`` skips
    the fresh short-circuit (always scrape) but a failed forced fetch still falls
    back to the still-fresh cached rate. ``now`` / ``cache_path`` / ``fetcher`` are
    **injected** so this is deterministic in tests. Always returns ``float > 0``.
    """
    entry = read_cache(cache_path)
    status = cache_status(entry, now, ttl_seconds)
    if status == "fresh" and not force:
        rate, _ = choose_rate("fresh", entry, None, last_known)
        return rate
    try:
        fetch_result: float | None = fetcher()
    except Exception:  # noqa: BLE001  # contract: any fetcher failure is a failed fetch -> cache-chain fallback
        fetch_result = None
    # A forced refresh over a fresh cache acts like 'stale' for the chain: a good
    # fetch persists + serves, a failed fetch falls back to the (fresh) cached rate.
    chain_status = "stale" if (force and status == "fresh") else status
    rate, should_persist = choose_rate(chain_status, entry, fetch_result, last_known)
    if should_persist:
        write_cache(cache_path, rate, now)
    return rate
