"""bst-coffee CLI (issue #98). First subcommand: report.

Wires read_price_rows → build_cost_report → write_price_rows.
stdlib argparse only; main(argv) is importable for direct testing.

Landed-cost rates / margin / coffee-type resolve with strict precedence
**flag > config (TOML) > #220 built-in default** (#222). The file read lives here
(the shell); the pure parse + resolve is :mod:`bst_coffee.config`.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import os
import sys
import time
import tomllib

from bst_coffee import fx_cache
from bst_coffee.config import ConfigValues, parse_config, resolve_settings
from bst_coffee.cost_report import build_cost_report
from bst_coffee.csv_io import read_price_rows, write_price_rows
from bst_coffee.exchange_rate import LAST_KNOWN_RATE
from bst_coffee.rate_fetchers import bcel_fetcher

# Auto-discovered config filename (CWD-only) when --config is omitted (#222).
_DEFAULT_CONFIG_NAME = "bst-coffee.toml"
# Machine-local FX-rate cache path (#226), XDG-cache convention — distinct from the
# per-project CWD config (#222), and outside any repo so it can't leak into tests.
_FX_CACHE_RELPATH = os.path.join("bst-coffee", "usd_lak_rate.json")


def _xdg_cache_path() -> str:
    """The FX-cache file path under ``$XDG_CACHE_HOME`` (default ``~/.cache``)."""
    base = os.environ.get("XDG_CACHE_HOME") or os.path.join(
        os.path.expanduser("~"), ".cache"
    )
    return os.path.join(base, _FX_CACHE_RELPATH)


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
    report.add_argument(
        "--config", dest="config", default=None,
        help=f"TOML rates config (default: ./{_DEFAULT_CONFIG_NAME} if present)",
    )
    rate_group = report.add_mutually_exclusive_group()
    rate_group.add_argument(
        "--rate", type=float, default=None,
        help="explicit USD→LAK rate — bypasses the cache and fetch entirely",
    )
    rate_group.add_argument(
        "--live-rate", action="store_true",
        help="cache-aware USD→LAK rate: serve a fresh cached rate, else fetch from BCEL "
             "(updates the cache; on failure → last-good cache → last-known)",
    )
    rate_group.add_argument(
        "--refresh-rate", action="store_true",
        help="force a fresh BCEL fetch ignoring cache TTL (always scrape; updates the cache)",
    )
    # #222: --margin / --coffee-type default to None so the config can win when the
    # flag is unset; the resolver restores DEFAULT_MARGIN / "green" (the #220
    # behavior is unchanged when neither flag nor config sets them).
    report.add_argument(
        "--margin", type=float, default=None,
        help="suggested-retail gross-margin fraction in [0,1) (default 0.30 / config)",
    )
    # Itemized landed-cost flags (#220). Flagless `report` uses the founder-confirmed
    # itemized defaults for the resolved coffee type (NOT the legacy ×1.15); a flag
    # overlays config which overlays the default. Rate flags default to None so an
    # unset flag keeps the config/type default; --duty-pct overrides the type duty.
    report.add_argument(
        "--coffee-type", choices=["green", "roasted"], default=None,
        help="coffee type selecting the default customs duty (green 0.05 / roasted 0.20 est.; default green / config)",
    )
    report.add_argument(
        "--freight", type=float, default=None,
        help="flat freight, USD per kg (default 0.30, est. / config)",
    )
    report.add_argument(
        "--insurance-pct", type=float, default=None,
        help="insurance as a fraction of FOB+freight, e.g. 0.01 = 1%% (default 0.01, est. / config)",
    )
    report.add_argument(
        "--duty-pct", type=float, default=None,
        help="customs duty as a fraction of CIF, e.g. 0.05 = 5%%; overrides --coffee-type default",
    )
    report.add_argument(
        "--vat-pct", type=float, default=None,
        help="VAT as a fraction of duty-paid, e.g. 0.10 = 10%% (default 0.10 / config)",
    )
    report.add_argument(
        "--handling", type=float, default=None,
        help="flat handling/clearance, USD per kg (default 0.10, est. / config)",
    )
    return parser


def _discover_config(args: argparse.Namespace, parser: argparse.ArgumentParser) -> str | None:
    """Resolve which config path to read (#222), or ``None`` for built-in defaults.

    Order: an explicit ``--config PATH`` (a missing one is a usage error → exit 2,
    mirroring the ``--in`` check) → else ``./bst-coffee.toml`` in the CWD if present
    → else ``None``. The file is not read here (that is :func:`_load_config`).
    """
    if args.config is not None:
        if not os.path.exists(args.config):
            parser.error(f"config file not found: {args.config}")  # exits 2
        return args.config
    return _DEFAULT_CONFIG_NAME if os.path.exists(_DEFAULT_CONFIG_NAME) else None


def _load_config(path: str | None) -> ConfigValues:
    """Read + parse the TOML config at ``path`` (binary mode), or empty defaults.

    The only IO seam: ``open(path, "rb")`` + ``tomllib.load`` (tomllib requires
    bytes). A malformed file raises ``tomllib.TOMLDecodeError`` (a ``ValueError``
    subclass), re-raised with the path so ``main``'s ``except ValueError`` prints a
    clear message and exits 1. ``path=None`` → ``parse_config({})`` → all #220
    defaults. Unknown-key / bad-type validation lives in the pure ``parse_config``.
    """
    if path is None:
        return parse_config({})
    try:
        with open(path, "rb") as fh:
            raw = tomllib.load(fh)
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"malformed config file {path}: {exc}") from exc
    return parse_config(raw)


def _resolve_rate(args: argparse.Namespace, cfg: ConfigValues) -> float | None:
    """Resolve the USD→LAK exchange rate for the report (#226 cache-aware).

    ``--rate X`` → ``X`` verbatim (bypass: no cache, no fetch). ``--live-rate`` /
    ``--refresh-rate`` → :func:`bst_coffee.fx_cache.resolve_rate` over the XDG cache
    (TTL from ``[fx].ttl_seconds`` or :data:`fx_cache.DEFAULT_TTL_SECONDS`;
    ``force=--refresh-rate`` always scrapes). No flag → ``None`` (default unchanged:
    no cache read, no network — ``calculate_lak_cost`` then uses ``LAST_KNOWN_RATE``).
    """
    if args.rate is not None:
        return args.rate
    if not (args.live_rate or args.refresh_rate):
        return None
    ttl = cfg.fx_ttl_seconds or fx_cache.DEFAULT_TTL_SECONDS

    def warning_fetcher() -> float:
        try:
            return bcel_fetcher()
        except Exception:
            print(
                f"Warning: live rate unavailable, using last-known {LAST_KNOWN_RATE}",
                file=sys.stderr,
            )
            raise

    return fx_cache.resolve_rate(
        fetcher=warning_fetcher,
        now=time.time(),
        ttl_seconds=ttl,
        cache_path=_xdg_cache_path(),
        last_known=LAST_KNOWN_RATE,
        force=args.refresh_rate,
    )


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if not os.path.exists(args.in_path):
        parser.error(f"input file not found: {args.in_path}")  # exits 2
    config_path = _discover_config(args, parser)  # may exit 2 on a missing --config
    try:
        cfg = _load_config(config_path)  # ValueError (malformed/unknown-key) → exit 1
        rates, margin, _coffee_type = resolve_settings(
            cfg,
            coffee_type=args.coffee_type,
            margin=args.margin,
            freight=args.freight,
            insurance_pct=args.insurance_pct,
            duty_pct=args.duty_pct,
            vat_pct=args.vat_pct,
            handling=args.handling,
        )
        rows = read_price_rows(args.in_path)
        out_rows = build_cost_report(
            rows, exchange_rate=_resolve_rate(args, cfg), margin=margin, rates=rates
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    write_price_rows(out_rows, args.out_path)
    print(f"Wrote {len(out_rows)} rows to {args.out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
