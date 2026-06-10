"""Tests for src/bst_coffee/csv_io.py (issue #97)."""

from __future__ import annotations

from pathlib import Path

import pytest

from bst_coffee.csv_io import read_price_rows


def _csv(tmp_path: Path, name: str, content: str) -> Path:
    p = tmp_path / name
    p.write_text(content, encoding="utf-8")
    return p


def test_well_formed(tmp_path: Path) -> None:
    f = _csv(tmp_path, "prices.csv", "item,price_usd\ncoffee,4.50\ntea,2.75\n")
    rows = read_price_rows(f)
    assert len(rows) == 2
    assert rows[0]["item"] == "coffee"
    assert rows[0]["price_usd"] == 4.50
    assert rows[1]["price_usd"] == 2.75


def test_empty_csv(tmp_path: Path) -> None:
    f = _csv(tmp_path, "empty.csv", "item,price_usd\n")
    assert read_price_rows(f) == []


def test_missing_column(tmp_path: Path) -> None:
    f = _csv(tmp_path, "bad.csv", "item,cost\ncoffee,4.50\n")
    with pytest.raises(ValueError, match="price_usd"):
        read_price_rows(f)


def test_non_numeric_price(tmp_path: Path) -> None:
    f = _csv(tmp_path, "bad_price.csv", "item,price_usd\ncoffee,N/A\n")
    with pytest.raises(ValueError, match="row 0"):
        read_price_rows(f)


def test_extras_preserved(tmp_path: Path) -> None:
    f = _csv(tmp_path, "extras.csv", "item,price_usd,origin,stock\ncoffee,3.00,Brazil,50\n")
    rows = read_price_rows(f)
    assert rows[0]["origin"] == "Brazil"
    assert rows[0]["stock"] == "50"
    assert isinstance(rows[0]["price_usd"], float)
