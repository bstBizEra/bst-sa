"""Tests for the FX rate cache (#226) — pure decision core + injected-clock shell.

Every cache-touching test injects a tmp cache path and an explicit ``now`` — the
real ``~/.cache`` is never read/written and there is no real sleep.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bst_coffee.fx_cache import (
    DEFAULT_TTL_SECONDS,
    cache_status,
    choose_rate,
    read_cache,
    resolve_rate,
    write_cache,
)

_TTL = 3600.0
_NOW = 1_000_000.0


def test_default_ttl_is_6h() -> None:
    assert DEFAULT_TTL_SECONDS == 21600.0


# --- cache_status (pure, clock injected) ----------------------------------


def test_cache_status_fresh() -> None:
    assert (
        cache_status({"rate": 21750.0, "fetched_at": _NOW - 10}, _NOW, _TTL) == "fresh"
    )


def test_cache_status_at_ttl_boundary_is_fresh() -> None:
    """Exactly at the TTL boundary is inclusive → fresh."""
    assert (
        cache_status({"rate": 21750.0, "fetched_at": _NOW - _TTL}, _NOW, _TTL)
        == "fresh"
    )


def test_cache_status_stale() -> None:
    assert (
        cache_status({"rate": 21750.0, "fetched_at": _NOW - _TTL - 1}, _NOW, _TTL)
        == "stale"
    )


def test_cache_status_none_is_miss() -> None:
    assert cache_status(None, _NOW, _TTL) == "miss"


@pytest.mark.parametrize(
    "entry",
    [
        {},
        {"rate": 21750.0},  # missing fetched_at
        {"fetched_at": _NOW},  # missing rate
        {"rate": 0, "fetched_at": _NOW},  # non-positive rate
        {"rate": -5, "fetched_at": _NOW},
        {"rate": "x", "fetched_at": _NOW},  # non-numeric rate
        {"rate": True, "fetched_at": _NOW},  # bool is not a rate
        {"rate": 21750.0, "fetched_at": "soon"},  # non-numeric fetched_at
    ],
)
def test_cache_status_malformed_is_miss(entry: dict) -> None:
    assert cache_status(entry, _NOW, _TTL) == "miss"


# --- choose_rate (pure) — all five rows ------------------------------------


def test_choose_rate_fresh() -> None:
    assert choose_rate("fresh", {"rate": 21750.0}, None, 21500.0) == (21750.0, False)


def test_choose_rate_stale_good_fetch() -> None:
    assert choose_rate("stale", {"rate": 21750.0}, 21900.0, 21500.0) == (21900.0, True)


def test_choose_rate_miss_good_fetch() -> None:
    assert choose_rate("miss", None, 21900.0, 21500.0) == (21900.0, True)


def test_choose_rate_stale_failed_fetch() -> None:
    assert choose_rate("stale", {"rate": 21750.0}, None, 21500.0) == (21750.0, False)


def test_choose_rate_miss_failed_fetch() -> None:
    assert choose_rate("miss", None, None, 21500.0) == (21500.0, False)


@pytest.mark.parametrize("bad", [None, 0, -1, 0.0])
def test_choose_rate_nonpositive_fetch_is_failure(bad: object) -> None:
    """fetch_result None/<=0 counts as a failure → last-good (stale) / constant (miss)."""
    assert choose_rate("stale", {"rate": 21750.0}, bad, 21500.0) == (21750.0, False)
    assert choose_rate("miss", None, bad, 21500.0) == (21500.0, False)


# --- read_cache / write_cache (IO, fail-safe) ------------------------------


def test_read_cache_missing_is_none(tmp_path: Path) -> None:
    assert read_cache(str(tmp_path / "nope.json")) is None


def test_read_cache_corrupt_is_none(tmp_path: Path) -> None:
    p = tmp_path / "c.json"
    p.write_text("{not json", encoding="utf-8")
    assert read_cache(str(p)) is None


def test_read_cache_valid(tmp_path: Path) -> None:
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"rate": 21750.0, "fetched_at": 123.0}), encoding="utf-8")
    assert read_cache(str(p)) == {"rate": 21750.0, "fetched_at": 123.0}


def test_write_cache_round_trip_and_creates_parent(tmp_path: Path) -> None:
    p = tmp_path / "sub" / "dir" / "c.json"  # parent dirs don't exist yet
    write_cache(str(p), 21800.0, 456.0)
    assert read_cache(str(p)) == {"rate": 21800.0, "fetched_at": 456.0}


def test_write_cache_unwritable_is_swallowed(tmp_path: Path) -> None:
    """A path whose parent is a FILE → makedirs/write fails; write_cache swallows it."""
    afile = tmp_path / "afile"
    afile.write_text("x", encoding="utf-8")
    target = str(afile / "c.json")  # 'afile' is a file → invalid parent dir
    write_cache(target, 21800.0, 456.0)  # must not raise
    assert read_cache(target) is None


# --- resolve_rate chain (injected now + tmp cache + counting fetcher) ------


class _CountingFetcher:
    def __init__(self, result: float | None = None, raises: bool = False) -> None:
        self.result = result
        self.raises = raises
        self.calls = 0

    def __call__(self) -> float:
        self.calls += 1
        if self.raises:
            raise RuntimeError("fetch failed")
        return self.result  # type: ignore[return-value]


def _cache_file(tmp_path: Path) -> str:
    return str(tmp_path / "usd_lak_rate.json")


def test_resolve_fresh_not_forced_serves_cache_no_fetch(tmp_path: Path) -> None:
    path = _cache_file(tmp_path)
    write_cache(path, 21750.0, _NOW - 10)  # fresh
    fetcher = _CountingFetcher(99999.0)
    rate = resolve_rate(
        fetcher=fetcher, now=_NOW, ttl_seconds=_TTL, cache_path=path, last_known=21500.0
    )
    assert rate == 21750.0
    assert fetcher.calls == 0  # fresh short-circuit — no scrape


def test_resolve_fresh_forced_fetches_and_updates(tmp_path: Path) -> None:
    path = _cache_file(tmp_path)
    write_cache(path, 21750.0, _NOW - 10)  # fresh
    fetcher = _CountingFetcher(21900.0)
    rate = resolve_rate(
        fetcher=fetcher,
        now=_NOW,
        ttl_seconds=_TTL,
        cache_path=path,
        last_known=21500.0,
        force=True,
    )
    assert rate == 21900.0
    assert fetcher.calls == 1
    assert read_cache(path) == {"rate": 21900.0, "fetched_at": _NOW}


def test_resolve_stale_success_fetches_and_writes(tmp_path: Path) -> None:
    path = _cache_file(tmp_path)
    write_cache(path, 21750.0, _NOW - _TTL - 100)  # stale
    fetcher = _CountingFetcher(21900.0)
    rate = resolve_rate(
        fetcher=fetcher, now=_NOW, ttl_seconds=_TTL, cache_path=path, last_known=21500.0
    )
    assert rate == 21900.0
    assert fetcher.calls == 1
    assert read_cache(path) == {"rate": 21900.0, "fetched_at": _NOW}


def test_resolve_stale_failure_serves_last_good(tmp_path: Path) -> None:
    path = _cache_file(tmp_path)
    write_cache(path, 21750.0, _NOW - _TTL - 100)  # stale
    fetcher = _CountingFetcher(raises=True)
    rate = resolve_rate(
        fetcher=fetcher, now=_NOW, ttl_seconds=_TTL, cache_path=path, last_known=21500.0
    )
    assert rate == 21750.0  # last-good cached, NOT the constant
    assert read_cache(path)["rate"] == 21750.0  # unchanged (no persist on failure)


def test_resolve_miss_success_writes(tmp_path: Path) -> None:
    path = _cache_file(tmp_path)  # no file → miss
    fetcher = _CountingFetcher(21900.0)
    rate = resolve_rate(
        fetcher=fetcher, now=_NOW, ttl_seconds=_TTL, cache_path=path, last_known=21500.0
    )
    assert rate == 21900.0
    assert read_cache(path) == {"rate": 21900.0, "fetched_at": _NOW}


def test_resolve_miss_failure_uses_last_known(tmp_path: Path) -> None:
    path = _cache_file(tmp_path)  # no file → miss
    fetcher = _CountingFetcher(raises=True)
    rate = resolve_rate(
        fetcher=fetcher, now=_NOW, ttl_seconds=_TTL, cache_path=path, last_known=21500.0
    )
    assert rate == 21500.0
    assert read_cache(path) is None  # nothing persisted


def test_resolve_unwritable_cache_still_returns_rate(tmp_path: Path) -> None:
    """miss + good fetch → should_persist, but the cache parent is a FILE → the
    swallowed write must not stop resolve_rate from returning the fetched rate."""
    afile = tmp_path / "afile"
    afile.write_text("x", encoding="utf-8")
    path = str(afile / "usd_lak_rate.json")
    fetcher = _CountingFetcher(21900.0)
    rate = resolve_rate(
        fetcher=fetcher, now=_NOW, ttl_seconds=_TTL, cache_path=path, last_known=21500.0
    )
    assert rate == 21900.0
