# Spec-delta steering (D5, issue #6)

**Doctrine:** human/coach steering of a running mission lands as a **spec
amendment + re-drive** — never as a code patch. The coach reviews the running
product, not only the diff. This rides the approved M-GATE-1 typed-interrupt
schema (issue #2) with **zero changes to the schema types**.

## Provenance

- Source: SARCHI decision D5 (issue #6), grounded in
  `docs/research/loop-engineering-ng-2026-07.md` (Ng, The Batch 2026-06-30).
- Plan: ARCHI plan on issue #6, +1 SARCHI 2026-07-08.

## Wire-in — reserved `edited_args` keys

For `action = "maw.plan.approve"`, an `edit` resolution's
`edited_args: dict[str, str]` uses reserved keys:

```json
{"spec_delta": "<markdown amendment in requirements language>",
 "spec_ref": "issue#<N>"}
```

Semantics are already paid for by the M-GATE-1 design: `edit` → new action
hash → approve-with-amendment. The prior accept cannot authorize the amended
spec. The SARCHI +1s on #5 and #2 (approve-with-binding-addition) are exactly
this shape — D5 makes it the **only** steering shape.

## Anti-patch rule (doctrine + validator)

A spec delta is **requirements language, never implementation**. The validator
(follow-up PR, gated on #2 merging — see Sequencing) rejects `edited_args`
values containing any of:

- `diff --git`
- `@@ ` hunk headers
- fenced ```` ```diff ```` blocks

with a loud `SpecDeltaError`. The gate stays **fail-closed** (same posture as
`trusted_resolvers`). Code patches in fenced flow remain fence-forbidden; this
makes it doctrine at the gate too.

## Shell behavior (impure layer, per purity boundary)

On a valid `edit`, the orchestrator:

1. Appends the delta to the mission spec as a structured issue comment with
   marker `<!-- maw:spec-delta v1 id=<new-hash> -->`.
2. Re-drives the mission.

**Mission spec = issue body + trusted spec-delta comments, in order.** Nothing
else is spec.

## Review-the-product

`archi-plan.md` carries a `## Product review recipe` section — one command
that exercises the running product (e.g. the mission's CLI path). The shell
embeds it in the `await_merge` interrupt's `description` field (an existing
schema field — no type change), so the human sees *how to review the product*
before accepting, not just the diff.

## Sequencing

- This playbook + template deltas: mission PR 1 (docs only).
- The ~40-line validator (`SpecDeltaError`, reserved-key constants in
  `src/bst_coffee/maw/interrupts.py`) + anti-patch test matrix: follow-up PR
  **after issue #2 merges**. Per the SARCHI +1 binding addition, that PR
  carries its own mission evals (`tests/evals/test_m_loop_1_evals.py`,
  `@pytest.mark.mission_evals`) — the first mission to run eval-first is this
  one.
