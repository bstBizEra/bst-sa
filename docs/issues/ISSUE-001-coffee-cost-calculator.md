# [Phase 1] Coffee Cost Calculator: ICO price (USD) → LAK landed cost

## Summary

Implement a **pure function** that computes the Lao Kip (LAK) landed cost of coffee from an ICO
reference price in USD. This is the Phase 1 proof task: small, testable, real business value, low risk.

## Input / Output

- **Input:** `price_usd` — the ICO reference price in USD (float).
- **Input (optional):** `exchange_rate` — USD→LAK rate (float). If omitted, use the current/last-known rate.
- **Output:** `lak_cost` — the landed cost in LAK (float, ≥ 0).

## Suggested signature

```python
def calculate_lak_cost(price_usd: float, exchange_rate: float | None = None) -> float:
    ...
```

## Formula

`lak_cost = price_usd × exchange_rate × LANDED_MULTIPLIER`

where `LANDED_MULTIPLIER = 1.5` (covers fees + markup), defined as a named constant.

> ⚠️ **Author confirm before launch:** the role-prompt examples describe this two ways — "15% fee"
> in prose but `* 1.5` (i.e. +50%) in the code sample. I've specced **×1.5** to match the code.
> If the real markup is 15% (×1.15), say so and I'll flip the constant + the `test_normal_case` expectation.

## Acceptance Criteria

- [ ] Returns a `float` that is always **≥ 0**.
- [ ] `price_usd == 0` → returns `0.0` (no crash).
- [ ] `price_usd < 0` → raises `ValueError`.
- [ ] Landed cost includes the `LANDED_MULTIPLIER` markup (not just `price × rate`).
- [ ] If the exchange-rate lookup fails/times out → falls back to a last-known/default rate (no crash, still returns ≥ 0).

## Tests Required

- [ ] `test_normal_case` — `price_usd=100` → `lak_cost > 0` (and equals `100 × rate × 1.5`).
- [ ] `test_zero_price` — `price_usd=0` → returns `0.0` (no crash).
- [ ] `test_negative_price` — `price_usd=-10` → raises `ValueError`.
- [ ] `test_api_timeout` — exchange-rate lookup raises `TimeoutError` → falls back to last-known rate, returns `> 0`.

## Out of Scope (no scope creep)

- No logging, caching, metrics, or CLI.
- No live network calls in tests — mock the rate lookup.
- No persistence / database.
- One pure function + its tests. That's it.

## Definition of Done

- All four tests above exist and pass locally (`uv run pytest`).
- CI is green.
- Reviewer confirms the PR matches this plan with no scope creep.
- PR merged by a human; this issue closed.
