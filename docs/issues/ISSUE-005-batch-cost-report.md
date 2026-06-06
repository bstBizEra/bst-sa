# [Phase 2] Batch Cost Report: rows of ICO prices → landed costs

## Summary

Compose the earlier functions: take a list of parsed rows (e.g. from a CSV) of ICO prices and return
each row enriched with its LAK landed cost, reusing `calculate_lak_cost` (Issue #1). This is the
"it all fits together" Phase 2 task — still a pure transform (the caller does file I/O).

## Input / Output

- **Input:** `rows` — `list[dict]`, each with a `price_usd` key (str or float).
- **Input (optional):** `exchange_rate` — shared rate applied to every row (float).
- **Output:** `list[dict]` — each input row copied and augmented with a `lak_cost` key (float ≥ 0).

## Suggested signature

```python
def build_cost_report(rows: list[dict], exchange_rate: float | None = None) -> list[dict]:
    ...
```

## Logic

- For each row: parse `price_usd` to float, call `calculate_lak_cost(price_usd, exchange_rate)`,
  attach `lak_cost`. Do not mutate the input rows (return new dicts).
- Empty input → empty list.
- A row whose `price_usd` is missing or non-numeric → raise `ValueError` naming the row index.

## Acceptance Criteria

- [ ] Returns a `list[dict]` of the **same length** as the valid input.
- [ ] Empty list in → empty list out (no crash).
- [ ] Each output row keeps its original keys **plus** a `lak_cost` (float ≥ 0).
- [ ] A bad/non-numeric `price_usd` → `ValueError` that identifies the offending row index.
- [ ] Input rows are not mutated in place.
- [ ] Reuses `calculate_lak_cost` (does **not** re-implement the formula).

## Tests Required

- [ ] `test_normal_batch` — 3 valid rows → 3 rows each with `lak_cost > 0`.
- [ ] `test_empty` — `[]` → `[]`.
- [ ] `test_bad_row_raises` — a row with `price_usd="abc"` → `ValueError` mentioning the index.
- [ ] `test_shared_rate` — passing `exchange_rate` applies the same rate to all rows.
- [ ] `test_input_not_mutated` — original `rows` unchanged after the call.

## Out of Scope (no scope creep)

- No file reading/writing or CSV parsing (caller handles I/O; this is a pure transform).
- No CLI, async, or parallelism.
- No new pricing logic — reuse Issue #1's function.

## Definition of Done

- All tests exist and pass locally (`uv run pytest`).
- CI is green. Reviewer confirms no scope creep.
- PR merged by a human; this issue closed.
