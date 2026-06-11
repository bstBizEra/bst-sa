"""bst-coffee CLI (issue #98). First subcommand: report.

Wires read_price_rows → build_cost_report → write_price_rows.
stdlib argparse only; main(argv) is importable for direct testing.
"""

from __future__ import annotations

import argparse
import os
import sys

from bst_coffee.cost_report import build_cost_report
from bst_coffee.csv_io import read_price_rows, write_price_rows


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bst-coffee")
    sub = parser.add_subparsers(dest="command", required=True)
    report = sub.add_parser("report", help="CSV of ICO prices → CSV of LAK landed costs")
    report.add_argument("--in", dest="in_path", required=True, help="input CSV path")
    report.add_argument("--out", dest="out_path", required=True, help="output CSV path")
    report.add_argument("--rate", type=float, default=None, help="explicit USD→LAK rate")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if not os.path.exists(args.in_path):
        parser.error(f"input file not found: {args.in_path}")  # exits 2
    try:
        rows = read_price_rows(args.in_path)
        out_rows = build_cost_report(rows, exchange_rate=args.rate)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    write_price_rows(out_rows, args.out_path)
    print(f"Wrote {len(out_rows)} rows to {args.out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
