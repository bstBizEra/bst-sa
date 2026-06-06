# [Methodology] Objective soft-rule → AGENTS.md promotion criteria (distilled from legacy)

## Summary

Formalize **when a `memory.md` soft-rule graduates to an `AGENTS.md` hard rule**, so promotion is *earned* by objective evidence rather than gut-feel — and rule-docs stop churning.

Background: bst-sa already promoted 2 rules to `AGENTS.md` (PR #17) using an *unwritten* "4 clean applications" instinct, then produced aimless rule-doc churn (#19 annotate → #20 revert, closed unmerged). This closes the one undefined edge in the loop: `rrr → memory.md` exists, but `memory.md → AGENTS.md` had no gate.

Distilled from the legacy organism's STM→KI / candidate→operational promotion pattern (`/opt/bst-sa_legacy`). **Methodology only — no tooling, validators, receipts, or risk-tiers ported.**

## The change — add a "Rule Promotion" subsection to `AGENTS.md`

A learning lives in `memory.md` until it meets an **objective bar — ANY one of:**
- **≥3 clean applications** across distinct tasks, OR
- **a failure it prevents has recurred ≥2 times**, OR
- **skipping it caused a merged change to be reverted or hot-fixed.**

When promoted:
- Promote **only during `rrr`**, in a docs PR, **citing the trigger + provenance** (e.g. *"promoted after 4 clean applications across #1 / #4 / #12 / #5"*).
- **Never edit `AGENTS.md` rules outside `rrr`. Never annotate-then-revert rule docs.** If a learning isn't promotion-worthy yet, it stays in `memory.md`. ← anti-churn guard.

## Acceptance Criteria
- [ ] `AGENTS.md` gains a "Rule Promotion" subsection with the 3 objective triggers + the in-`rrr`-only and no-churn guards.
- [ ] The 2 already-promoted rules (Architect pre-flight math; Engineer switch-off-before-merge) retroactively cite which trigger they met.
- [ ] `memory.md` close-out references the new promotion bar.
- [ ] **Docs-only diff** — zero changes under `src/` or `tests/`.

## Out of Scope (no scope creep)
- No porting of `validate_engineering_methodology.py` or any legacy tooling.
- No risk tiers, governance receipts, or ledger machinery.
- No new agents, no code.

## Definition of Done
- One docs PR (`AGENTS.md` + `memory.md`), CI green, Reviewer confirms the criteria + provenance are present and the diff is docs-only, human merges.

> Provenance: distilled (not copied) from `/opt/bst-sa_legacy` governance docs as the bst-sa "transfer methodology, not code" experiment.
