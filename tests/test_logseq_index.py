"""Tests for scripts/logseq_index.py (issue M3)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"


def _load_logseq_index():
    spec = importlib.util.spec_from_file_location(
        "logseq_index", SCRIPTS_DIR / "logseq_index.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


logseq_index = _load_logseq_index()


def _write(tmp_path: Path, rel: str, content: str) -> Path:
    p = tmp_path / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return p


def test_returns_list(tmp_path: Path) -> None:
    _write(tmp_path, "page.md", "# Hello\nsome content")
    result = logseq_index.index_vault(tmp_path)
    assert isinstance(result, list)


def test_entry_has_required_keys(tmp_path: Path) -> None:
    _write(tmp_path, "page.md", "# My Page\nword1 word2")
    result = logseq_index.index_vault(tmp_path)
    assert len(result) == 1
    entry = result[0]
    assert "title" in entry
    assert "path" in entry
    assert "word_count" in entry
    assert entry["title"] == "My Page"


def test_empty_vault_returns_empty_list(tmp_path: Path) -> None:
    result = logseq_index.index_vault(tmp_path)
    assert result == []


def test_non_md_files_excluded(tmp_path: Path) -> None:
    _write(tmp_path, "page.md", "# Keep\ncontent")
    _write(tmp_path, "image.png", "binary")
    _write(tmp_path, "notes.txt", "text file")
    result = logseq_index.index_vault(tmp_path)
    assert len(result) == 1
    assert result[0]["path"] == "page.md"


def test_word_count_accurate(tmp_path: Path) -> None:
    _write(tmp_path, "page.md", "one two three four five")
    result = logseq_index.index_vault(tmp_path)
    assert len(result) == 1
    assert result[0]["word_count"] == 5
