"""bst-coffee CLI (issue #98). First subcommand: report.

Wires read_price_rows → build_cost_report → write_price_rows.
stdlib argparse only; main(argv) is importable for direct testing.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import os
import sys
from dataclasses import replace

from bst_coffee.coffee_cost import LandedRates, default_landed_rates
from bst_coffee.cost_report import build_cost_report
from bst_coffee.csv_io import read_price_rows, write_price_rows
from bst_coffee.exchange_rate import LAST_KNOWN_RATE, get_usd_lak_rate
from bst_coffee.rate_fetchers import bcel_fetcher
from bst_coffee.selling_price import DEFAULT_MARGIN


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bst-coffee")
    parser.add_argument(
        "--version",
        action="version",
        version=importlib.metadata.version("bst_coffee"),
    )
    sub = parser.add_subparsers(dest="command", required=True)
    report = sub.add_parser("report", help="CSV of ICO prices → CSV of LAK landed costs")
    report.add_argument("--in", dest="in_path", required=True, help="input CSV path")
    report.add_argument("--out", dest="out_path", required=True, help="output CSV path")
    rate_group = report.add_mutually_exclusive_group()
    rate_group.add_argument("--rate", type=float, default=None, help="explicit USD→LAK rate")
    rate_group.add_argument(
        "--live-rate", action="store_true",
        help="fetch the current USD→LAK rate from BCEL (falls back to last-known on failure)",
    )
    report.add_argument(
        "--margin", type=float, default=DEFAULT_MARGIN,
        help="suggested-retail gross-margin fraction in [0,1) (default 0.30)",
    )
    # Itemized landed-cost flags (#220). Flagless `report` uses the founder-confirmed
    # itemized defaults for --coffee-type (NOT the legacy ×1.15); any flag overlays
    # them. Rate flags default to None so an unset flag keeps the type/confirmed
    # default; --duty-pct overrides the --coffee-type duty default.
    report.add_argument(
        "--coffee-type", choices=["green", "roasted"], default="green",
        help="coffee type selecting the default customs duty (green 0.05 / roasted 0.20 est.; default green)",
    )
    report.add_argument(
        "--freight", type=float, default=None,
        help="flat freight, USD per kg (default 0.30, est.)",
    )
    report.add_argument(
        "--insurance-pct", type=float, default=None,
        help="insurance as a fraction of FOB+freight, e.g. 0.01 = 1%% (default 0.01, est.)",
    )
    report.add_argument(
        "--duty-pct", type=float, default=None,
        help="customs duty as a fraction of CIF, e.g. 0.05 = 5%%; overrides --coffee-type default",
    )
    report.add_argument(
        "--vat-pct", type=float, default=None,
        help="VAT as a fraction of duty-paid, e.g. 0.10 = 10%% (default 0.10)",
    )
    report.add_argument(
        "--handling", type=float, default=None,
        help="flat handling/clearance, USD per kg (default 0.10, est.)",
    )
    return parser


def _build_rates(args: argparse.Namespace) -> LandedRates:
    """Build the itemized :class:`LandedRates` for ``report`` (#220).

    Starts from the founder-confirmed defaults for ``--coffee-type`` (duty selected
    by type), then overlays any explicitly-passed rate flag (an unset flag → ``None``
    → keeps the default). ``--duty-pct`` overrides the type duty default. May raise
    ``ValueError`` (via ``LandedRates.__post_init__``) on a bad rate — caught by
    ``main``'s ``except ValueError`` (exit 1).
    """
    base = default_landed_rates(args.coffee_type)
    return replace(
        base,
        freight_usd=args.freight if args.freight is not None else base.freight_usd,
        insurance_pct=args.insurance_pct if args.insurance_pct is not None else base.insurance_pct,
        duty_pct=args.duty_pct if args.duty_pct is not None else base.duty_pct,
        vat_pct=args.vat_pct if args.vat_pct is not None else base.vat_pct,
        handling_usd=args.handling if args.handling is not None else base.handling_usd,
    )


def _resolve_rate(args: argparse.Namespace) -> float | None:
    if not args.live_rate:
        return args.rate

    def warning_fetcher() -> float:
        try:
            return bcel_fetcher()
        except Exception:
            print(
                f"Warning: live rate unavailable, using last-known {LAST_KNOWN_RATE}",
                file=sys.stderr,
            )
            raise

    return get_usd_lak_rate(warning_fetcher)


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if not os.path.exists(args.in_path):
        parser.error(f"input file not found: {args.in_path}")  # exits 2
    try:
        rows = read_price_rows(args.in_path)
        out_rows = build_cost_report(
            rows,
            exchange_rate=_resolve_rate(args),
            margin=args.margin,
            rates=_build_rates(args),
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    write_price_rows(out_rows, args.out_path)
    print(f"Wrote {len(out_rows)} rows to {args.out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
