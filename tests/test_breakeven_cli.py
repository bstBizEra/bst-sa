"""Tests for the `bst-coffee breakeven` CLI (#259) — direct main() calls.

The exact affine pre-flight (conversion 2.0, reject 0, levy 0, exw, fixed costs
b = 1.0 → slope a = 2.0; price 4.0, target 0.5): max delivered cost 2.00 → max
farm-gate (2.00 − 1.00) / 2.0 = **0.50** USD/kg.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bst_coffee.cli import main

# The exact pre-flight flag set → max farm-gate 0.5000 USD/kg (price 4.00, max_cost 2.00).
_BE_PREFLIGHT = [
    "breakeven",
    "--entry",
    "green",
    "--type",
    "arabica",
    "--currency",
    "USD",
    "--delivery-mode",
    "exw",
    "--conversion-ratio",
    "2.0",
    "--reject-pct",
    "0.0",
    "--grading",
    "0.5",
    "--packaging",
    "0.3",
    "--warehousing",
    "0.2",
    "--export-levy-pct",
    "0.0",
    "--ico-price",
    "4000",
    "--ico-unit",
    "usd_mt",
    "--ico-differential",
    "0.0",
    "--target-margin",
    "0.5",
]


@pytest.fixture(autouse=True)
def _isolate(tmp_path: Path, monkeypatch) -> None:
    """Isolate from an ambient ./bst-coffee.toml and the real FX cache (#222/#226)."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg-cache"))


def _replace_target(target: str) -> list[str]:
    args = list(_BE_PREFLIGHT)
    args[args.index("--target-margin") + 1] = target
    return args


def test_breakeven_usd_max_farm_gate(capsys) -> None:
    """USD: the max farm-gate (0.5000) + the price / max-cost context (the pre-flight)."""
    code = main(_BE_PREFLIGHT)
    assert code == 0
    out = capsys.readouterr().out
    assert "MAX FARM-GATE:" in out
    assert "0.5000 USD/kg" in out
    assert "sell PRICE (ICO+diff): 4.0000 USD/kg green" in out
    assert "max delivered COST:    2.0000 USD/kg green" in out
    assert "target margin 50.0%" in out


def test_breakeven_lak_also_prints_lak_per_kg(capsys) -> None:
    """--currency LAK --rate R → also prints LAK/kg = max_fg_usd × R (0.5 × 21700)."""
    args = list(_BE_PREFLIGHT)
    args[args.index("--currency") + 1] = "LAK"
    args += ["--rate", "21700"]
    code = main(args)
    assert code == 0
    out = capsys.readouterr().out
    assert "FX rate (USD→LAK): 21700.0" in out
    assert "0.5000 USD/kg | 10850.00 LAK/kg" in out  # 0.5 × 21700 = 10850


def test_breakeven_infeasible_exit_1(capsys) -> None:
    """An unreachable target (0.9) → the INFEASIBLE message on stderr + exit 1."""
    code = main(_replace_target("0.9"))
    assert code == 1
    err = capsys.readouterr().err
    assert "INFEASIBLE" in err
    assert "even free coffee" in err


@pytest.mark.parametrize("bad", ["1.5", "-0.1"])
def test_breakeven_bad_target_margin_exit_1(bad: str, capsys) -> None:
    """target_margin ∉ [0,1) → the helper's ValueError → Error: … exit 1."""
    code = main(_replace_target(bad))
    assert code == 1
    assert "Error:" in capsys.readouterr().err


def test_breakeven_missing_ico_price_exit_2() -> None:
    """--ico-price is required → argparse exit 2 when omitted."""
    args = list(_BE_PREFLIGHT)
    i = args.index("--ico-price")
    del args[i : i + 2]
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2
