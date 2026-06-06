# memory.md — Project Learnings (lightweight)

> The **Architect reads this before planning each task.** Keep it short. Append one
> section per shipped task during the retrospective (`rrr`). Don't let it bloat.

## Status

No tasks merged yet. Phase 0 (tooling) done. Phase 1 start order is **topological: #3 → #2 → #1 → #4 → #5** (#3 and #2 are leaves with no upstream deps; #1 depends on both). **Start the Architect on #3**, not #1.

## Locked design decisions (don't re-litigate)

- **Markup:** `LANDED_MULTIPLIER = 1.15` (a 15% landed uplift), one named constant. Prose and code agree. Change it in one place + `test_normal_case` if it ever moves.
- **Exchange rate:** on lookup failure/timeout → fall back to a last-known/default rate; never crash; always return ≥ 0. **Tests mock the rate lookup** — no live network calls in tests.
- **Stack:** Python + `uv` + `pytest`. Run `uv run pytest`. Small PRs (< 400 lines), conventional commits.
- **Review model (single GitHub account):** all 3 agents act as `BizEraERP`, so GitHub won't allow self-approval. The **Reviewer posts "Approved ✓" as a comment**, the **human merges**. CI check `pytest` must be green.
- **Branch protection NOT enforced** (free personal private repo can't). Discipline is convention via `AGENTS.md`: no direct pushes to `main`, everything via PR.

## Backlog dependency order (coffee pipeline)

```
#2 ICO Price Normalizer  ──(USD/kg)──▶  #1 Coffee Cost Calculator ──(landed)──▶ #4 Selling-Price Calculator
#3 Exchange-Rate Provider ─(rate+fallback)─▶ #1                    └──(reused)──▶ #5 Batch Cost Report
```

- **Do #3 (Exchange-Rate Provider) early.** Once merged, #1 imports the real last-known fallback instead of mocking it — removes a mock and proves the timeout→fallback path end-to-end.
- #2 feeds #1's USD input (unit normalization). #4 consumes #1's landed cost. #5 batches #1 over many rows.

## Deferred — gated behind proof (Phase 3), do not adopt now

- **`maw-js` (web UI):** stay on the Python `maw` CLI. Roadmap gates the Web UI to Phase 3 ("only after ~5–10 merged tasks"; "add only when a real task is blocked without it"). Nothing is blocked without it, and it pulls in a Bun toolchain. **Decision 2026-06-06: defer — do not fork/pin now.** Revisit post-proof; if adopted, pin an immutable SHA and read `src/` at that commit first.
- **More agents / Memory MCP / wholesale legacy salvage:** same gate — Phase 3 only, and only when a real task is blocked without it.

## Per-task learnings

_(append after each merge — e.g.)_
<!--
## #1 Coffee Cost Calculator (merged YYYY-MM-DD)
- What worked:
- What broke:
- Rule change (if any) → AGENTS.md:
-->
