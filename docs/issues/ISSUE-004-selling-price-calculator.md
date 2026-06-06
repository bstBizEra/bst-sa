# [Phase 2] Selling-Price Calculator: landed cost → retail price at target margin

## Summary

With landed cost in LAK (Issue #1), compute a **suggested retail price** at a target gross margin.
Pure function, closes the loop from cost → price. Small Phase 2 "rhythm" task.

## Input / Output

- **Input:** `lak_cost` — landed cost in LAK (float, ≥ 0).
- **Input (optional):** `margin_pct` — target **gross** margin as a fraction, e.g. `0.30` for 30%.
  Defaults to `DEFAULT_MARGIN` (named constant).
- **Output:** `retail_price` — suggested price in LAK (float, ≥ 0).

## Suggested signature

```python
def suggest_retail_price(lak_cost: float, margin_pct: float = DEFAULT_MARGIN) -> float:
    ...
```

## Formula

Gross-margin method (margin is a % of **price**, not of cost):

`retail_price = lak_cost / (1 - margin_pct)`

## Acceptance Criteria

- [ ] Returns a `float` that is always **≥ 0**.
- [ ] `lak_cost == 0` → returns `0.0`.
- [ ] `lak_cost < 0` → raises `ValueError`.
- [ ] `margin_pct < 0` or `margin_pct >= 1` → raises `ValueError` (can't have ≥100% gross margin).
- [ ] Uses the gross-margin formula above (verify: `(price − cost) / price ≈ margin_pct`).

## Tests Required

- [ ] `test_normal_case` — `lak_cost=100000, margin_pct=0.30` → `≈ 142857.14` (within 1e-2).
- [ ] `test_zero_cost` — `lak_cost=0` → returns `0.0`.
- [ ] `test_negative_cost` — `lak_cost=-1` → raises `ValueError`.
- [ ] `test_invalid_margin` — `margin_pct=1.0` → raises `ValueError`.
- [ ] `test_default_margin` — called without `margin_pct` → uses `DEFAULT_MARGIN`.

## Out of Scope (no scope creep)

- No VAT/tax, rounding-to-currency rules, or tiered/volume pricing.
- No markup-on-cost variant (single, documented margin convention only).
- One pure function + its tests.

## Definition of Done

- All tests exist and pass locally (`uv run pytest`).
- CI is green. Reviewer confirms no scope creep.
- PR merged by a human; this issue closed.
