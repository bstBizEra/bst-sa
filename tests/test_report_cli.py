"""Tests for #98 bst-coffee report CLI — direct main() calls, no subprocess."""

from __future__ import annotations

import csv
import json
from dataclasses import replace
from pathlib import Path

import pytest

from bst_coffee.cli import main
from bst_coffee.coffee_cost import LandedRates, calculate_lak_cost, default_landed_rates
from bst_coffee.selling_price import DEFAULT_MARGIN, suggest_retail_price


@pytest.fixture(autouse=True)
def _isolate_cwd(tmp_path: Path, monkeypatch) -> None:
    """Isolate EVERY report CLI test from ambient machine state.

    #222 Directive 1 — run in a tmp cwd so a stray local ``./bst-coffee.toml``
    (config auto-discovery) can't leak. #226 — point ``$XDG_CACHE_HOME`` at a fresh
    empty tmp dir so the FX cache starts as a **miss** (existing ``--live-rate``
    tests still fetch) and the real ``~/.cache`` is never touched.
    """
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg-cache"))


def _fx_cache_file(tmp_path: Path) -> Path:
    """The FX cache path the CLI resolves from the tmp $XDG_CACHE_HOME above."""
    return tmp_path / "xdg-cache" / "bst-coffee" / "usd_lak_rate.json"


def _write_fresh_cache(tmp_path: Path, rate: float) -> None:
    """Seed a fresh (just-now) FX cache entry the CLI will treat as within TTL."""
    import time

    p = _fx_cache_file(tmp_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"rate": rate, "fetched_at": time.time()}))


def _csv(tmp_path: Path, lines: list[str]) -> Path:
    p = tmp_path / "in.csv"
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


def _read_row(out: Path) -> dict:
    with open(out, newline="") as fh:
        return next(csv.DictReader(fh))


def _toml(tmp_path: Path, body: str, name: str = "cfg.toml") -> Path:
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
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
        main(
            [
                "report",
                "--in",
                str(tmp_path / "nope.csv"),
                "--out",
                str(tmp_path / "o.csv"),
            ]
        )
    assert exc.value.code == 2


def test_bad_csv_exits_1(tmp_path: Path, capsys) -> None:
    """Non-numeric price_usd → exit 1, Error: on stderr, --out not created."""
    src = _csv(tmp_path, ["price_usd,origin", "abc,Mars"])
    out = tmp_path / "out.csv"
    code = main(["report", "--in", str(src), "--out", str(out)])
    assert code == 1
    assert "Error:" in capsys.readouterr().err
    assert not out.exists()


def test_rate_override_flagless_is_itemized_green(tmp_path: Path) -> None:
    """#220 default flip: flagless `report` uses the itemized GREEN default, not ×1.15.

    (Was the prior flagless→×1.15 test; `--rate` only fixes the FX rate.)
    """
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    assert main(["report", "--in", str(src), "--out", str(out), "--rate", "21500"]) == 0
    with open(out, newline="") as fh:
        row = next(csv.DictReader(fh))
    expected = calculate_lak_cost(2.0, 21500, default_landed_rates("green"))
    assert float(row["lak_cost"]) == pytest.approx(expected)
    # And it is NOT the legacy ×1.15 placeholder value.
    assert float(row["lak_cost"]) != pytest.approx(2.0 * 21500 * 1.15)


def test_help_exits_0() -> None:
    """--help prints usage and exits 0."""
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0


# --- #218: --margin flag → suggested_retail_lak column --------------------
#
# lak_cost is the itemized GREEN-default landed cost (#220 flip), computed from the
# model so the retail values are deterministic and model-robust (--rate fixes FX).
def _green_lak(rate: float) -> float:
    return calculate_lak_cost(2.0, rate, default_landed_rates("green"))


def test_cli_margin_flag(tmp_path: Path) -> None:
    """--margin 0.5 → output CSV has suggested_retail_lak == 2 * lak_cost, exit 0."""
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    assert (
        main(
            [
                "report",
                "--in",
                str(src),
                "--out",
                str(out),
                "--rate",
                "21500",
                "--margin",
                "0.5",
            ]
        )
        == 0
    )
    with open(out, newline="") as fh:
        row = next(csv.DictReader(fh))
    assert float(row["lak_cost"]) == pytest.approx(_green_lak(21500))
    assert float(row["suggested_retail_lak"]) == pytest.approx(2 * _green_lak(21500))


def test_cli_default_margin(tmp_path: Path) -> None:
    """No --margin → column computed at DEFAULT_MARGIN (0.30) over the itemized lak_cost."""
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    assert main(["report", "--in", str(src), "--out", str(out), "--rate", "21500"]) == 0
    with open(out, newline="") as fh:
        row = next(csv.DictReader(fh))
    assert float(row["suggested_retail_lak"]) == pytest.approx(
        suggest_retail_price(_green_lak(21500), DEFAULT_MARGIN)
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


# --- #220: itemized landed-cost flags (--coffee-type + rate overrides) -----


def test_cli_coffee_type_roasted(tmp_path: Path) -> None:
    """--coffee-type roasted uses the roasted duty default (> green landed cost)."""
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    assert (
        main(
            [
                "report",
                "--in",
                str(src),
                "--out",
                str(out),
                "--rate",
                "21500",
                "--coffee-type",
                "roasted",
            ]
        )
        == 0
    )
    with open(out, newline="") as fh:
        row = next(csv.DictReader(fh))
    assert float(row["lak_cost"]) == pytest.approx(
        calculate_lak_cost(2.0, 21500, default_landed_rates("roasted"))
    )
    assert float(row["lak_cost"]) > _green_lak(21500)  # roasted duty 0.20 > green 0.05


def test_cli_all_rate_flags_match_model(tmp_path: Path) -> None:
    """All explicit rate flags → output lak_cost matches the LandedRates model exactly."""
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    code = main(
        [
            "report",
            "--in",
            str(src),
            "--out",
            str(out),
            "--rate",
            "2",
            "--freight",
            "16",
            "--insurance-pct",
            "0.25",
            "--duty-pct",
            "0.5",
            "--vat-pct",
            "0.25",
            "--handling",
            "0.5",
        ]
    )
    assert code == 0
    with open(out, newline="") as fh:
        row = next(csv.DictReader(fh))
    rates = LandedRates(
        freight_usd=16, insurance_pct=0.25, duty_pct=0.5, vat_pct=0.25, handling_usd=0.5
    )
    assert float(row["lak_cost"]) == pytest.approx(calculate_lak_cost(2.0, 2, rates))


def test_cli_duty_pct_overrides_type(tmp_path: Path) -> None:
    """--duty-pct overrides the --coffee-type duty default (other defaults intact)."""
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    assert (
        main(
            [
                "report",
                "--in",
                str(src),
                "--out",
                str(out),
                "--rate",
                "21500",
                "--coffee-type",
                "roasted",
                "--duty-pct",
                "0.05",
            ]
        )
        == 0
    )
    with open(out, newline="") as fh:
        row = next(csv.DictReader(fh))
    overridden = replace(default_landed_rates("roasted"), duty_pct=0.05)
    assert float(row["lak_cost"]) == pytest.approx(
        calculate_lak_cost(2.0, 21500, overridden)
    )


def test_cli_invalid_rate_exit_1(tmp_path: Path, capsys) -> None:
    """A rate flag outside [0,1) → LandedRates ValueError → exit 1, Error:, --out not created."""
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    code = main(["report", "--in", str(src), "--out", str(out), "--duty-pct", "1.5"])
    assert code == 1
    assert "Error:" in capsys.readouterr().err
    assert not out.exists()


def test_cli_non_float_rate_exit_2(tmp_path: Path) -> None:
    """--vat-pct abc → argparse type error, exit 2."""
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    with pytest.raises(SystemExit) as exc:
        main(["report", "--in", str(src), "--out", str(out), "--vat-pct", "abc"])
    assert exc.value.code == 2


# --- #222: TOML rates config (--config + ./bst-coffee.toml discovery) ------


def test_cli_config_reflected(tmp_path: Path) -> None:
    """--config <toml>: [report].coffee_type + [landed] rates reflected in output."""
    cfg = _toml(
        tmp_path, '[report]\ncoffee_type = "roasted"\n[landed]\nduty_pct = 0.07\n'
    )
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    assert (
        main(
            [
                "report",
                "--in",
                str(src),
                "--out",
                str(out),
                "--rate",
                "21500",
                "--config",
                str(cfg),
            ]
        )
        == 0
    )
    expected = replace(default_landed_rates("roasted"), duty_pct=0.07)
    assert float(_read_row(out)["lak_cost"]) == pytest.approx(
        calculate_lak_cost(2.0, 21500, expected)
    )


def test_cli_flag_overrides_config(tmp_path: Path) -> None:
    """A CLI flag wins over the config value (config duty 0.05, --duty-pct 0.2 → 0.2)."""
    cfg = _toml(tmp_path, "[landed]\nduty_pct = 0.05\n")
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    assert (
        main(
            [
                "report",
                "--in",
                str(src),
                "--out",
                str(out),
                "--rate",
                "21500",
                "--config",
                str(cfg),
                "--duty-pct",
                "0.2",
            ]
        )
        == 0
    )
    expected = replace(default_landed_rates("green"), duty_pct=0.2)
    assert float(_read_row(out)["lak_cost"]) == pytest.approx(
        calculate_lak_cost(2.0, 21500, expected)
    )


def test_cli_config_missing_exit_2(tmp_path: Path) -> None:
    """An explicit --config that doesn't exist → usage error, exit 2."""
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    with pytest.raises(SystemExit) as exc:
        main(
            [
                "report",
                "--in",
                str(src),
                "--out",
                str(out),
                "--config",
                str(tmp_path / "nope.toml"),
            ]
        )
    assert exc.value.code == 2


def test_cli_malformed_toml_exit_1(tmp_path: Path, capsys) -> None:
    """Malformed TOML → exit 1 with a clear Error:, --out not created."""
    cfg = _toml(tmp_path, "[unclosed table\n")
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    code = main(["report", "--in", str(src), "--out", str(out), "--config", str(cfg)])
    assert code == 1
    assert "Error:" in capsys.readouterr().err
    assert not out.exists()


def test_cli_no_config_uses_220_defaults(tmp_path: Path) -> None:
    """No --config and no ./bst-coffee.toml in the tmp cwd → the #220 green defaults."""
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    assert main(["report", "--in", str(src), "--out", str(out), "--rate", "21500"]) == 0
    assert float(_read_row(out)["lak_cost"]) == pytest.approx(
        calculate_lak_cost(2.0, 21500, default_landed_rates("green"))
    )


def test_cli_auto_discovers_cwd_config(tmp_path: Path) -> None:
    """A ./bst-coffee.toml in the (tmp) cwd is auto-discovered and applied."""
    (tmp_path / "bst-coffee.toml").write_text(
        "[landed]\nduty_pct = 0.09\n", encoding="utf-8"
    )
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    assert main(["report", "--in", str(src), "--out", str(out), "--rate", "21500"]) == 0
    expected = replace(default_landed_rates("green"), duty_pct=0.09)
    assert float(_read_row(out)["lak_cost"]) == pytest.approx(
        calculate_lak_cost(2.0, 21500, expected)
    )


def test_cli_unknown_config_key_exit_1(tmp_path: Path, capsys) -> None:
    """An unknown [landed] key via --config → exit 1 with a clear Error:."""
    cfg = _toml(tmp_path, "[landed]\nduty_pec = 0.5\n")
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    code = main(["report", "--in", str(src), "--out", str(out), "--config", str(cfg)])
    assert code == 1
    assert "Error:" in capsys.readouterr().err
    assert not out.exists()


# --- #226: FX rate cache (--rate bypass / --live-rate cache-aware / --refresh-rate) ---


class _FetcherSpy:
    """A counting stand-in for bcel_fetcher (called with no args by the CLI shell)."""

    def __init__(self, result: float) -> None:
        self.result = result
        self.calls = 0

    def __call__(self, *args: object, **kwargs: object) -> float:
        self.calls += 1
        return self.result


def test_cli_rate_bypasses_cache_and_fetch(tmp_path: Path, monkeypatch) -> None:
    """--rate X → use X verbatim; no fetch, no cache file written."""
    spy = _FetcherSpy(99999.0)
    monkeypatch.setattr("bst_coffee.cli.bcel_fetcher", spy)
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    assert main(["report", "--in", str(src), "--out", str(out), "--rate", "20000"]) == 0
    assert float(_read_row(out)["lak_cost"]) == pytest.approx(
        calculate_lak_cost(2.0, 20000, default_landed_rates("green"))
    )
    assert spy.calls == 0
    assert not _fx_cache_file(tmp_path).exists()


def test_cli_live_rate_serves_fresh_cache(tmp_path: Path, monkeypatch) -> None:
    """--live-rate with a fresh cache → serves the cached rate, fetcher NOT called."""
    _write_fresh_cache(tmp_path, 21750.0)
    spy = _FetcherSpy(99999.0)
    monkeypatch.setattr("bst_coffee.cli.bcel_fetcher", spy)
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    assert main(["report", "--in", str(src), "--out", str(out), "--live-rate"]) == 0
    assert float(_read_row(out)["lak_cost"]) == pytest.approx(
        calculate_lak_cost(2.0, 21750.0, default_landed_rates("green"))
    )
    assert spy.calls == 0  # fresh cache → no scrape


def test_cli_refresh_rate_fetches_despite_fresh_cache(
    tmp_path: Path, monkeypatch
) -> None:
    """--refresh-rate forces a fetch even with a fresh cache, and updates the cache."""
    _write_fresh_cache(tmp_path, 21750.0)
    spy = _FetcherSpy(21900.0)
    monkeypatch.setattr("bst_coffee.cli.bcel_fetcher", spy)
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    assert main(["report", "--in", str(src), "--out", str(out), "--refresh-rate"]) == 0
    assert spy.calls == 1
    assert float(_read_row(out)["lak_cost"]) == pytest.approx(
        calculate_lak_cost(2.0, 21900.0, default_landed_rates("green"))
    )
    assert (
        json.loads(_fx_cache_file(tmp_path).read_text(encoding="utf-8"))["rate"]
        == 21900.0
    )


def test_cli_default_uses_last_known_no_fetch(tmp_path: Path, monkeypatch) -> None:
    """No rate flag → LAST_KNOWN_RATE, no fetch, cache IGNORED (back-compat)."""
    from bst_coffee.exchange_rate import LAST_KNOWN_RATE

    _write_fresh_cache(tmp_path, 21750.0)  # present, but the default must ignore it
    spy = _FetcherSpy(99999.0)
    monkeypatch.setattr("bst_coffee.cli.bcel_fetcher", spy)
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    assert main(["report", "--in", str(src), "--out", str(out)]) == 0
    assert spy.calls == 0
    assert float(_read_row(out)["lak_cost"]) == pytest.approx(
        calculate_lak_cost(2.0, LAST_KNOWN_RATE, default_landed_rates("green"))
    )


def test_cli_live_rate_ttl_from_config(tmp_path: Path, monkeypatch) -> None:
    """[fx].ttl_seconds shrinks the window: a cache older than it is stale → refetch."""
    import time

    # Seed a cache ~10 min old, then set a 60-second TTL via config → it is stale.
    p = _fx_cache_file(tmp_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"rate": 21750.0, "fetched_at": time.time() - 600}))
    cfg = _toml(tmp_path, "[fx]\nttl_seconds = 60\n")
    spy = _FetcherSpy(21900.0)
    monkeypatch.setattr("bst_coffee.cli.bcel_fetcher", spy)
    src = _csv(tmp_path, ["price_usd,origin", "2.0,Laos"])
    out = tmp_path / "out.csv"
    assert (
        main(
            [
                "report",
                "--in",
                str(src),
                "--out",
                str(out),
                "--live-rate",
                "--config",
                str(cfg),
            ]
        )
        == 0
    )
    assert spy.calls == 1  # stale under the 60s TTL → fetched
    assert float(_read_row(out)["lak_cost"]) == pytest.approx(
        calculate_lak_cost(2.0, 21900.0, default_landed_rates("green"))
    )
