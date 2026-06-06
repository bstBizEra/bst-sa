# [Phase 2] rows → CSV writer: dump `build_cost_report` output to CSV

## Summary

Write a `list[dict]` (typically the output of `build_cost_report`) to a CSV file. Sibling of #25; together they form the file-I/O wrapper the Phase 2 close-out hinted at. Pure I/O — no formula, no rate logic, no row construction.

## Input / Output

- **Input:** `rows` — `list[dict]`. May be empty.
- **Input:** `path` — output CSV path (`str | os.PathLike`).
- **Output:** None (side-effect: file written).

## Suggested signature

```python
def write_price_rows(rows: list[dict], path: str | os.PathLike) -> None:
    ...
```

Located in `src/bst_coffee/csv_io.py` (shared with #25).

## Logic

- Use the stdlib `csv.DictWriter`.
- Header columns = keys of `rows[0]` in their order, then any keys appearing in later rows in first-seen order. Guarantees deterministic, reproducible output.
- Empty `rows` → write an empty file (0 bytes). The caller decides whether they want a header-only artifact instead — not this function's concern.
- Floats serialized via Python's default `str()` (no custom precision; tests assert byte-determinism, not a precision contract).
- Parent directory must already exist — don't auto-mkdir (Phase 3 territory).

## Acceptance Criteria

- [ ] After the call, the file exists at `path` and is parseable by `csv.DictReader`.
- [ ] Header order is deterministic (keys-of-first-row-first, then new keys in first-seen order).
- [ ] Round-trip with #25: `read_price_rows` over the written file returns rows deep-equal to the input (modulo `price_usd` re-parsed to `float`).
- [ ] Empty `rows` → empty file (0 bytes).
- [ ] Same input written twice produces byte-identical files.

## Tests Required

- [ ] `test_round_trip_with_reader` — `write → read` is identity for a 3-row input (uses #25; depends on #25 merged).
- [ ] `test_extras_preserved` — extra string columns survive the round trip.
- [ ] `test_empty_rows` — empty input → 0-byte file.
- [ ] `test_deterministic_output` — same input written twice → byte-identical files.
- [ ] `test_header_order_stable` — `[{"a":1, "b":2}, {"b":3, "a":4, "c":5}]` writes header `a,b,c`.

## Out of Scope (no scope creep)

- No CSV *reading* (#25).
- No CLI (#27).
- No directory creation — parent must exist.
- No third-party libs — stdlib `csv` only.

## Definition of Done

- All listed tests pass; round-trip test depends on #25. CI green. Reviewer confirms pure write-side. Human merges; issue closed.
