# [Phase 2] Exchange-Rate Provider: USD→LAK with last-known fallback

## Summary

The Coffee Cost Calculator (Issue #1) mocks its rate lookup. Extract that dependency into a small
**provider** that returns the USD→LAK rate and **falls back to a last-known rate** on failure/timeout —
so a flaky network never crashes the calculator. Pure + injectable for testing.

## Input / Output

- **Input (optional):** `fetcher` — a zero-arg callable returning a live rate (float). Injected so tests
  never hit the network. If omitted, a default fetcher (or the constant) is used.
- **Output:** `rate` — USD→LAK rate (float, always **> 0**).

## Suggested signature

```python
from typing import Callable

def get_usd_lak_rate(fetcher: Callable[[], float] | None = None) -> float:
    ...
```

## Logic

1. If `fetcher` is provided, call it.
2. On **any** exception (incl. `TimeoutError`) **or** a non-positive / `None` result → return
   `LAST_KNOWN_RATE` (named constant).
3. Never return a value `≤ 0`.

## Acceptance Criteria

- [ ] Always returns a `float` **> 0**.
- [ ] `fetcher` returns a valid rate → that value is returned.
- [ ] `fetcher` raises `TimeoutError` (or any `Exception`) → returns `LAST_KNOWN_RATE`.
- [ ] `fetcher` returns `0`, a negative, or `None` → returns `LAST_KNOWN_RATE`.
- [ ] No `fetcher` passed → returns a sane default (no network call in the default path of tests).

## Tests Required

- [ ] `test_live_rate` — `fetcher` returns `21500.0` → result is `21500.0`.
- [ ] `test_timeout_fallback` — `fetcher` raises `TimeoutError` → result is `LAST_KNOWN_RATE`.
- [ ] `test_bad_value_fallback` — `fetcher` returns `0` → result is `LAST_KNOWN_RATE`.
- [ ] `test_default_no_fetcher` — called with no args → returns `> 0` without raising.

## Out of Scope (no scope creep)

- No real HTTP client / live API in code or tests (inject + mock the fetcher).
- No caching layer or TTL — that is a Phase 3 concern if a task needs it.
- No persistence, logging, or CLI. One function + constant + tests.

## Definition of Done

- All four tests exist and pass locally (`uv run pytest`).
- CI is green. Reviewer confirms no scope creep.
- PR merged by a human; this issue closed.

> Captures the `memory.md` learning from Issue #1: *API timeout → fall back, never crash; always mock in tests.*
