"""Tests for #98 bst-coffee report CLI — direct main() calls, no subprocess."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from bst_coffee.cli import main
from bst_coffee.selling_price import DEFAULT_MARGIN, suggest_retail_price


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


# --- #218: --margin flag → suggested_retail_lak column --------------------
#
# lak_cost = 2.0 * 21500 * 1.15 = 49450.0 (fixed via --rate so the retail values
# are deterministic, no network).
_LAK_COST = 2.0 * 21500 * 1.15


def test_cli_margin_flag(tmp_path: Path) -> None:
    """--margin 0.5 → output CSV has suggested_retail_lak == 2 * lak_cost, exit 0."""
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    assert main(["report", "--in", str(src), "--out", str(out), "--rate", "21500", "--margin", "0.5"]) == 0
    with open(out, newline="") as fh:
        row = next(csv.DictReader(fh))
    assert float(row["lak_cost"]) == pytest.approx(_LAK_COST)
    assert float(row["suggested_retail_lak"]) == pytest.approx(2 * _LAK_COST)


def test_cli_default_margin(tmp_path: Path) -> None:
    """No --margin → column computed at DEFAULT_MARGIN (0.30)."""
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    assert main(["report", "--in", str(src), "--out", str(out), "--rate", "21500"]) == 0
    with open(out, newline="") as fh:
        row = next(csv.DictReader(fh))
    assert float(row["suggested_retail_lak"]) == pytest.approx(
        suggest_retail_price(_LAK_COST, DEFAULT_MARGIN)
    )


def test_cli_bad_margin_exit_1(tmp_path: Path, capsys) -> None:
    """--margin 1.5 → delegated ValueError → exit 1, Error: on stderr, --out not created."""
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    code = main(["report", "--in", str(src), "--out", str(out), "--margin", "1.5"])
    assert code == 1
    assert "Error:" in capsys.readouterr().err
    assert not out.exists()


def test_cli_non_float_margin_exit_2(tmp_path: Path) -> None:
    """--margin abc → argparse type error, exit 2."""
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    with pytest.raises(SystemExit) as exc:
        main(["report", "--in", str(src), "--out", str(out), "--margin", "abc"])
    assert exc.value.code == 2
