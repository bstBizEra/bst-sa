"""Tests for the `bst-coffee quote` export build-up CLI (#228) — direct main() calls."""

from __future__ import annotations

import csv
from dataclasses import replace
from pathlib import Path

import pytest

from bst_coffee.cli import main
from bst_coffee.exchange_rate import LAST_KNOWN_RATE
from bst_coffee.export_cost import (
    DELIVERY_MODE_ORDER,
    compare_delivery_modes,
    cost_breakdown,
    default_export_params,
    delivered_cost_pure,
)
from bst_coffee.ico_pricing import ico_to_usd_per_kg, realized_price

# Every NUMERIC line item the CSV must carry, in cost_breakdown's first-seen order
# (#235 + #229's bonded_delivery / delivered* columns appended after fob).
_BREAKDOWN_KEYS = [
    "raw",
    "wet",
    "hulling",
    "grading",
    "processing_total",
    "pre_reject",
    "reject_adjusted",
    "packaging",
    "warehousing",
    "exw_cost_base",
    "exw",
    "inland",
    "clearance",
    "docs",
    "border",
    "transit",
    "thc",
    "fob_before_levy",
    "export_levy",
    "fob",
    "bonded_delivery",
    "delivered_before_levy",
    "delivered",
]
# The full CSV column order = context + the numeric line items + the delivery_mode
# string column (#229), which is last in cost_breakdown's dict.
_BREAKDOWN_COLUMNS = _BREAKDOWN_KEYS + ["delivery_mode"]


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
    code = main(
        [
            "quote",
            "--entry",
            "green",
            "--type",
            "arabica",
            "--currency",
            "USD",
            "--farm-gate",
            "2.0",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    bd = _green_default_bd(2.0)
    assert f"EXW: {bd['exw']:.4f} USD/kg" in out
    assert f"FOB: {bd['fob']:.4f} USD/kg" in out
    assert "FX rate" not in out


def test_quote_lak_fx_rate_printed(capsys) -> None:
    """--currency LAK --rate R → farm_gate_usd = farm_gate / R, and R is printed."""
    code = main(
        [
            "quote",
            "--entry",
            "green",
            "--type",
            "arabica",
            "--currency",
            "LAK",
            "--rate",
            "10000",
            "--farm-gate",
            "20000",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "FX rate (USD→LAK): 10000.0 (explicit --rate)" in out
    bd = _green_default_bd(2.0)  # 20000 / 10000 = 2.0 USD/kg
    assert f"EXW: {bd['exw']:.4f} USD/kg" in out


def test_quote_lak_is_default_currency(capsys) -> None:
    """No --currency → LAK; no rate flag → last-known default rate, printed."""
    code = main(
        ["quote", "--entry", "green", "--type", "arabica", "--farm-gate", "21500"]
    )
    assert code == 0
    assert (
        f"FX rate (USD→LAK): {LAST_KNOWN_RATE} (last-known default)"
        in capsys.readouterr().out
    )


def test_quote_margin_flag_override(capsys) -> None:
    """A CLI flag (--margin) overrides the default in the resolved params."""
    main(
        [
            "quote",
            "--entry",
            "green",
            "--type",
            "arabica",
            "--currency",
            "USD",
            "--farm-gate",
            "2.0",
            "--margin",
            "0.5",
        ]
    )
    out = capsys.readouterr().out
    expected = cost_breakdown(
        2.0, replace(default_export_params("green", "arabica"), margin=0.5)
    )
    assert f"EXW: {expected['exw']:.4f} USD/kg" in out


def test_quote_config_applied(capsys, tmp_path: Path) -> None:
    """[export] config is applied when no flag overrides it."""
    (tmp_path / "cfg.toml").write_text("[export]\nmargin = 0.4\n", encoding="utf-8")
    main(
        [
            "quote",
            "--entry",
            "green",
            "--type",
            "arabica",
            "--currency",
            "USD",
            "--farm-gate",
            "2.0",
            "--config",
            str(tmp_path / "cfg.toml"),
        ]
    )
    out = capsys.readouterr().out
    expected = cost_breakdown(
        2.0, replace(default_export_params("green", "arabica"), margin=0.4)
    )
    assert f"EXW: {expected['exw']:.4f} USD/kg" in out


def test_quote_levy_warning_when_zero(capsys) -> None:
    main(
        [
            "quote",
            "--entry",
            "green",
            "--type",
            "arabica",
            "--currency",
            "USD",
            "--farm-gate",
            "2.0",
        ]
    )
    err = capsys.readouterr().err
    assert "export levy assumed 0%" in err
    assert "Lao Customs" in err


def test_quote_no_levy_warning_when_set(capsys) -> None:
    main(
        [
            "quote",
            "--entry",
            "green",
            "--type",
            "arabica",
            "--currency",
            "USD",
            "--farm-gate",
            "2.0",
            "--export-levy-pct",
            "0.1",
        ]
    )
    assert "export levy assumed 0%" not in capsys.readouterr().err


def test_quote_per_mt_and_container_and_total(capsys) -> None:
    main(
        [
            "quote",
            "--entry",
            "green",
            "--type",
            "arabica",
            "--currency",
            "USD",
            "--farm-gate",
            "2.0",
            "--qty-mt",
            "19.2",
        ]
    )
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
    code = main(
        [
            "quote",
            "--entry",
            "green",
            "--type",
            "arabica",
            "--currency",
            "USD",
            "--farm-gate",
            "2.0",
            "--conversion-ratio",
            "0",
        ]
    )
    assert code == 1
    assert "Error:" in capsys.readouterr().err


def test_quote_zero_rate_exit_1(capsys) -> None:
    """--currency LAK --rate 0 → division by zero handled → exit 1, not a crash."""
    code = main(
        [
            "quote",
            "--entry",
            "green",
            "--type",
            "arabica",
            "--currency",
            "LAK",
            "--rate",
            "0",
            "--farm-gate",
            "20000",
        ]
    )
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
    code = main(
        [
            "quote",
            "--entry",
            "parchment",
            "--type",
            "arabica",
            "--currency",
            "USD",
            "--farm-gate",
            "2",
            "--out",
            str(out_csv),
        ]
    )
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
    # Every numeric line item present with the exact model value.
    for key in _BREAKDOWN_KEYS:
        assert float(row[key]) == expected[key], key
    # The #229 delivery_mode string column rides along (default mode here).
    assert row["delivery_mode"] == "fob_laem_chabang"
    # Header order: context first, then the breakdown columns verbatim.
    assert (
        list(row.keys())
        == [
            "entry",
            "coffee_type",
            "farm_gate",
            "currency",
            "fx_rate_used",
        ]
        + _BREAKDOWN_COLUMNS
    )


def test_quote_out_lak_records_fx_rate_and_qty(tmp_path: Path) -> None:
    """A LAK price records the resolved fx_rate_used; --qty adds the qty column."""
    out_csv = tmp_path / "q.csv"
    code = main(
        [
            "quote",
            "--entry",
            "green",
            "--type",
            "arabica",
            "--currency",
            "LAK",
            "--rate",
            "10000",
            "--farm-gate",
            "20000",
            "--qty-kg",
            "19200",
            "--out",
            str(out_csv),
        ]
    )
    assert code == 0
    row = _read_one_row(out_csv)
    assert float(row["fx_rate_used"]) == 10000.0
    assert float(row["qty"]) == 19200.0
    expected = cost_breakdown(
        2.0, default_export_params("green", "arabica")
    )  # 20000/10000
    assert float(row["fob"]) == expected["fob"]


def test_quote_without_out_writes_no_file(capsys, tmp_path: Path) -> None:
    """No --out → stdout unchanged and NOT a single file is written to the CWD."""
    before = set(tmp_path.iterdir())
    code = main(
        [
            "quote",
            "--entry",
            "green",
            "--type",
            "arabica",
            "--currency",
            "USD",
            "--farm-gate",
            "2.0",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    bd = _green_default_bd(2.0)
    assert f"EXW: {bd['exw']:.4f} USD/kg" in out
    assert f"FOB: {bd['fob']:.4f} USD/kg" in out
    # The autouse fixture chdir'd into tmp_path; nothing new should appear.
    assert set(tmp_path.iterdir()) == before


# --- #229: delivery-mode CLI output ------------------------------------------


def test_quote_default_mode_byte_identical(capsys) -> None:
    """No --delivery-mode → the #228 'EXW:' + 'FOB:' output, unchanged (back-compat)."""
    code = main(
        [
            "quote",
            "--entry",
            "green",
            "--type",
            "arabica",
            "--currency",
            "USD",
            "--farm-gate",
            "2.0",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    bd = _green_default_bd(2.0)
    assert f"EXW: {bd['exw']:.4f} USD/kg" in out
    assert f"FOB: {bd['fob']:.4f} USD/kg" in out
    assert "DAP bonded" not in out  # default mode never mentions the bonded label


def test_quote_dap_bonded_mode_label_and_excludes_thc(capsys) -> None:
    """--delivery-mode dap_bonded_binh_duong → DAP label, delivered EXCLUDES thc."""
    code = main(
        [
            "quote",
            "--entry",
            "green",
            "--type",
            "arabica",
            "--currency",
            "USD",
            "--farm-gate",
            "2.0",
            "--delivery-mode",
            "dap_bonded_binh_duong",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    expected = cost_breakdown(
        2.0, default_export_params("green", "arabica", "dap_bonded_binh_duong")
    )
    assert f"EXW: {expected['exw']:.4f} USD/kg" in out
    assert f"DAP bonded (LDC Binh Duong): {expected['delivered']:.4f} USD/kg" in out
    assert "FOB:" not in out  # not a FOB term
    # thc is excluded from the bonded delivered build-up.
    assert expected["thc"] == 0.0
    assert expected["bonded_delivery"] > 0.0


def test_quote_exw_mode_no_delivered_line(capsys) -> None:
    """--delivery-mode exw → only the EXW line (EXW IS the delivered price)."""
    code = main(
        [
            "quote",
            "--entry",
            "green",
            "--type",
            "arabica",
            "--currency",
            "USD",
            "--farm-gate",
            "2.0",
            "--delivery-mode",
            "exw",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    expected = cost_breakdown(2.0, default_export_params("green", "arabica", "exw"))
    assert f"EXW: {expected['exw']:.4f} USD/kg" in out
    assert "FOB:" not in out
    assert "DAP bonded" not in out
    assert expected["delivered"] == expected["exw"]  # no add-ons applied


# --- #244: ICO-benchmark pricing block ---------------------------------------


def _quote_args(*extra: str) -> list[str]:
    return [
        "quote",
        "--entry",
        "green",
        "--type",
        "arabica",
        "--currency",
        "USD",
        "--farm-gate",
        "2.0",
        *extra,
    ]


def test_quote_ico_arabica_auto_usc_lb(capsys) -> None:
    """--ico-price 200 --type arabica → auto usc_lb; block with COST/ICO/PRICE/MARGIN."""
    code = main(_quote_args("--ico-price", "200"))
    assert code == 0
    out = capsys.readouterr().out
    ico_usd = ico_to_usd_per_kg(200.0, "usc_lb")
    price = realized_price(ico_usd, -0.30)  # default differential
    cost = delivered_cost_pure(
        2.0, default_export_params("green", "arabica", "fob_laem_chabang")
    )
    assert "ICO pricing (delivery: FOB):" in out
    assert f"delivered COST:    {cost:.4f} USD/kg" in out
    assert f"ICO reference:     {ico_usd:.4f} USD/kg   (200 usc_lb)" in out
    assert f"PRICE (ICO+diff):  {price:.4f} USD/kg" in out
    assert f"MARGIN:            {price - cost:.4f} USD/kg" in out


def test_quote_ico_robusta_auto_usd_mt(capsys) -> None:
    """--type robusta --ico-price 4000 → auto usd_mt; ico_usd 4.0."""
    code = main(
        [
            "quote",
            "--entry",
            "green",
            "--type",
            "robusta",
            "--currency",
            "USD",
            "--farm-gate",
            "2.0",
            "--ico-price",
            "4000",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "ICO reference:     4.0000 USD/kg   (4000 usd_mt)" in out


def test_quote_ico_unit_override(capsys) -> None:
    """--ico-unit usd_mt overrides the type auto-inference (arabica → usd_mt)."""
    code = main(_quote_args("--ico-price", "4000", "--ico-unit", "usd_mt"))
    assert code == 0
    out = capsys.readouterr().out
    assert "ICO reference:     4.0000 USD/kg   (4000 usd_mt)" in out


def test_quote_ico_differential_override(capsys) -> None:
    """--ico-differential -0.5 → price = ico × 0.5."""
    code = main(
        _quote_args(
            "--ico-price", "4000", "--ico-unit", "usd_mt", "--ico-differential", "-0.5"
        )
    )
    assert code == 0
    out = capsys.readouterr().out
    price = realized_price(4.0, -0.5)  # 2.0
    assert f"PRICE (ICO+diff):  {price:.4f} USD/kg   (differential -0.5)" in out


def test_quote_without_ico_unchanged(capsys) -> None:
    """No --ico-price → no pricing block; the #228 output is unchanged (back-compat)."""
    code = main(_quote_args())
    assert code == 0
    out = capsys.readouterr().out
    assert "ICO pricing" not in out
    bd = _green_default_bd(2.0)
    assert f"FOB: {bd['fob']:.4f} USD/kg" in out


def test_quote_ico_cost_follows_delivery_mode(capsys) -> None:
    """The block's COST is the PURE cost for the chosen mode — DAP-bonded ≠ FOB."""
    code = main(
        _quote_args("--ico-price", "200", "--delivery-mode", "dap_bonded_binh_duong")
    )
    assert code == 0
    out = capsys.readouterr().out
    dap_cost = delivered_cost_pure(
        2.0, default_export_params("green", "arabica", "dap_bonded_binh_duong")
    )
    fob_cost = delivered_cost_pure(
        2.0, default_export_params("green", "arabica", "fob_laem_chabang")
    )
    assert "ICO pricing (delivery: DAP bonded (LDC Binh Duong)):" in out
    assert f"delivered COST:    {dap_cost:.4f} USD/kg" in out
    assert dap_cost != fob_cost


def test_quote_ico_warning_and_bad_price(capsys) -> None:
    """The differential warning prints on stderr; a negative --ico-price → exit 1."""
    code = main(_quote_args("--ico-price", "200"))
    assert code == 0
    assert "Lao-origin differential assumed -30%" in capsys.readouterr().err
    # A negative ICO value exits 1 cleanly (before any cost stdout).
    code2 = main(_quote_args("--ico-price", "-5"))
    assert code2 == 1
    assert "Error:" in capsys.readouterr().err


def test_quote_ico_csv_columns(tmp_path: Path) -> None:
    """--out + --ico-price adds the ICO pricing columns to the CSV row (#244)."""
    out_csv = tmp_path / "ico.csv"
    code = main(_quote_args("--ico-price", "200", "--out", str(out_csv)))
    assert code == 0
    row = _read_one_row(out_csv)
    ico_usd = ico_to_usd_per_kg(200.0, "usc_lb")
    assert float(row["ico_price"]) == 200.0
    assert row["ico_unit"] == "usc_lb"
    assert float(row["ico_usd_per_kg"]) == ico_usd
    assert float(row["ico_differential"]) == -0.30
    assert float(row["realized_price"]) == realized_price(ico_usd, -0.30)
    cost = delivered_cost_pure(
        2.0, default_export_params("green", "arabica", "fob_laem_chabang")
    )
    assert float(row["delivered_cost_pure"]) == cost
    assert float(row["margin_usd"]) == realized_price(ico_usd, -0.30) - cost


def test_quote_out_no_ico_columns_without_flag(tmp_path: Path) -> None:
    """--out WITHOUT --ico-price → no ICO columns (the #240 header stays unchanged)."""
    out_csv = tmp_path / "plain.csv"
    code = main(_quote_args("--out", str(out_csv)))
    assert code == 0
    row = _read_one_row(out_csv)
    assert "ico_price" not in row
    assert "realized_price" not in row


# --- #257: quote --compare (side-by-side delivery modes) ---------------------

# Exact pre-flight CLI flags: green/arabica @ 2.0 USD, margin 0, inland 0.5, bonded 0.25
# → delivered exw 2.00 / fob 2.50 / dap 2.75; ICO 4000 usd_mt @ diff 0 → price 4.00
# → margins 50.0% / 37.5% / 31.2% (best = exw).
_PREFLIGHT = [
    "quote",
    "--entry",
    "green",
    "--type",
    "arabica",
    "--currency",
    "USD",
    "--farm-gate",
    "2.0",
    "--conversion-ratio",
    "1.0",
    "--reject-pct",
    "0.0",
    "--grading",
    "0.0",
    "--packaging",
    "0.0",
    "--warehousing",
    "0.0",
    "--margin",
    "0.0",
    "--inland",
    "0.5",
    "--clearance",
    "0.0",
    "--docs",
    "0.0",
    "--border",
    "0.0",
    "--transit",
    "0.0",
    "--thc",
    "0.0",
    "--bonded-delivery",
    "0.25",
    "--export-levy-pct",
    "0.0",
]


def test_quote_compare_three_modes_no_marker(capsys) -> None:
    """--compare prints all 3 modes in canonical order, no best marker, service note."""
    code = main(_quote_args("--compare"))
    assert code == 0
    out = capsys.readouterr().out
    # All three modes present, in canonical order.
    positions = [out.find(m) for m in DELIVERY_MODE_ORDER]
    assert all(p >= 0 for p in positions)
    assert positions == sorted(positions)
    # Delivered prices match the pure helper for the default params.
    prices = compare_delivery_modes(2.0, default_export_params("green", "arabica"))
    for m in DELIVERY_MODE_ORDER:
        assert f"{prices[m]:.4f}" in out
    assert "★" not in out  # no best marker without --ico-price
    assert "different SERVICE LEVEL" in out
    assert "--delivery-mode ignored" in out


def test_quote_compare_ico_margin_and_best_exw(capsys) -> None:
    """--compare --ico-price → per-mode margin %, best (★) on EXW, buyer-driven note (pre-flight)."""
    code = main(
        _PREFLIGHT
        + [
            "--compare",
            "--ico-price",
            "4000",
            "--ico-unit",
            "usd_mt",
            "--ico-differential",
            "0.0",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    lines = out.splitlines()
    exw_line = next(line for line in lines if line.startswith("exw "))
    fob_line = next(line for line in lines if line.startswith("fob_laem_chabang"))
    dap_line = next(line for line in lines if line.startswith("dap_bonded_binh_duong"))
    # Exact pre-flight margins.
    assert "50.0%" in exw_line and "★" in exw_line  # best margin marked on EXW
    assert "37.5%" in fob_line and "★" not in fob_line
    assert "31.2%" in dap_line and "★" not in dap_line
    assert "the right Incoterm is buyer-driven" in out  # softened framing (the +1)


def test_quote_compare_ignores_delivery_mode(capsys) -> None:
    """--compare + explicit --delivery-mode → all 3 modes shown + the ignore note."""
    code = main(_quote_args("--compare", "--delivery-mode", "dap_bonded_binh_duong"))
    assert code == 0
    out = capsys.readouterr().out
    assert all(out.find(m) >= 0 for m in DELIVERY_MODE_ORDER)
    assert "--delivery-mode ignored" in out


def test_quote_compare_out_is_error() -> None:
    """--compare + --out → parser error, exit 2 (the combo is deferred, not silently dropped)."""
    with pytest.raises(SystemExit) as exc:
        main(_quote_args("--compare", "--out", "x.csv"))
    assert exc.value.code == 2


def test_quote_compare_qty_adds_total_column(capsys) -> None:
    """--compare with a --qty-* shows a per-mode total column."""
    code = main(_quote_args("--compare", "--qty-mt", "19.2"))
    assert code == 0
    out = capsys.readouterr().out
    assert "USD total" in out
    prices = compare_delivery_modes(2.0, default_export_params("green", "arabica"))
    # 19.2 MT = 19200 kg → per-mode total = price × 19200.
    assert f"{prices['exw'] * 19200:.2f}" in out
