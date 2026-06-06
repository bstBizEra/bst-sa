# memory.md — Project Learnings (lightweight)

> The **Architect reads this before planning each task.** Keep it short. Append one
> section per shipped task during the retrospective (`rrr`). Don't let it bloat.

## Status

**Phase 2 (Rhythm) holding** — coffee pipeline 4/5 shipped (#3 ✓ #2 ✓ #1 ✓ #4 ✓). Cross-cutting refactor **#12** (rename package → `bst_coffee`, snake_case per PEP 8) also shipped via the full loop. **#5 Batch Cost Report** closes the pipeline; imports now under `bst_coffee.*`. Loop proven end-to-end 5 times (4 features + 1 refactor); Phase 0 (tooling) done.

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

## #3 Exchange-Rate Provider (merged 2026-06-06, PR #6)
- **What worked:** Plan resolved every ambiguity up front (USD→LAK only, injected `fetcher`, `LAST_KNOWN_RATE` fallback on any exception / `TimeoutError` / non-positive / `None`, never a network call in tests). Engineer implemented exactly, CI green on the first push, Reviewer had nothing to flag.
- **What broke:** `gh pr merge --delete-branch` fails local cleanup while the Engineer's worktree is still checked out on the feat branch (occurred on both #6 and #7) — needed a manual "switch off feat branch → `-D` local → `push --delete` remote" nudge.
- **Rule change → AGENTS.md:** none. Engineer operational note: after opening the PR, switch the worktree back to `agents/<n>` so post-merge `--delete-branch` succeeds.

## #2 ICO Price Normalizer (merged 2026-06-06, PR #7)
- **What worked:** Engineer caught a math inconsistency in the plan before writing code (`2.2046` vs `2.2046226218` exceeded the stated `abs=1e-6`). Architect made the call (Option 1: tighten expected to the exact value, keep tolerance) in one comment — no PR cycle wasted, Engineer pushed immediately after.
- **What broke:** My plan asserted an expected float plus a tolerance that couldn't both hold against the locked formula — Architect didn't plug the formula in before posting.
- **Rule change → AGENTS.md:** none yet. Architect soft-rule (log here, promote if it recurs): when the plan states an expected numeric value with a tolerance, compute the formula once before posting and confirm the gap is strictly inside the tolerance.

## #1 Coffee Cost Calculator (merged 2026-06-06, PR #9)
- **What worked:** Delegation design — `calculate_lak_cost(price_usd, exchange_rate=None)` calls `bst_sa.exchange_rate.get_usd_lak_rate()` when rate omitted, so #1 imports zero fallback logic. Architect verified math up-front (`100 * 20000 * 1.15 == 2_300_000.0` exact in doubles) per #2 lesson — no precision dispute. Engineer applied the #3/#2 cleanup lesson (switched off feat branch before merge), so `gh pr merge --delete-branch` cleaned remote + local on the first try.
- **What broke:** Engineer hit a transient module-name shadow (function param `exchange_rate` vs imported `bst_sa.exchange_rate`) and resolved it themselves — caught at write time, never reached review. Nothing else.
- **Rule change → AGENTS.md:** none. Both prior soft-rules (Architect pre-flight math; Engineer switch-off before merge) applied successfully in #1 — keep in `memory.md`; promote only if a future task forgets them again.

## #4 Selling-Price Calculator (merged 2026-06-06, PR #11)
- **What worked:** Architect pre-flight math discipline held — `test_normal_case` uses exact `==` against `100000 / (1 - 0.30)`, both sides identical float ops so no tolerance dispute. Engineer parametrized `test_invalid_margin` over `[1.0, -0.1]` per plan, picked `DEFAULT_MARGIN = 0.30`. Switch-off-before-merge lesson applied (2nd consecutive clean `--delete-branch`).
- **What broke:** Nothing.
- **Rule change → AGENTS.md:** none.

## #12 Rename `bst_sa` → `bst_coffee` (merged 2026-06-06, PR #13) — TEAM EXPERIMENT
- **What worked:** Full loop survived a cross-cutting refactor with a mid-flight scope flip (camelCase → snake_case, PEP 8 override). Engineer pivoted via a second `git mv` + global find-replace; `git` collapsed the two-step rename into a single `src/{bst_sa => bst_coffee}/…` in history, blame preserved across all 4 modules. Architect raised the PEP 8 concern in the original plan — the human used it as the basis for the override. Reviewer ran the residue grep (`bst_sa\|bstCoffee` → 0 matches) independently. Switch-off-before-merge applied (3rd consecutive). 12 files / +14/-11 — textbook refactor diff.
- **What broke:** Engineer interpreted "document it in README.md" liberally and added 3 doc lines (none required by strict reading of the issue, since README had zero `bst_sa` references). Reviewer approved as aligned with the experiment brief.
- **Rule change → AGENTS.md:** none. Architect soft-lesson (log here): doc-touching tasks should explicitly state "add X lines" or "do NOT add lines if not needed" in the plan to remove ambiguity at the Engineer/Reviewer boundary.
