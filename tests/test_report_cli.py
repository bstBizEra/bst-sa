"""Tests for #98 bst-coffee report CLI — direct main() calls, no subprocess."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from bst_coffee.cli import main


def _csv(tmp_path: Path, lines: list[str]) -> Path:
    p = tmp_path / "in.csv"
    p.write_text("\n".join(lines))
    return p


def test_golden_path(tmp_path: Path, capsys) -> None:
    """Valid input → exit 0, parseable output CSV, stdout summary."""
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos", "3.0,Brazil"])
    out = tmp_path / "out.csv"
    code = main(["report", "--in", str(src), "--out", str(out)])
    assert code == 0
    with open(out, newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 2
    assert all("lak_cost" in r for r in rows)
    assert f"Wrote 2 rows to {out}" in capsys.readouterr().out


def test_missing_input_exits_2(tmp_path: Path) -> None:
    """Nonexistent --in → argparse usage error, exit 2."""
    with pytest.raises(SystemExit) as exc:
        main(["report", "--in", str(tmp_path / "nope.csv"), "--out", str(tmp_path / "o.csv")])
    assert exc.value.code == 2


def test_bad_csv_exits_1(tmp_path: Path, capsys) -> None:
    """Non-numeric price_usd → exit 1, Error: on stderr, --out not created."""
    src = _csv(tmp_path, ["price_usd,origin", "abc,Mars"])
    out = tmp_path / "out.csv"
    code = main(["report", "--in", str(src), "--out", str(out)])
    assert code == 1
    assert "Error:" in capsys.readouterr().err
    assert not out.exists()


def test_rate_override(tmp_path: Path) -> None:
    """--rate 21500 reflected: lak_cost = 2.0 * 21500 * 1.15 = 49450.0."""
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    assert main(["report", "--in", str(src), "--out", str(out), "--rate", "21500"]) == 0
    with open(out, newline="") as fh:
        row = next(csv.DictReader(fh))
    assert float(row["lak_cost"]) == pytest.approx(49450.0)


def test_help_exits_0() -> None:
    """--help prints usage and exits 0."""
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
