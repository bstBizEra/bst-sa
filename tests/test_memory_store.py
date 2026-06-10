"""Tests for M1 MemoryStore (issue #85)."""

from __future__ import annotations

import pytest
from bst_coffee.memory.store import MemoryRecord, MemoryStore


@pytest.fixture
def store() -> MemoryStore:
    return MemoryStore(":memory:")


def test_add_and_get_record(store: MemoryStore) -> None:
    rec = store.add("nonce-design", "One nonce per session.", source_task="#75")
    fetched = store.get("nonce-design")
    assert fetched is not None
    assert fetched.id == rec.id
    assert fetched.topic == "nonce-design"
    assert fetched.content == "One nonce per session."
    assert fetched.source_task == "#75"
    assert fetched.created_at == rec.created_at


def test_get_returns_none_for_missing_topic(store: MemoryStore) -> None:
    assert store.get("nonexistent") is None


def test_search_matches_topic_keyword(store: MemoryStore) -> None:
    store.add("nonce-replay", "Replay protection via Ed25519.", source_task="#75")
    store.add("unrelated", "Something else entirely.", source_task="#1")
    results = store.search("nonce")
    assert len(results) == 1
    assert results[0].topic == "nonce-replay"


def test_search_matches_content_keyword(store: MemoryStore) -> None:
    store.add("l0-enforcement", "Exit 2 blocks the tool call.", source_task="#65")
    results = store.search("blocks")
    assert len(results) == 1
    assert results[0].topic == "l0-enforcement"


def test_search_is_case_insensitive(store: MemoryStore) -> None:
    store.add("Hook Gate", "PreToolUse hook exits 0 on ALLOW.", source_task="#58")
    assert len(store.search("hook")) == 1
    assert len(store.search("HOOK")) == 1
    assert len(store.search("Hook")) == 1


def test_search_returns_empty_for_no_match(store: MemoryStore) -> None:
    store.add("some-topic", "some content", source_task="#1")
    assert store.search("zzznomatch") == []


def test_search_returns_multiple_results(store: MemoryStore) -> None:
    store.add("fnmatch-glob", "Glob patterns for bash_exec.", source_task="#70")
    store.add("fnmatch-edge", "Brackets are metacharacters.", source_task="#70")
    store.add("unrelated", "Nothing to see here.", source_task="#1")
    results = store.search("fnmatch")
    assert len(results) == 2
    topics = {r.topic for r in results}
    assert topics == {"fnmatch-glob", "fnmatch-edge"}


def test_all_returns_empty_on_fresh_store(store: MemoryStore) -> None:
    assert store.all() == []


def test_all_returns_all_records(store: MemoryStore) -> None:
    store.add("topic-a", "content-a", source_task="#1")
    store.add("topic-b", "content-b", source_task="#2")
    store.add("topic-c", "content-c", source_task="#3")
    records = store.all()
    assert len(records) == 3
    assert [r.topic for r in records] == ["topic-a", "topic-b", "topic-c"]
