"""Tests for M2 MCP server tool handlers (issue #86)."""

from __future__ import annotations

import pytest

import bst_coffee.memory.mcp_server as mcp_mod
from bst_coffee.memory.store import MemoryStore


@pytest.fixture(autouse=True)
def fresh_store(monkeypatch: pytest.MonkeyPatch) -> MemoryStore:
    store = MemoryStore(":memory:")
    monkeypatch.setattr(mcp_mod, "_STORE", store)
    return store


def test_remember_returns_dict_with_required_fields(fresh_store: MemoryStore) -> None:
    result = mcp_mod.remember("test-topic", "test content", "#86")
    assert result["topic"] == "test-topic"
    assert result["content"] == "test content"
    assert result["source_task"] == "#86"
    assert "id" in result
    assert "created_at" in result


def test_remember_default_source_task(fresh_store: MemoryStore) -> None:
    result = mcp_mod.remember("no-source", "just content")
    assert result["source_task"] == ""


def test_recall_returns_stored_record(fresh_store: MemoryStore) -> None:
    mcp_mod.remember("recall-test", "some content", "#86")
    result = mcp_mod.recall("recall-test")
    assert result is not None
    assert result["topic"] == "recall-test"
    assert result["content"] == "some content"


def test_recall_returns_none_for_missing_topic(fresh_store: MemoryStore) -> None:
    assert mcp_mod.recall("nonexistent") is None


def test_search_memory_returns_matching_records(fresh_store: MemoryStore) -> None:
    mcp_mod.remember("scope-creep", "definition of scope creep", "#86")
    mcp_mod.remember("unrelated", "nothing here", "#1")
    results = mcp_mod.search_memory("scope creep")
    assert len(results) == 1
    assert results[0]["topic"] == "scope-creep"


def test_search_memory_returns_empty_list_on_no_match(fresh_store: MemoryStore) -> None:
    mcp_mod.remember("topic-a", "content-a", "#1")
    assert mcp_mod.search_memory("zzznomatch") == []


def test_search_memory_returns_all_matches(fresh_store: MemoryStore) -> None:
    mcp_mod.remember("l0-gate", "hook gate design", "#65")
    mcp_mod.remember("l0-shim", "shim validates manifest", "#70")
    mcp_mod.remember("unrelated", "nothing", "#1")
    results = mcp_mod.search_memory("l0")
    assert len(results) == 2
    topics = {r["topic"] for r in results}
    assert topics == {"l0-gate", "l0-shim"}


def test_search_memory_is_case_insensitive(fresh_store: MemoryStore) -> None:
    mcp_mod.remember("Hook-Gate", "PreToolUse exit 2.", "#65")
    assert len(mcp_mod.search_memory("hook")) == 1
    assert len(mcp_mod.search_memory("HOOK")) == 1
