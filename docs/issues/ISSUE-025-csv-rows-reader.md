# [Phase 2] CSV → rows reader: load CSV into `list[dict]` for the cost-report pipeline

## Summary

Read a CSV file into the `list[dict]` shape consumed by `bst_coffee.cost_report.build_cost_report`. Pure I/O wrapper — no formula, no rate logic, no batching. Required header is `price_usd`; extra columns pass through untouched. First half of the file-I/O thread (sibling: #26 writer; consumer: #27 CLI).

## Input / Output

- **Input:** `path` — CSV file path (`str | os.PathLike`).
- **Output:** `list[dict]` — one dict per data row. Every dict has at least `price_usd: float`; extra columns are preserved as `str` values so the writer in #26 can round-trip them.

## Suggested signature

```python
def read_price_rows(path: str | os.PathLike) -> list[dict]:
    ...
```

Located in `src/bst_coffee/csv_io.py` (new module; shared with #26).

## Logic

- Use the stdlib `csv.DictReader`. Header row required.
- Parse `price_usd` to `float`. All other columns stay as strings.
- Empty file (header-only, no data rows) → `[]`.
- Missing file → propagate `FileNotFoundError` (don't wrap).
- Missing `price_usd` column → `ValueError("CSV missing required column: price_usd")`.
- Non-numeric `price_usd` on row N → `ValueError` whose message identifies the row index.

## Acceptance Criteria

- [ ] Returns `list[dict]` whose length equals the number of data rows.
- [ ] Every dict has `price_usd: float`; extra columns preserved as strings.
- [ ] Header-only CSV → `[]`.
- [ ] Missing required column → `ValueError` naming `price_usd`.
- [ ] Non-numeric `price_usd` → `ValueError` naming the offending row index.
- [ ] No file *writing*. No rate lookups. No call into `build_cost_report`.

## Tests Required

- [ ] `test_well_formed` — 3-row CSV with `price_usd` + 2 extra columns → 3 dicts with correct types and preserved extras.
- [ ] `test_empty_csv` — header-only file → `[]`.
- [ ] `test_missing_column` — CSV without `price_usd` → `ValueError` mentioning the column name.
- [ ] `test_non_numeric_price` — `price_usd="abc"` on row 2 → `ValueError` mentioning index 2.
- [ ] `test_extras_preserved` — extra columns survive as strings in the output dicts.

## Out of Scope (no scope creep)

- No CSV *writing* (#26).
- No CLI (#27).
- No call into `build_cost_report` or rate lookups.
- No third-party CSV libraries — stdlib `csv` only.

## Definition of Done

- All listed tests pass locally (`uv run pytest`); CI green. Reviewer confirms scope is read-only and pure. Human merges; issue closed.
