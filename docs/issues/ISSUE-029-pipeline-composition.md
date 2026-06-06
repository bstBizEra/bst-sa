# [Phase 2] Pipeline composition: `compute_selling_price()` — one call from ICO cents/lb to LAK selling price

## Summary

The four existing pure modules (`ico_normalizer`, `exchange_rate`, `coffee_cost`, `selling_price`) chain in a fixed order for the natural end-to-end case: ICO cents/lb → USD/kg → LAK landed → LAK selling price. Today the caller wires all four. This issue exposes the chain as a single function, **with zero formula re-implementation** — pure delegation.

## Suggested signature

```python
def compute_selling_price(
    price_cents_per_lb: float,
    exchange_rate: float | None = None,
    margin: float = DEFAULT_MARGIN,
) -> float:
    ...
```

Located in `src/bst_coffee/pipeline.py` (new module; keeps the chain off the individual stage files).

## Logic

- `usd_per_kg = normalize_ico_price(price_cents_per_lb)`  ← #2
- `lak_landed = calculate_lak_cost(usd_per_kg, exchange_rate=exchange_rate)`  ← #1 (already delegates to the rate fallback when `exchange_rate is None`)
- `lak_selling = selling_price(lak_landed, margin=margin)`  ← #4
- Return `lak_selling`.
- All validation/errors come from the underlying modules — `pipeline.py` does no re-checking; let them raise.

## Acceptance Criteria

- [ ] One call from cents/lb input to LAK selling-price output.
- [ ] No formula constants in `pipeline.py` — strictly delegation.
- [ ] `exchange_rate=None` follows the existing fallback path (`get_usd_lak_rate()` / `LAST_KNOWN_RATE`).
- [ ] `margin` defaults to `DEFAULT_MARGIN` imported from `selling_price.py` (no shadowing, no re-declaration).
- [ ] Errors from any underlying module propagate unchanged (e.g. `ValueError` from `normalize_ico_price` on negative input).

## Tests Required

- [ ] `test_full_pipeline_defaults` — known input → expected output computed by composing the locked formulas (use **exact `==`** per the #2 precision lesson; both sides reduce to the same float ops).
- [ ] `test_override_rate` — explicit `exchange_rate=21500.0` is honored end-to-end (not the fallback).
- [ ] `test_override_margin` — explicit `margin=0.40` is honored (output differs from default-margin case as expected).
- [ ] `test_negative_input_raises` — `price_cents_per_lb=-1` → `ValueError` propagated from `normalize_ico_price`.
- [ ] `test_no_formula_in_pipeline` — `pipeline.py` source contains no numeric literals other than `0` / `1` (mechanical anti-creep guard; catches future copy-paste of constants).

## Out of Scope (no scope creep)

- No CLI exposure (would be a separate `bst-coffee price` subcommand issue).
- No batch variant — `build_cost_report` already covers row-batch composition.
- No new validation, no per-stage error wrapping, no logging.
- No new constants.

## Definition of Done

- `pipeline.py` exists, tests pass, CI green. Reviewer confirms zero formula in `pipeline.py` (via `test_no_formula_in_pipeline` + diff inspection). Human merges; issue closed.

## Depends on

- None (independent of #26–#28).
