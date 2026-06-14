"""Tests for the `bst-coffee quote` export build-up CLI (#228) — direct main() calls."""

from __future__ import annotations

import csv
from dataclasses import replace
from pathlib import Path

import pytest

from bst_coffee.cli import main
from bst_coffee.exchange_rate import LAST_KNOWN_RATE
from bst_coffee.export_cost import cost_breakdown, default_export_params

# Every line item the CSV must carry, in cost_breakdown's first-seen order (#235).
_BREAKDOWN_KEYS = [
    "raw", "wet", "hulling", "grading", "processing_total", "pre_reject",
    "reject_adjusted", "packaging", "warehousing", "exw_cost_base", "exw",
    "inland", "clearance", "docs", "border", "transit", "thc",
    "fob_before_levy", "export_levy", "fob",
]


def _read_one_row(path: Path) -> dict:
    """Read a one-data-row CSV back into a dict (header → cell string)."""
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 1, f"expected exactly one data row, got {len(rows)}"
    return rows[0]


@pytest.fixture(autouse=True)
def _isolate(tmp_path: Path, monkeypatch) -> None:
    """Isolate from an ambient ./bst-coffee.toml and the real FX cache (#222/#226)."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg-cache"))


def _green_default_bd(farm_gate_usd: float) -> dict:
    return cost_breakdown(farm_gate_usd, default_export_params("green", "arabica"))


def test_quote_usd_no_fx(capsys) -> None:
    """--currency USD → no FX line; EXW/FOB from the default params."""
    code = main(["quote", "--entry", "green", "--type", "arabica", "--currency", "USD", "--farm-gate", "2.0"])
    assert code == 0
    out = capsys.readouterr().out
    bd = _green_default_bd(2.0)
    assert f"EXW: {bd['exw']:.4f} USD/kg" in out
    assert f"FOB: {bd['fob']:.4f} USD/kg" in out
    assert "FX rate" not in out


def test_quote_lak_fx_rate_printed(capsys) -> None:
    """--currency LAK --rate R → farm_gate_usd = farm_gate / R, and R is printed."""
    code = main(["quote", "--entry", "green", "--type", "arabica", "--currency", "LAK", "--rate", "10000", "--farm-gate", "20000"])
    assert code == 0
    out = capsys.readouterr().out
    assert "FX rate (USD→LAK): 10000.0 (explicit --rate)" in out
    bd = _green_default_bd(2.0)  # 20000 / 10000 = 2.0 USD/kg
    assert f"EXW: {bd['exw']:.4f} USD/kg" in out


def test_quote_lak_is_default_currency(capsys) -> None:
    """No --currency → LAK; no rate flag → last-known default rate, printed."""
    code = main(["quote", "--entry", "green", "--type", "arabica", "--farm-gate", "21500"])
    assert code == 0
    assert f"FX rate (USD→LAK): {LAST_KNOWN_RATE} (last-known default)" in capsys.readouterr().out


def test_quote_margin_flag_override(capsys) -> None:
    """A CLI flag (--margin) overrides the default in the resolved params."""
    main(["quote", "--entry", "green", "--type", "arabica", "--currency", "USD", "--farm-gate", "2.0", "--margin", "0.5"])
    out = capsys.readouterr().out
    expected = cost_breakdown(2.0, replace(default_export_params("green", "arabica"), margin=0.5))
    assert f"EXW: {expected['exw']:.4f} USD/kg" in out


def test_quote_config_applied(capsys, tmp_path: Path) -> None:
    """[export] config is applied when no flag overrides it."""
    (tmp_path / "cfg.toml").write_text("[export]\nmargin = 0.4\n")
    main([
        "quote", "--entry", "green", "--type", "arabica", "--currency", "USD",
        "--farm-gate", "2.0", "--config", str(tmp_path / "cfg.toml"),
    ])
    out = capsys.readouterr().out
    expected = cost_breakdown(2.0, replace(default_export_params("green", "arabica"), margin=0.4))
    assert f"EXW: {expected['exw']:.4f} USD/kg" in out


def test_quote_levy_warning_when_zero(capsys) -> None:
    main(["quote", "--entry", "green", "--type", "arabica", "--currency", "USD", "--farm-gate", "2.0"])
    err = capsys.readouterr().err
    assert "export levy assumed 0%" in err
    assert "Lao Customs" in err


def test_quote_no_levy_warning_when_set(capsys) -> None:
    main(["quote", "--entry", "green", "--type", "arabica", "--currency", "USD", "--farm-gate", "2.0", "--export-levy-pct", "0.1"])
    assert "export levy assumed 0%" not in capsys.readouterr().err


def test_quote_per_mt_and_container_and_total(capsys) -> None:
    main(["quote", "--entry", "green", "--type", "arabica", "--currency", "USD", "--farm-gate", "2.0", "--qty-mt", "19.2"])
    out = capsys.readouterr().out
    assert "USD/MT" in out and "USD/container" in out and "USD total" in out


def test_quote_missing_entry_exit_2() -> None:
    with pytest.raises(SystemExit) as exc:
        main(["quote", "--type", "arabica", "--currency", "USD", "--farm-gate", "2.0"])
    assert exc.value.code == 2


def test_quote_missing_farm_gate_exit_2() -> None:
    with pytest.raises(SystemExit) as exc:
        main(["quote", "--entry", "green", "--type", "arabica"])
    assert exc.value.code == 2


def test_quote_bad_value_exit_1(capsys) -> None:
    """conversion_ratio <= 0 → ExportParams ValueError → exit 1."""
    code = main(["quote", "--entry", "green", "--type", "arabica", "--currency", "USD", "--farm-gate", "2.0", "--conversion-ratio", "0"])
    assert code == 1
    assert "Error:" in capsys.readouterr().err


def test_quote_zero_rate_exit_1(capsys) -> None:
    """--currency LAK --rate 0 → division by zero handled → exit 1, not a crash."""
    code = main(["quote", "--entry", "green", "--type", "arabica", "--currency", "LAK", "--rate", "0", "--farm-gate", "20000"])
    assert code == 1
    assert "Error:" in capsys.readouterr().err


# --- P2 (#235): --out itemized-breakdown CSV ---------------------------------


def test_quote_out_writes_full_breakdown_csv(capsys, tmp_path: Path) -> None:
    """--out writes a one-row CSV carrying the context + every line item, exact values.

    parchment/arabica, --currency USD --farm-gate 2 with the default stack: the CSV's
    cost-breakdown columns equal cost_breakdown(2.0, default_export_params(...)) value
    for value (floats round-trip via str()), and the stdout EXW/FOB print is unchanged.
    """
    out_csv = tmp_path / "quote.csv"
    code = main([
        "quote", "--entry", "parchment", "--type", "arabica",
        "--currency", "USD", "--farm-gate", "2", "--out", str(out_csv),
    ])
    assert code == 0

    expected = cost_breakdown(2.0, default_export_params("parchment", "arabica"))
    # stdout is the SAME EXW/FOB output as without --out (coexists).
    out = capsys.readouterr().out
    assert f"EXW: {expected['exw']:.4f} USD/kg" in out
    assert f"FOB: {expected['fob']:.4f} USD/kg" in out

    assert out_csv.exists()
    row = _read_one_row(out_csv)
    # Context columns come first.
    assert row["entry"] == "parchment"
    assert row["coffee_type"] == "arabica"
    assert float(row["farm_gate"]) == 2.0
    assert row["currency"] == "USD"
    assert row["fx_rate_used"] == ""  # USD price → no FX rate used
    assert "qty" not in row  # no --qty given
    # Every line item present with the exact model value.
    for key in _BREAKDOWN_KEYS:
        assert float(row[key]) == expected[key], key
    # Header order: context first, then the breakdown keys verbatim.
    assert list(row.keys()) == [
        "entry", "coffee_type", "farm_gate", "currency", "fx_rate_used",
    ] + _BREAKDOWN_KEYS


def test_quote_out_lak_records_fx_rate_and_qty(tmp_path: Path) -> None:
    """A LAK price records the resolved fx_rate_used; --qty adds the qty column."""
    out_csv = tmp_path / "q.csv"
    code = main([
        "quote", "--entry", "green", "--type", "arabica", "--currency", "LAK",
        "--rate", "10000", "--farm-gate", "20000", "--qty-kg", "19200",
        "--out", str(out_csv),
    ])
    assert code == 0
    row = _read_one_row(out_csv)
    assert float(row["fx_rate_used"]) == 10000.0
    assert float(row["qty"]) == 19200.0
    expected = cost_breakdown(2.0, default_export_params("green", "arabica"))  # 20000/10000
    assert float(row["fob"]) == expected["fob"]


def test_quote_without_out_writes_no_file(capsys, tmp_path: Path) -> None:
    """No --out → stdout unchanged and NOT a single file is written to the CWD."""
    before = set(tmp_path.iterdir())
    code = main(["quote", "--entry", "green", "--type", "arabica", "--currency", "USD", "--farm-gate", "2.0"])
    assert code == 0
    out = capsys.readouterr().out
    bd = _green_default_bd(2.0)
    assert f"EXW: {bd['exw']:.4f} USD/kg" in out
    assert f"FOB: {bd['fob']:.4f} USD/kg" in out
    # The autouse fixture chdir'd into tmp_path; nothing new should appear.
    assert set(tmp_path.iterdir()) == before
