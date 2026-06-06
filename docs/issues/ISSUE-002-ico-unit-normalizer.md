# [Phase 2] ICO Price Normalizer: US cents/lb → USD/kg

## Summary

ICO indicator prices are quoted in **US cents per pound**, but the Coffee Cost Calculator (Issue #1)
expects **USD**. Implement a small **pure function** that normalizes a cents/lb price to USD/kg so the
two compose cleanly. Small, pure, testable — a Phase 2 "rhythm" task.

## Input / Output

- **Input:** `price_cents_per_lb` — ICO price in US cents per pound (float).
- **Output:** `price_usd_per_kg` — price in USD per kilogram (float, ≥ 0).

## Suggested signature

```python
def cents_per_lb_to_usd_per_kg(price_cents_per_lb: float) -> float:
    ...
```

## Formula

`price_usd_per_kg = (price_cents_per_lb / 100) × LB_PER_KG`

where `LB_PER_KG = 2.2046226218` is a named constant.

## Acceptance Criteria

- [ ] Returns a `float` that is always **≥ 0**.
- [ ] `price_cents_per_lb == 0` → returns `0.0`.
- [ ] `price_cents_per_lb < 0` → raises `ValueError`.
- [ ] Conversion factor is a single named constant `LB_PER_KG` (not a magic number inline).

## Tests Required

- [ ] `test_normal_case` — `100` cents/lb → `≈ 2.2046` USD/kg (assert within 1e-6).
- [ ] `test_zero_price` — `0` → returns `0.0`.
- [ ] `test_negative_price` — `-5` → raises `ValueError`.
- [ ] `test_constant_used` — result equals `(price/100) * LB_PER_KG` for an arbitrary price.

## Out of Scope (no scope creep)

- No currency conversion (that is Issue #1).
- No other unit pairs (only cents/lb → USD/kg).
- No logging, CLI, or persistence. One pure function + its tests.

## Definition of Done

- All four tests exist and pass locally (`uv run pytest`).
- CI is green. Reviewer confirms the PR matches this plan with no scope creep.
- PR merged by a human; this issue closed.
