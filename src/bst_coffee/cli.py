"""bst-coffee CLI (issue #98). First subcommand: report.

Wires read_price_rows → build_cost_report → write_price_rows.
stdlib argparse only; main(argv) is importable for direct testing.

Landed-cost rates / margin / coffee-type resolve with strict precedence
**flag > config (TOML) > #220 built-in default** (#222). The file read lives here
(the shell); the pure parse + resolve is :mod:`bst_coffee.config`.
"""

from __future__ import annotations

import argparse
import contextlib
import importlib.metadata
import os
import sys
import time
import tomllib
from dataclasses import replace

from bst_coffee import fx_cache
from bst_coffee.config import (
    ConfigValues,
    parse_config,
    resolve_export_params,
    resolve_settings,
)
from bst_coffee.cost_report import build_cost_report
from bst_coffee.csv_io import read_price_rows, write_price_rows
from bst_coffee.exchange_rate import LAST_KNOWN_RATE
from bst_coffee.export_cost import (
    CONTAINER_KG,
    DELIVERY_MODE_ORDER,
    compare_delivery_modes,
    cost_breakdown,
    delivered_cost_pure,
    max_farm_gate_for_margin,
)
from bst_coffee.ico_pricing import ico_to_usd_per_kg, margin_of, realized_price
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
    report = sub.add_parser(
        "report",
        help="CSV import landed cost (legacy import-direction; use `quote` for the export build-up)",
    )
    report.add_argument("--in", dest="in_path", required=True, help="input CSV path")
    report.add_argument("--out", dest="out_path", required=True, help="output CSV path")
    report.add_argument(
        "--config",
        dest="config",
        default=None,
        help=f"TOML rates config (default: ./{_DEFAULT_CONFIG_NAME} if present)",
    )
    rate_group = report.add_mutually_exclusive_group()
    rate_group.add_argument(
        "--rate",
        type=float,
        default=None,
        help="explicit USD→LAK rate — bypasses the cache and fetch entirely",
    )
    rate_group.add_argument(
        "--live-rate",
        action="store_true",
        help="cache-aware USD→LAK rate: serve a fresh cached rate, else fetch from BCEL "
        "(updates the cache; on failure → last-good cache → last-known)",
    )
    rate_group.add_argument(
        "--refresh-rate",
        action="store_true",
        help="force a fresh BCEL fetch ignoring cache TTL (always scrape; updates the cache)",
    )
    # #222: --margin / --coffee-type default to None so the config can win when the
    # flag is unset; the resolver restores DEFAULT_MARGIN / "green" (the #220
    # behavior is unchanged when neither flag nor config sets them).
    report.add_argument(
        "--margin",
        type=float,
        default=None,
        help="suggested-retail gross-margin fraction in [0,1) (default 0.30 / config)",
    )
    # Itemized landed-cost flags (#220). Flagless `report` uses the founder-confirmed
    # itemized defaults for the resolved coffee type (NOT the legacy ×1.15); a flag
    # overlays config which overlays the default. Rate flags default to None so an
    # unset flag keeps the config/type default; --duty-pct overrides the type duty.
    report.add_argument(
        "--coffee-type",
        choices=["green", "roasted"],
        default=None,
        help="coffee type selecting the default customs duty (green 0.05 / roasted 0.20 est.; default green / config)",
    )
    report.add_argument(
        "--freight",
        type=float,
        default=None,
        help="flat freight, USD per kg (default 0.30, est. / config)",
    )
    report.add_argument(
        "--insurance-pct",
        type=float,
        default=None,
        help="insurance as a fraction of FOB+freight, e.g. 0.01 = 1%% (default 0.01, est. / config)",
    )
    report.add_argument(
        "--duty-pct",
        type=float,
        default=None,
        help="customs duty as a fraction of CIF, e.g. 0.05 = 5%%; overrides --coffee-type default",
    )
    report.add_argument(
        "--vat-pct",
        type=float,
        default=None,
        help="VAT as a fraction of duty-paid, e.g. 0.10 = 10%% (default 0.10 / config)",
    )
    report.add_argument(
        "--handling",
        type=float,
        default=None,
        help="flat handling/clearance, USD per kg (default 0.10, est. / config)",
    )

    _add_quote_parser(sub)
    _add_breakeven_parser(sub)
    _add_status_parser(sub)
    return parser


def _add_quote_parser(sub: argparse._SubParsersAction) -> None:
    """The export build-up subcommand (#228): farm-gate → EXW → FOB (USD/kg green)."""
    quote = sub.add_parser(
        "quote",
        help="export cost build-up: farm-gate → EXW → FOB (USD), for export to Laem Chabang",
    )
    quote.add_argument(
        "--entry",
        choices=["cherry", "natural", "parchment", "green"],
        required=True,
        help="purchase basis / entry point (selects the green-bean conversion + stages)",
    )
    quote.add_argument(
        "--type",
        choices=["arabica", "robusta"],
        required=True,
        help="coffee type",
    )
    quote.add_argument(
        "--farm-gate",
        dest="farm_gate",
        type=float,
        required=True,
        help="farm-gate price per PURCHASED kg (in --currency; required user input)",
    )
    quote.add_argument(
        "--currency",
        choices=["LAK", "USD"],
        default="LAK",
        help="farm-gate currency (default LAK → converted to USD via the FX rate)",
    )
    quote.add_argument(
        "--config",
        dest="config",
        default=None,
        help=f"TOML config (default: ./{_DEFAULT_CONFIG_NAME} if present)",
    )
    qrate = quote.add_mutually_exclusive_group()
    qrate.add_argument(
        "--rate",
        type=float,
        default=None,
        help="explicit USD→LAK rate — bypasses the cache and fetch entirely",
    )
    qrate.add_argument(
        "--live-rate",
        action="store_true",
        help="cache-aware USD→LAK rate (fresh cache → serve; else fetch from BCEL)",
    )
    qrate.add_argument(
        "--refresh-rate",
        action="store_true",
        help="force a fresh BCEL fetch ignoring cache TTL",
    )
    # Export build-up overrides — all default None so the resolver applies
    # flag > config ([export]/[processing]) > entry×type default.
    quote.add_argument(
        "--conversion-ratio",
        dest="conversion_ratio",
        type=float,
        default=None,
        help="purchased kg per 1 kg green (overrides the entry×type default)",
    )
    quote.add_argument(
        "--reject-pct",
        dest="reject_pct",
        type=float,
        default=None,
        help="reject fraction at grading, [0,1) (default 0.08)",
    )
    quote.add_argument(
        "--wet", type=float, default=None, help="wet-processing fee, USD/kg green"
    )
    quote.add_argument(
        "--hulling", type=float, default=None, help="hulling fee, USD/kg green"
    )
    quote.add_argument(
        "--grading", type=float, default=None, help="grading fee, USD/kg green"
    )
    quote.add_argument(
        "--packaging", type=float, default=None, help="packaging fee, USD/kg green"
    )
    quote.add_argument(
        "--warehousing",
        type=float,
        default=None,
        help="warehousing/financing, USD/kg green",
    )
    quote.add_argument(
        "--margin",
        type=float,
        default=None,
        help="exporter gross margin, [0,1) (default 0.20)",
    )
    quote.add_argument(
        "--inland",
        type=float,
        default=None,
        help="inland trucking (origin→border), USD/kg green",
    )
    quote.add_argument(
        "--clearance",
        type=float,
        default=None,
        help="Lao export clearance/broker, USD/kg green",
    )
    quote.add_argument(
        "--docs", type=float, default=None, help="docs (phyto/CoO/Form D), USD/kg green"
    )
    quote.add_argument(
        "--border", type=float, default=None, help="border crossing, USD/kg green"
    )
    quote.add_argument(
        "--transit",
        type=float,
        default=None,
        help="transit trucking (border→Laem Chabang), USD/kg green",
    )
    quote.add_argument(
        "--thc",
        type=float,
        default=None,
        help="foreign-port terminal handling, USD/kg green",
    )
    quote.add_argument(
        "--export-levy-pct",
        dest="export_levy_pct",
        type=float,
        default=None,
        help="export levy as a fraction of FOB-before-levy, [0,1) (DEFAULT 0 — ⚠ confirm)",
    )
    qty = quote.add_mutually_exclusive_group()
    qty.add_argument(
        "--qty-mt",
        dest="qty_mt",
        type=float,
        default=None,
        help="quantity in metric tonnes → total",
    )
    qty.add_argument(
        "--qty-kg",
        dest="qty_kg",
        type=float,
        default=None,
        help="quantity in kg green → total",
    )
    quote.add_argument(
        "--out",
        dest="out_path",
        default=None,
        help="also write the full itemized cost_breakdown as a one-row CSV to PATH "
        "(stdout EXW/FOB output is unchanged)",
    )
    quote.add_argument(
        "--delivery-mode",
        dest="delivery_mode",
        choices=["exw", "fob_laem_chabang", "dap_bonded_binh_duong"],
        default="fob_laem_chabang",
        help="delivery term/destination (#229): exw (factory gate), fob_laem_chabang "
        "(default, Lao→Thai port), or dap_bonded_binh_duong (delivered to LDC's "
        "bonded warehouse in Binh Duong, VN — no port THC)",
    )
    quote.add_argument(
        "--bonded-delivery",
        dest="bonded_delivery",
        type=float,
        default=None,
        help="bonded-warehouse delivery/in-gate handling, USD/kg green "
        "(only applies in dap_bonded_binh_duong mode)",
    )
    quote.add_argument(
        "--ico-price",
        dest="ico_price",
        type=float,
        default=None,
        help="ICO benchmark value in its native unit (#244): a per-run market input "
        "that adds a COST-vs-PRICE-vs-MARGIN block (price = ICO × (1+differential))",
    )
    quote.add_argument(
        "--ico-unit",
        dest="ico_unit",
        choices=["auto", "usc_lb", "usd_mt"],
        default="auto",
        help="ICO benchmark unit: auto infers from --type (arabica→usc_lb ICE 'C', "
        "robusta→usd_mt London); override to quote cross-unit",
    )
    quote.add_argument(
        "--ico-differential",
        dest="ico_differential",
        type=float,
        default=None,
        help="Lao-origin price differential vs the ICO benchmark, [(-1, ∞)]. "
        "-0.30 is a conservative floor, NOT a market estimate — real channels range from "
        "+0.15 to +2.20 (commodity robusta Thailand +23%%; specialty arabica EU/Japan "
        "+81%%–+217%%). See docs/research/coffee-export-cost-model.md § ICO-benchmark "
        "channel ranges; confirm with your buyer. "
        "flag > [export].ico_differential > -0.30",
    )
    quote.add_argument(
        "--compare",
        action="store_true",
        help="print all delivery modes (exw / fob_laem_chabang / dap_bonded_binh_duong) "
        "side-by-side for the same inputs (ignores --delivery-mode; with --ico-price "
        "adds a per-mode margin %%; not supported with --out)",
    )


def _add_export_cost_flags(
    p: argparse.ArgumentParser, *, ico_price_required: bool = False
) -> None:
    """Add the export cost/pricing flags shared by export subcommands (#259).

    bst-lean: duplicated export-cost flags (quote defines the same set inline in
    _add_quote_parser; this helper redefines them for breakeven).
      ceiling: 2 consumers (quote + breakeven).
      upgrade-trigger: a 3rd consumer OR a shared-flag change (name/default/help drift).
      owner: ENGIN.
      review-date: the next breakeven/quote flag edit.
      rollback-path: extract _add_export_cost_flags and reuse it in BOTH quote and
        breakeven (deferred now because quote's flags are interleaved with quote-only
        flags --farm-gate/--margin/--qty/--out/--compare, so a single shared call would
        reorder quote's --help — not behavior-preserving; see #259).
    """
    p.add_argument(
        "--entry",
        choices=["cherry", "natural", "parchment", "green"],
        required=True,
        help="purchase basis / entry point (selects the green-bean conversion + stages)",
    )
    p.add_argument(
        "--type", choices=["arabica", "robusta"], required=True, help="coffee type"
    )
    p.add_argument(
        "--currency",
        choices=["LAK", "USD"],
        default="LAK",
        help="farm-gate currency (default LAK → the max farm-gate is also shown in LAK)",
    )
    p.add_argument(
        "--config",
        dest="config",
        default=None,
        help=f"TOML config (default: ./{_DEFAULT_CONFIG_NAME} if present)",
    )
    rate = p.add_mutually_exclusive_group()
    rate.add_argument(
        "--rate",
        type=float,
        default=None,
        help="explicit USD→LAK rate — bypasses the cache and fetch entirely",
    )
    rate.add_argument(
        "--live-rate",
        action="store_true",
        help="cache-aware USD→LAK rate (fresh cache → serve; else fetch from BCEL)",
    )
    rate.add_argument(
        "--refresh-rate",
        action="store_true",
        help="force a fresh BCEL fetch ignoring cache TTL",
    )
    p.add_argument(
        "--conversion-ratio",
        dest="conversion_ratio",
        type=float,
        default=None,
        help="purchased kg per 1 kg green (overrides the entry×type default)",
    )
    p.add_argument(
        "--reject-pct",
        dest="reject_pct",
        type=float,
        default=None,
        help="reject fraction at grading, [0,1) (default 0.08)",
    )
    p.add_argument(
        "--wet", type=float, default=None, help="wet-processing fee, USD/kg green"
    )
    p.add_argument(
        "--hulling", type=float, default=None, help="hulling fee, USD/kg green"
    )
    p.add_argument(
        "--grading", type=float, default=None, help="grading fee, USD/kg green"
    )
    p.add_argument(
        "--packaging", type=float, default=None, help="packaging fee, USD/kg green"
    )
    p.add_argument(
        "--warehousing",
        type=float,
        default=None,
        help="warehousing/financing, USD/kg green",
    )
    p.add_argument(
        "--inland",
        type=float,
        default=None,
        help="inland trucking (origin→border), USD/kg green",
    )
    p.add_argument(
        "--clearance",
        type=float,
        default=None,
        help="Lao export clearance/broker, USD/kg green",
    )
    p.add_argument(
        "--docs", type=float, default=None, help="docs (phyto/CoO/Form D), USD/kg green"
    )
    p.add_argument(
        "--border", type=float, default=None, help="border crossing, USD/kg green"
    )
    p.add_argument(
        "--transit",
        type=float,
        default=None,
        help="transit trucking (border→destination), USD/kg green",
    )
    p.add_argument(
        "--thc",
        type=float,
        default=None,
        help="foreign-port terminal handling, USD/kg green",
    )
    p.add_argument(
        "--export-levy-pct",
        dest="export_levy_pct",
        type=float,
        default=None,
        help="export levy as a fraction of delivered-before-levy, [0,1) (DEFAULT 0 — ⚠ confirm)",
    )
    p.add_argument(
        "--delivery-mode",
        dest="delivery_mode",
        choices=["exw", "fob_laem_chabang", "dap_bonded_binh_duong"],
        default="fob_laem_chabang",
        help="delivery term/destination (#229): exw / fob_laem_chabang (default) / "
        "dap_bonded_binh_duong (LDC bonded warehouse, Binh Duong VN — no port THC)",
    )
    p.add_argument(
        "--bonded-delivery",
        dest="bonded_delivery",
        type=float,
        default=None,
        help="bonded-warehouse delivery/in-gate handling, USD/kg green "
        "(only applies in dap_bonded_binh_duong mode)",
    )
    p.add_argument(
        "--ico-price",
        dest="ico_price",
        type=float,
        default=None,
        required=ico_price_required,
        help="ICO benchmark value in its native unit (the market sell price; "
        "price = ICO × (1 + differential))",
    )
    p.add_argument(
        "--ico-unit",
        dest="ico_unit",
        choices=["auto", "usc_lb", "usd_mt"],
        default="auto",
        help="ICO benchmark unit: auto infers from --type (arabica→usc_lb, robusta→usd_mt)",
    )
    p.add_argument(
        "--ico-differential",
        dest="ico_differential",
        type=float,
        default=None,
        help="Lao-origin price differential vs the ICO benchmark. "
        "-0.30 is a conservative floor, NOT a market estimate — real channels range from "
        "+0.15 to +2.20 (commodity robusta Thailand +23%%; specialty arabica EU/Japan "
        "+81%%–+217%%). See docs/research/coffee-export-cost-model.md § ICO-benchmark "
        "channel ranges; confirm with your buyer. "
        "flag > [export].ico_differential > -0.30",
    )


def _add_breakeven_parser(sub: argparse._SubParsersAction) -> None:
    """The buying-side ceiling subcommand (#259): target-margin + market price → max farm-gate."""
    breakeven = sub.add_parser(
        "breakeven",
        help="max farm-gate price for a target margin (inverts the cost engine): "
        "target-margin + ICO/market price → most you can pay the farmer",
    )
    _add_export_cost_flags(breakeven, ico_price_required=True)
    breakeven.add_argument(
        "--target-margin",
        dest="target_margin",
        type=float,
        required=True,
        help="target gross margin as a fraction [0,1) (e.g. 0.30 = 30%%)",
    )


def _discover_config(
    args: argparse.Namespace, parser: argparse.ArgumentParser
) -> str | None:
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


def _bcel_warning_fetcher() -> float:
    """Fetch the BCEL rate; on failure print a warning to stderr, then re-raise.

    The re-raise is caught by ``fx_cache.resolve_rate`` (→ treated as a failed fetch);
    the warning still surfaces. Monkeypatch-friendly (calls the module-global
    ``bcel_fetcher``).
    """
    try:
        return bcel_fetcher()
    except Exception:
        print(
            f"Warning: live rate unavailable, using last-known {LAST_KNOWN_RATE}",
            file=sys.stderr,
        )
        raise


def _resolve_rate(args: argparse.Namespace, cfg: ConfigValues) -> float | None:
    """Resolve the USD→LAK exchange rate for ``report`` (#226 cache-aware).

    ``--rate X`` → ``X`` verbatim (bypass). ``--live-rate`` / ``--refresh-rate`` →
    :func:`bst_coffee.fx_cache.resolve_rate` over the XDG cache. No flag → ``None``
    (default unchanged: ``calculate_lak_cost`` then uses ``LAST_KNOWN_RATE``).
    """
    if args.rate is not None:
        return args.rate
    if not (args.live_rate or args.refresh_rate):
        return None
    return fx_cache.resolve_rate(
        fetcher=_bcel_warning_fetcher,
        now=time.time(),
        ttl_seconds=cfg.fx_ttl_seconds or fx_cache.DEFAULT_TTL_SECONDS,
        cache_path=_xdg_cache_path(),
        last_known=LAST_KNOWN_RATE,
        force=args.refresh_rate,
    )


def _resolve_fx_rate(args: argparse.Namespace, cfg: ConfigValues) -> tuple[float, str]:
    """Resolve a CONCRETE USD→LAK rate (+ a source label) for ``quote`` (#228).

    Unlike ``report`` (which may pass ``None`` downstream), ``quote`` needs an actual
    number to divide a LAK farm-gate price by, and prints it. ``--rate`` → explicit;
    ``--live-rate`` / ``--refresh-rate`` → the cache-aware fetch; no flag →
    ``LAST_KNOWN_RATE``.
    """
    if args.rate is not None:
        return args.rate, "explicit --rate"
    if args.live_rate or args.refresh_rate:
        rate = fx_cache.resolve_rate(
            fetcher=_bcel_warning_fetcher,
            now=time.time(),
            ttl_seconds=cfg.fx_ttl_seconds or fx_cache.DEFAULT_TTL_SECONDS,
            cache_path=_xdg_cache_path(),
            last_known=LAST_KNOWN_RATE,
            force=args.refresh_rate,
        )
        return rate, "live/cache"
    return LAST_KNOWN_RATE, "last-known default"


def _resolve_qty_kg(args: argparse.Namespace) -> float | None:
    """Quantity in kg green for a total line, or ``None`` (per-kg/MT/container only)."""
    if args.qty_kg is not None:
        return args.qty_kg
    if args.qty_mt is not None:
        return args.qty_mt * 1000.0
    return None


def _run_report(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """The legacy import-direction landed-cost report (CSV → CSV)."""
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


_LEVY_WARNING = (
    "⚠ export levy assumed 0% (zero-rated) — CONFIRM zero-rated vs ~10% "
    "unfinished-goods VAT with Lao Customs; at ~$4/kg a 10% levy adds ~$0.40/kg."
)

# Per-mode label for the delivered line (#229). ``exw`` → the EXW base IS the
# delivered price (no second line); the others print a labeled delivered line.
# ``fob_laem_chabang`` stays "FOB" so the default output is byte-identical to #228.
_MODE_LABEL = {
    "exw": "EXW (factory gate)",
    "fob_laem_chabang": "FOB",
    "dap_bonded_binh_duong": "DAP bonded (LDC Binh Duong)",
}

# Shown (stderr) whenever the ICO pricing block is used (#244) — the −30% Lao-origin
# differential is a labeled estimate, like the levy.
_ICO_DIFF_WARNING = (
    "⚠ Lao-origin differential assumed -30% — confirm your buyer's actual differential."
)


def _render_compare_table(
    args: argparse.Namespace,
    params: object,
    farm_gate_usd: float,
    qty_kg: float | None,
    ico: dict | None,
) -> None:
    """Print the #257 side-by-side delivery-mode comparison table.

    The delivered (cost-plus) price per mode comes from the pure
    :func:`compare_delivery_modes`; when ``ico`` is set, a per-mode margin % is added
    (the ICO ``price`` is mode-independent, the pure cost varies by mode) and the
    highest-margin mode is marked. Without ``ico`` there is no "best" marker — a higher
    delivered price is a different service level, not "worse".
    """
    print("(--compare: showing all delivery modes; --delivery-mode ignored)")
    prices = compare_delivery_modes(farm_gate_usd, params)  # type: ignore[arg-type]

    margins: dict[str, float] = {}
    best_mode = None
    if ico is not None:
        for m in DELIVERY_MODE_ORDER:
            cost = delivered_cost_pure(farm_gate_usd, replace(params, delivery_mode=m))  # type: ignore[type-var]
            margins[m] = margin_of(ico["price"], cost)[1]
        best_mode = max(DELIVERY_MODE_ORDER, key=lambda m: margins[m])

    header = f"{'Mode':<25} | {'USD/kg':>8} | {'USD/MT':>9} | {'USD/container':>13}"
    if qty_kg is not None:
        header += f" | {'USD total':>13}"
    if ico is not None:
        header += f" | {'margin %':>8}"
    print(header)
    for m in DELIVERY_MODE_ORDER:
        per_kg = prices[m]
        row = (
            f"{m:<25} | {per_kg:>8.4f} | {per_kg * 1000:>9.2f} | "
            f"{per_kg * CONTAINER_KG:>13.2f}"
        )
        if qty_kg is not None:
            row += f" | {per_kg * qty_kg:>13.2f}"
        if ico is not None:
            row += f" | {margins[m] * 100:>7.1f}%"
            if m == best_mode:
                row += "  ★"
        print(row)

    if ico is not None:
        print(
            f"ICO benchmark {ico['ico_usd']:.4f} USD/kg "
            f"({args.ico_price:g} {ico['unit']}) → PRICE {ico['price']:.4f} USD/kg "
            f"(differential {ico['differential']:g}); the price is the same for every mode."
        )
        print(
            f"★ highest margin ({best_mode} — least service; "
            "the right Incoterm is buyer-driven, not margin-driven)."
        )
    else:
        print(
            'Note: a higher delivered price is a different SERVICE LEVEL, not "worse" '
            "(the seller carries more of the logistics). Add --ico-price for a per-mode "
            "margin %."
        )


def _run_quote(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """The export build-up quote (#228): scalar inputs → EXW + FOB to stdout."""
    if args.compare and args.out_path is not None:
        parser.error("--out is not supported with --compare")  # exit 2
    config_path = _discover_config(args, parser)  # may exit 2 on a missing --config
    try:
        cfg = _load_config(config_path)  # ValueError → exit 1
        if args.currency == "LAK":
            rate, source = _resolve_fx_rate(args, cfg)
            farm_gate_usd = args.farm_gate / rate
        else:
            rate = source = None
            farm_gate_usd = args.farm_gate
        params = resolve_export_params(
            cfg,
            entry_point=args.entry,
            coffee_type=args.type,
            conversion_ratio=args.conversion_ratio,
            reject_pct=args.reject_pct,
            wet=args.wet,
            hulling=args.hulling,
            grading=args.grading,
            packaging=args.packaging,
            warehousing=args.warehousing,
            margin=args.margin,
            inland=args.inland,
            clearance=args.clearance,
            docs=args.docs,
            border=args.border,
            transit=args.transit,
            thc=args.thc,
            export_levy_pct=args.export_levy_pct,
            delivery_mode=args.delivery_mode,
            bonded_delivery=args.bonded_delivery,
            ico_differential=args.ico_differential,
        )
        breakdown = cost_breakdown(farm_gate_usd, params)
        # ICO-benchmark pricing block (#244) — computed up-front so a bad --ico-price
        # exits 1 BEFORE any stdout; printed below after the existing cost lines.
        ico = None
        if args.ico_price is not None:
            unit = (
                args.ico_unit
                if args.ico_unit != "auto"
                else ("usc_lb" if args.type == "arabica" else "usd_mt")
            )
            ico_usd = ico_to_usd_per_kg(args.ico_price, unit)  # ValueError → exit 1
            differential = params.ico_differential
            price = realized_price(ico_usd, differential)
            cost = delivered_cost_pure(farm_gate_usd, params)  # pure cost for the mode
            margin_usd, margin_pct = margin_of(price, cost)
            ico = {
                "unit": unit,
                "ico_usd": ico_usd,
                "differential": differential,
                "price": price,
                "cost": cost,
                "margin_usd": margin_usd,
                "margin_pct": margin_pct,
            }
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except ZeroDivisionError:  # --rate 0 (or a 0 cached rate) on a LAK price
        print("Error: USD→LAK rate must be positive", file=sys.stderr)
        return 1

    print(f"{args.entry} · {args.type} · farm-gate {args.farm_gate} {args.currency}/kg")
    if args.currency == "LAK":
        print(
            f"FX rate (USD→LAK): {rate} ({source}) → {farm_gate_usd:.4f} USD/kg purchased"
        )
    qty_kg = _resolve_qty_kg(args)
    if args.compare:
        # #257: side-by-side over all modes (ignores --delivery-mode; --out errored above).
        _render_compare_table(args, params, farm_gate_usd, qty_kg, ico)
        if params.export_levy_pct == 0:
            print(_LEVY_WARNING, file=sys.stderr)
        if ico is not None:
            print(_ICO_DIFF_WARNING, file=sys.stderr)
        return 0
    # The EXW base is always printed; then the delivered line, labeled per mode (#229).
    # In ``exw`` mode the EXW base IS the delivered price → no second line. For
    # ``fob_laem_chabang`` this is byte-identical to #228 ("EXW:" then "FOB:").
    lines = [("EXW", breakdown["exw"])]
    if args.delivery_mode != "exw":
        lines.append((_MODE_LABEL[args.delivery_mode], breakdown["delivered"]))
    for label, per_kg in lines:
        line = (
            f"{label}: {per_kg:.4f} USD/kg | {per_kg * 1000:.2f} USD/MT | "
            f"{per_kg * CONTAINER_KG:.2f} USD/container ({int(CONTAINER_KG)} kg)"
        )
        if qty_kg is not None:
            line += f" | {per_kg * qty_kg:.2f} USD total ({qty_kg:g} kg)"
        print(line)
    if params.export_levy_pct == 0:
        print(_LEVY_WARNING, file=sys.stderr)

    if ico is not None:
        # Additive COST-vs-PRICE-vs-MARGIN block (#244) — the ICO-anchored export view,
        # for the chosen delivery mode. COST is the PURE build-up (margin=0), distinct
        # from the cost-plus delivered line above.
        print(f"ICO pricing (delivery: {_MODE_LABEL[args.delivery_mode]}):")
        print(
            f"  delivered COST:    {ico['cost']:.4f} USD/kg   (pure build-up, no markup)"
        )
        print(
            f"  ICO reference:     {ico['ico_usd']:.4f} USD/kg   ({args.ico_price:g} {ico['unit']})"
        )
        print(
            f"  PRICE (ICO+diff):  {ico['price']:.4f} USD/kg   (differential {ico['differential']:g})"
        )
        print(
            f"  MARGIN:            {ico['margin_usd']:.4f} USD/kg   ({ico['margin_pct'] * 100:.1f}%)"
        )
        print(_ICO_DIFF_WARNING, file=sys.stderr)

    if args.out_path is not None:
        # P2 (#235): also persist the FULL itemized build-up — context inputs first,
        # then every cost_breakdown line item in its first-seen order. Reuse the pure
        # write_price_rows (header = the row's keys in insertion order); the breakdown
        # model is untouched (presentation-only add).
        row: dict = {
            "entry": args.entry,
            "coffee_type": args.type,
            "farm_gate": args.farm_gate,
            "currency": args.currency,
            "fx_rate_used": rate,  # the resolved USD→LAK rate (None for a USD price)
        }
        if qty_kg is not None:
            row["qty"] = qty_kg
        row.update(breakdown)  # the 20 line items, float values preserved
        if ico is not None:  # #244 ICO pricing columns — only when --ico-price set
            row.update(
                {
                    "ico_price": args.ico_price,
                    "ico_unit": ico["unit"],
                    "ico_usd_per_kg": ico["ico_usd"],
                    "ico_differential": ico["differential"],
                    "realized_price": ico["price"],
                    "delivered_cost_pure": ico["cost"],
                    "margin_usd": ico["margin_usd"],
                    "margin_pct": ico["margin_pct"],
                }
            )
        write_price_rows([row], args.out_path)
    return 0


def _run_breakeven(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """The buying-side ceiling (#259): target-margin + market price → max farm-gate."""
    config_path = _discover_config(args, parser)  # may exit 2 on a missing --config
    try:
        cfg = _load_config(config_path)  # ValueError → exit 1
        if args.currency == "LAK":
            rate, source = _resolve_fx_rate(args, cfg)
            if rate <= 0:
                raise ValueError("USD→LAK rate must be positive")
        else:
            rate = source = None
        params = resolve_export_params(
            cfg,
            entry_point=args.entry,
            coffee_type=args.type,
            conversion_ratio=args.conversion_ratio,
            reject_pct=args.reject_pct,
            wet=args.wet,
            hulling=args.hulling,
            grading=args.grading,
            packaging=args.packaging,
            warehousing=args.warehousing,
            inland=args.inland,
            clearance=args.clearance,
            docs=args.docs,
            border=args.border,
            transit=args.transit,
            thc=args.thc,
            export_levy_pct=args.export_levy_pct,
            delivery_mode=args.delivery_mode,
            bonded_delivery=args.bonded_delivery,
            ico_differential=args.ico_differential,
        )
        unit = (
            args.ico_unit
            if args.ico_unit != "auto"
            else ("usc_lb" if args.type == "arabica" else "usd_mt")
        )
        ico_usd = ico_to_usd_per_kg(args.ico_price, unit)  # ValueError → exit 1
        price = realized_price(ico_usd, params.ico_differential)
        # ValueError (target∉[0,1) / a≤0 / forward-check fail / price≤0) → exit 1.
        max_fg_usd = max_farm_gate_for_margin(args.target_margin, price, params)
        max_cost = price * (1.0 - args.target_margin)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(
        f"breakeven: {args.entry} · {args.type} · delivery {args.delivery_mode} · "
        f"target margin {args.target_margin * 100:.1f}%"
    )
    if args.currency == "LAK":
        print(f"FX rate (USD→LAK): {rate} ({source})")
    print(
        f"sell PRICE (ICO+diff): {price:.4f} USD/kg green   "
        f"({args.ico_price:g} {unit}, differential {params.ico_differential:g})"
    )
    print(
        f"max delivered COST:    {max_cost:.4f} USD/kg green   "
        f"(= price × (1 − {args.target_margin:g}))"
    )

    if max_fg_usd < 0:
        b = delivered_cost_pure(0.0, params)
        print(
            f"INFEASIBLE: even free coffee can't hit a {args.target_margin * 100:.1f}% "
            f"margin — fixed processing+logistics ({b:.4f} USD/kg) exceed the cost "
            f"ceiling ({max_cost:.4f}).",
            file=sys.stderr,
        )
        return 1

    line = f"MAX FARM-GATE:         {max_fg_usd:.4f} USD/kg"
    if args.currency == "LAK":
        line += f" | {max_fg_usd * rate:.2f} LAK/kg"
    line += " (purchased / entry material)"
    print(line)
    if params.export_levy_pct == 0:
        print(_LEVY_WARNING, file=sys.stderr)
    return 0


#: The repository this tooling targets. Shipped for months as
#: ``BizEraERP/bst-coffee``, which has never existed (#443) — every `gh` call the
#: status board made 404'd, and the board reported "all clear".
#:
#: `scripts/pre-push-gate.sh` declares the same slug as `BST_REPO`'s default.
#: `tests/test_status_board.py` asserts the two agree with each other and with
#: `git remote get-url origin`, rather than adding a third copy of the string.
DEFAULT_STATUS_REPO = "bstBizEra/bst-sa"

#: Printed where a section's rows would go when `gh` could not answer.
#:
#: The defect in #443 was not the wrong slug — it was that `_gh` returned ``[]``
#: on failure, so a 404 rendered as "(no open missions)" and exited 0. An
#: unreachable repo and a quiet one produced byte-identical output, which is
#: precisely why nobody noticed the board had been pointing at a nonexistent
#: repository. "Unknown" is a third state and must look like one.
_STATUS_UNREACHABLE = (
    "  ‼ UNREACHABLE — gh could not read this; NOT an empty list, unknown"
)


def _add_status_parser(sub: argparse._SubParsersAction) -> None:
    """P4 status board subcommand (#337): print a one-pane ops summary."""
    sp = sub.add_parser("status", help="print bstSA ops status board")
    sp.add_argument(
        "--json", action="store_true", help="emit raw JSON instead of the board"
    )
    sp.add_argument(
        "--repo",
        default=DEFAULT_STATUS_REPO,
        # Interpolated, not retyped. The default and the sentence describing it
        # were two separate literals, which is how `--help` came to advertise a
        # slug the parser no longer used. One source cannot disagree with itself.
        help=f"GitHub repo slug (default: {DEFAULT_STATUS_REPO})",
    )


#: Rollup entries arrive as one of two GraphQL types and they do not share a
#: field. `CheckRun` (what GitHub Actions emits) carries `status` for progress
#: and `conclusion` for the outcome; `StatusContext` (the legacy commit-status
#: API) carries `state` for both. The original code read `state` only, so every
#: Actions entry resolved to `""`, no branch matched, and the function fell
#: through to its final `return "CI ?"` — on every PR, since this repo moved to
#: Actions. "Unknown" is a plausible-looking answer, which is why it survived.
_CI_FAILED = frozenset(
    {"FAILURE", "ERROR", "TIMED_OUT", "CANCELLED", "STARTUP_FAILURE"}
)
_CI_RUNNING = frozenset({"PENDING", "QUEUED", "IN_PROGRESS", "WAITING", "REQUESTED"})
_CI_PASSED = frozenset({"SUCCESS", "NEUTRAL", "SKIPPED"})


def _ci_entry_state(entry: dict) -> str:
    """The one state word for a rollup entry, whichever type it is.

    A `CheckRun` that has not finished has `conclusion: null`, so progress is
    read from `status`; a finished one is judged by `conclusion`. A
    `StatusContext` has neither and uses `state`. Anything unrecognised returns
    `""`, which the caller treats as unknown rather than as passing.
    """
    if "conclusion" in entry or "status" in entry:
        conclusion = entry.get("conclusion")
        if conclusion:
            return str(conclusion).upper()
        return str(entry.get("status") or "").upper()
    return str(entry.get("state") or "").upper()


def _status_ci_label(rollup: list[dict]) -> str:
    """Map a PR's statusCheckRollup list to a short CI label.

    `CI ?` means **no checks reported**, or an entry this function could not
    read. It must never mean "the checks passed but the shape confused us" —
    that is the defect this replaced (#449).
    """
    if not rollup:
        return "CI ?"
    states = {_ci_entry_state(entry) for entry in rollup}
    if states & _CI_FAILED:
        return "CI ✗"
    if states & _CI_RUNNING:
        return "CI …"
    if states and states <= _CI_PASSED:
        return "CI ✓"
    return "CI ?"


def _count_rrr_rows(index_path: str) -> int:
    """Count '| rrr-' prefix rows in INDEX.md; -1 on error."""
    try:
        with open(index_path, encoding="utf-8") as fh:
            return sum(1 for line in fh if line.lstrip().startswith("| rrr-"))
    except OSError:
        return -1


def _render_status_board(
    missions: list[dict] | None,
    prs: list[dict] | None,
    rrr_count: int,
    last_commit: str,
    repo: str | None = None,
) -> str:
    """Render the ops status board as a plain-text string.

    ``None`` for ``missions`` or ``prs`` means "we could not find out" and is
    rendered differently from ``[]``, which means "nothing is open". Collapsing
    the two is #443.
    """
    lines: list[str] = ["=== bstSA Status Board ==="]

    if missions is None or prs is None:
        target = f" for {repo}" if repo else ""
        lines.append(f"‼ DEGRADED — gh could not read GitHub state{target}.")
        lines.append("  Sections below marked UNREACHABLE are unknown, not empty.")
    lines.append("")

    lines.append("--- Open Missions ---")
    if missions is None:
        lines.append(_STATUS_UNREACHABLE)
    elif not missions:
        lines.append("  (no open missions)")
    else:
        for m in missions:
            lines.append(f"  #{m['number']:>4}  {m['title']}")

    lines.append("")
    lines.append("--- Open PRs ---")
    if prs is None:
        lines.append(_STATUS_UNREACHABLE)
    elif not prs:
        lines.append("  (no open PRs)")
    else:
        for pr in prs:
            ci = _status_ci_label(pr.get("statusCheckRollup") or [])
            rd = pr.get("reviewDecision") or "—"
            lines.append(f"  #{pr['number']:>4}  {ci}  {rd}  {pr['title']}")

    lines.append("")
    lines.append("--- Knowledge Health ---")
    lines.append(f"  INDEX rrr rows: {rrr_count}")

    lines.append("")
    lines.append("--- Last Commit ---")
    lines.append(f"  {last_commit}")

    return "\n".join(lines)


def _run_status(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """Fetch GitHub state and render the ops status board."""
    import json
    import subprocess

    repo = args.repo

    def _gh(extra: list[str]) -> list[dict] | None:
        """Parsed JSON array, or ``None`` when `gh` could not answer.

        The only caller is the missions fetch below, so widening the return
        type costs nothing elsewhere. It used to return ``[]`` on every failure
        mode — non-zero exit, unparseable body, a JSON object instead of an
        array — which is how a 404 became "(no open missions)" (#443).
        """
        cmd = [
            "gh",
            "api",
            "--paginate",
            "-H",
            "Accept: application/vnd.github+json",
        ] + extra
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            print(
                f"status: `gh api` exited {res.returncode}: {res.stderr.strip()}",
                file=sys.stderr,
            )
            return None
        try:
            data = json.loads(res.stdout)
        except json.JSONDecodeError:
            print("status: `gh api` returned a body that is not JSON", file=sys.stderr)
            return None
        if not isinstance(data, list):
            print("status: `gh api` returned JSON that is not a list", file=sys.stderr)
            return None
        return data

    missions = _gh([f"/repos/{repo}/issues?labels=mission&state=open&per_page=100"])
    pr_raw = subprocess.run(
        [
            "gh",
            "pr",
            "list",
            "--repo",
            repo,
            "--state",
            "open",
            "--limit",
            "50",
            "--json",
            "number,title,statusCheckRollup,reviewDecision",
        ],
        capture_output=True,
        text=True,
    )
    prs: list[dict] | None
    if pr_raw.returncode != 0:
        print(
            f"status: `gh pr list` exited {pr_raw.returncode}: {pr_raw.stderr.strip()}",
            file=sys.stderr,
        )
        prs = None
    else:
        try:
            parsed = json.loads(pr_raw.stdout)
        except json.JSONDecodeError:
            print(
                "status: `gh pr list` returned a body that is not JSON", file=sys.stderr
            )
            prs = None
        else:
            prs = parsed if isinstance(parsed, list) else None
            if prs is None:
                print(
                    "status: `gh pr list` returned JSON that is not a list",
                    file=sys.stderr,
                )

    repo_root = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )
    index_path = os.path.join(repo_root, "memory", "INDEX.md")
    rrr_count = _count_rrr_rows(index_path)

    last_res = subprocess.run(
        ["git", "log", "-1", "--oneline"],
        capture_output=True,
        text=True,
        cwd=repo_root,
    )
    last_commit = (
        last_res.stdout.strip() if last_res.returncode == 0 else "(unavailable)"
    )

    # Exit non-zero when any section is unknown. A board is read by scripts and
    # by cron as well as by people; "all clear, RC=0" while blind to GitHub is
    # the failure #443 describes. `null` (not `[]`) carries the same signal
    # through --json.
    rc = 1 if (missions is None or prs is None) else 0

    if getattr(args, "json", False):
        import json as _json

        print(
            _json.dumps(
                {
                    "missions": missions,
                    "prs": prs,
                    "rrr_count": rrr_count,
                    "last_commit": last_commit,
                },
                indent=2,
            )
        )
        return rc

    print(_render_status_board(missions, prs, rrr_count, last_commit, repo=repo))
    return rc


def _force_utf8_output() -> None:
    """Make stdout/stderr encode this CLI's help text on any console.

    The help strings use `→`, `×`, `∞`, `⚠` and em dashes — 30-odd of them, and
    they carry meaning: "farm-gate → EXW → FOB" is the build-up, not decoration.

    A legacy Windows console defaults to cp1252, which cannot encode any of
    them, so `bst-coffee --help` died with

        UnicodeEncodeError: 'charmap' codec can't encode character '\\u2192'

    — exit 1, no output, on the first command a new user types. #402 shipped
    native Windows support and this was underneath it, because nothing had ever
    invoked the console script (see `tests/test_entry_points.py`).

    Fixed at the output boundary rather than by stripping the characters: they
    render correctly everywhere else, and rewriting them would trade real
    information for the narrowest console's limits. `errors="replace"` so that a
    console which still cannot render a glyph shows `?` instead of aborting —
    degraded output beats no output for a `--help`.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:  # pragma: no cover - not a TextIOWrapper
            continue
        with contextlib.suppress(ValueError, OSError):  # detached/closed stream
            reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    _force_utf8_output()
    parser = _build_parser()
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if args.command == "quote":
        return _run_quote(args, parser)
    if args.command == "breakeven":
        return _run_breakeven(args, parser)
    if args.command == "status":
        return _run_status(args, parser)
    return _run_report(args, parser)


if __name__ == "__main__":
    raise SystemExit(main())
