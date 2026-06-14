"""Tests for the `bst-coffee quote` export build-up CLI (#228) — direct main() calls."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from bst_coffee.cli import main
from bst_coffee.exchange_rate import LAST_KNOWN_RATE
from bst_coffee.export_cost import cost_breakdown, default_export_params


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
