# DEC-STAGE-020 — Stage 20 Strategic Portfolio Governance & Investment Control (optional extension — DEFER ENTRY)

- **Date:** 2026-06-24
- **Status:** Accepted (operator-directed) — **verdict: DEFER ENTRY (record-only; not entered)**
- **Responsible agent:** ARCHI
- **Follows:** `DEC-STAGE-017-019` (Optional Extensions, batched) … `DEC-STAGE-016` … `DEC-STAGE-001`
- **Nature:** **OPTIONAL EXTENSION beyond the core 1–15 lifecycle** (gated behind Stages 16–19) — not
  a lifecycle stage. Appended to the stage-agnostic
  `docs/governance/optional-extensions-beyond-stage-15.md`.

## Decision

**Append Stage 20 (Strategic Portfolio Governance & Investment Control)** to the optional-extensions
register and record it as an **optional extension** with the explicit stage-gate **verdict: DEFER
ENTRY** (recorded as a portable-kit standard; **not built, not entered**). As part of this change, the
batched optional-extensions doc was **renamed to a stage-agnostic name**
(`docs/governance/stage-17-19-optional-extensions.md` → `optional-extensions-beyond-stage-15.md`) so
future optional stages append **without renaming**, and its title/intro now cover **Stage 17+** (Stage
16 keeps its own doc).

Record the Stage 20 **standard** concisely — the **executive portfolio dashboard**, the
**investment-scoring model**, **capital-allocation buckets** (run / grow / transform), and
**roadmap governance** (a fund/hold/kill steering cadence). Map bstSA's reality: a **single-project
internal tool** with **no portfolio, no board, no capital allocation, and no revenue** — so the
**executive / board / capital layer is DEFERRED** (gated behind Stages 16–19, all themselves
deferred). **But Stage 20's intent is already met in miniature**: bstSA's portfolio/investment
governance **today** is the **roadmap + the Lean Gate (#253)** — the investment / over-engineering
discipline of **"fund only evidence-backed work; reject the speculative"** (an investment-scoring rule)
— plus the **Stage-Gate (#263)** (the fund/hold/kill steering analog) and **`rrr` / memory** (the
value-learning trail). Map the **investment-scoring model to the Lean Gate** and the **portfolio
dashboard to the roadmap + the `status.py` board**; **fork nothing new**. **A `v0.20.0` tag is
explicitly REJECTED** (bstSA is at **v0.35.0**; a fresh-repo artifact that would regress/mislead).
**NO-BUMP.**

## Reason

Stage 20 is the **portfolio** layer a **multi-project** organization uses to govern initiatives as
investments. bstSA is the opposite precondition: **one project**, no portfolio, no board, no capital,
no revenue — and Stage 20 sits behind Stages 16–19, every one **DEFER ENTRY**. Building an executive
portfolio dashboard, a steering board, or a capital-allocation model would govern a portfolio that
does not exist, contradict `DEC-STAGE-002` and the Stage-16 deferral, and trip the Lean Gate (#253)
and Stage-Gate (#263) — the very disciplines that **already perform Stage 20's job in miniature**.
That is the key insight worth recording: bstSA does **not** lack investment governance — it runs a
lean version of it (the Lean Gate funds evidence and rejects speculation; the roadmap is the backlog;
the Stage-Gate kills/holds; `rrr` learns value). Stage 20's intent is therefore **met for a single
project**, and only the **executive/capital scale-up** is deferred. The standard is recorded as a
portable kit; the investment-scoring and dashboard map to the **existing** Lean Gate + roadmap rather
than forking parallel machinery.

## Scope

The Stage-20 portfolio-governance *standard* for bstSA (record-only, not entered), and the portfolio
standard for new repos bstSA bootstraps (the portable kit — `regulation.md` §10). Enter **only** when
Stages 16–19 are entered **and** a real multi-project portfolio with capital to allocate exists. No
`v0.20.0` tag; NO-BUMP. **Optional extension, distinct from and beyond the core 1–15 lifecycle.**

## Included

- `docs/governance/optional-extensions-beyond-stage-15.md` — **renamed** from
  `stage-17-19-optional-extensions.md` (stage-agnostic; title/intro now cover Stage 17+), with a new
  **Stage 20** section (concise standard + bstSA reality map + DEFER-ENTRY verdict; investment-scoring
  → Lean Gate, dashboard → roadmap + `status.py` board) and the shared gate / must-not-do / status
  updated to span 17–20.
- `docs/governance/README.md` updated (navigation only — fix the link to the renamed doc; add Stage
  20; header now "optional extensions 16–20"; add `DEC-STAGE-020`).
- This decision record. Status: **DEFER ENTRY — optional extension, recorded but not entered.**

## Excluded (deferred / rejected)

- **Entering / building** Stage 20 (executive portfolio dashboard, steering board, capital-allocation)
  while triggers are unmet — there is no portfolio to govern.
- A **`v0.20.0` tag** — REJECTED (bstSA is v0.35.0; it would regress/mislead).
- **Forking new investment/portfolio machinery** — the investment-scoring model maps to the **Lean
  Gate (#253)** and the portfolio dashboard to the **roadmap + the `status.py` board**.
- The template's `docs/20_*` numbered tree and a top-level `evidence/` tree (fork / L0 `sink_server`
  collision) — append to the one optional-extensions doc; reuse `docs/governance/` + `docs/adr/`.

## Impact

Stage 20 is **recorded as an optional extension and explicitly not entered**; the doc is renamed to a
stage-agnostic name so the optional band grows by **appending, not renaming**. The governance trail
gains the portfolio-governance kit on the shelf plus an honest map: bstSA **already** runs investment
governance **in miniature** via the Lean Gate + roadmap + Stage-Gate + `rrr` (verifiable: `#253`
minimality policy; the roadmap; `#263` stage-gate), with only the executive/capital layer deferred. No
portfolio/board/capital infra, no new markers, no regressive `v0.20.0` tag. NO-BUMP docs; zero code.

## Risks

Reading Stage 20's existence as "bstSA has a portfolio/board" (mitigated: §reality + this record state
**single-project, no portfolio, DEFER ENTRY**); reading the standard as a build mandate (mitigated:
must-not-do + this record — record-only, map to Lean Gate + roadmap, no infra); a regressive `v0.20.0`
tag (mitigated: rejected throughout — bstSA is v0.35.0, NO-BUMP); the rename waking the scope guards
(mitigated: the guards skip unless the diff overlaps their per-PR expected set, which these all-new
governance files do not — verified before push); marker fragmentation (mitigated: investment-scoring →
`#253`, dashboard → roadmap + `status.py`, no fork); doc bloat (mitigated: one appended section + one
decision + a navigation-only index line).

## Provenance

Operator-directed Stage-20 (optional extension; verdict DEFER ENTRY; appended after the rename):
"git mv the optional-extensions doc to a stage-agnostic name so future optional stages append without
renaming; APPEND Stage 20 (Strategic Portfolio Governance & Investment Control) — record the standard
concisely (executive portfolio dashboard, the investment-scoring model, capital-allocation buckets,
roadmap-governance) + map bstSA reality + DEFER ENTRY. bstSA reality: single-project internal tool —
NO portfolio, NO board, NO capital allocation, NO revenue; its portfolio/investment governance TODAY =
the roadmap + the Lean Gate #253 (the investment/over-engineering discipline = 'fund only
evidence-backed, reject speculative') + the Stage-Gate #263 + rrr/memory. So Stage 20's intent is
ALREADY met in miniature by the Lean Gate + roadmap; the EXECUTIVE/board/capital layer = DEFERRED
(gated behind 16–19, all deferred). Map investment-scoring + portfolio-dashboard to the EXISTING
roadmap + Lean Gate, do NOT fork new ones. REJECT the v0.20.0 tag (bstSA is v0.35.0); NO-BUMP." Verified
live: bstSA is a single repo; `BST-SA_MINIMALITY_POLICY.md` (#253) + the Stage-Gate (#263) + the
roadmap + `maw/status.py` present; v0.35.0. Derived from the optional post-15 extension band + the
established `DEC-STAGE` pattern, 2026-06-24. Builds on `DEC-STAGE-017-019`…`DEC-STAGE-001` and
`DEC-DEV-GLOSSARY-001`.
