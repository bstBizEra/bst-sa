# [Phase 2] CLI: `bst-coffee report --in INPUT.csv --out OUTPUT.csv [--rate N]`

## Summary

Expose the existing `bst_coffee` pipeline behind a real shell command. `bst-coffee report` chains #25 → `build_cost_report` → #26 to take a CSV of ICO prices and emit a CSV of LAK landed costs. First command in the `bst-coffee` CLI — sets the surface without committing to extra subcommands.

## CLI shape

```
bst-coffee report --in INPUT.csv --out OUTPUT.csv [--rate FLOAT]
```

- `--in PATH` (required) — input CSV.
- `--out PATH` (required) — output CSV.
- `--rate FLOAT` (optional) — explicit USD→LAK rate. If omitted, `build_cost_report` uses its existing default path.
- `--help` / `-h` print usage and exit 0.

## Wiring

- Use stdlib `argparse` (matches the existing stdlib-only choice; KISS).
- Expose via `pyproject.toml` `[project.scripts]`:
  ```toml
  [project.scripts]
  bst-coffee = "bst_coffee.cli:main"
  ```
- `src/bst_coffee/cli.py` defines `main(argv: list[str] | None = None) -> int` so tests can call it directly without subprocessing.

## Logic

- Parse args. If `--in` does not exist on disk → print usage error, exit 2.
- `read_price_rows(args.in_)` → `build_cost_report(rows, exchange_rate=args.rate)` → `write_price_rows(out_rows, args.out)`.
- Any `ValueError` from the pipeline (bad CSV / bad row) → print `Error: <msg>` to **stderr**, exit 1, and do **not** create or truncate `--out`.
- Success → exit 0; print one line to **stdout**: `Wrote N rows to OUTPUT.csv`.

## Acceptance Criteria

- [ ] `bst-coffee report --in good.csv --out out.csv` produces a valid CSV and exits 0.
- [ ] Missing `--in` file → exit 2 (argparse-style usage error).
- [ ] Bad CSV (non-numeric `price_usd`) → exit 1, `Error:` on stderr, `--out` not created/truncated.
- [ ] `--rate N` is honored end-to-end (override propagates to `build_cost_report`).
- [ ] `bst-coffee --help` and `bst-coffee report --help` print usage and exit 0.

## Tests Required

- [ ] `test_golden_path` — `main(["report", "--in", g, "--out", o])` → exit 0, output CSV matches expected rows.
- [ ] `test_missing_input_exits_2` — missing `--in` path → exit 2.
- [ ] `test_bad_csv_exits_1` — `price_usd="abc"` → exit 1, stderr contains `Error:`, `--out` not created.
- [ ] `test_rate_override` — `--rate 21500` is reflected in the computed `lak_cost`.
- [ ] `test_help_exits_0` — `main(["--help"])` → `SystemExit` with code 0.

## Out of Scope (no scope creep)

- No additional subcommands (`price`, `rate`, etc.) — separate issues.
- No config file / env var support.
- No third-party CLI framework (Click, Typer, etc.) — stdlib `argparse` only.
- No async, no parallel rows.

## Definition of Done

- `bst-coffee` is installable in dev (`uv run bst-coffee report --help` works after `uv sync`). All listed tests pass; CI green. Reviewer confirms one subcommand only (no creep). Human merges; issue closed.

## Depends on

- #25 (`read_price_rows`) and #26 (`write_price_rows`) merged.
