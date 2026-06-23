# DEC-RESEARCH-AWARENESS-001 — Adopt the Research & Awareness Knowledge procedure (lean; map-don't-fork)

- **Date:** 2026-06-24
- **Status:** Accepted (operator-directed) — **ADOPTED** (formalizes existing practice)
- **Responsible agent:** ARCHI
- **Relates to:** `DEC-DEV-GLOSSARY-001`, `DEC-STAGE-002`, `DEC-STAGE-005`, `DEC-STAGE-011`,
  `ADR-0001` (#207), `ADR-0002`, the Lean Gate (#253), the Stage-Gate (#263)

## Decision

Adopt a **lean Research & Awareness Knowledge procedure** at
`docs/governance/research-awareness-procedure.md` that **formalizes what bstSA already does** and
**maps to existing machinery — forking nothing**. Record: the **capture → summarize → stage-map →
score → ARCHI-review → REVIEWER-risk-check → classify → evidence → store** flow; the **awareness level
model** (**Noted / Aware / Planned / Adopted / Rejected / Archived**); and the governing rule
**"Awareness ≠ Adoption"** — only an **Accepted ADR/DEC** (level **Adopted**) authorizes building;
`Noted`/`Aware`/`Planned` are knowledge, not a mandate.

Map every step to **existing** bstSA mechanism (the value-add): research intake/summaries =
**`docs/research/`** (already holds `bizera-erp-erpnext-study.md` + the GL-model study); the research
**engine** = the **multi-agent deep-research workflow**; stage-mapping + over-engineering review = the
**Stage-Gate (#263)**; risk/scope-creep check = **REV + the Lean Gate (#253)** (its **"NOT built"
table = the `Aware`/`Planned` levels**); Adopted/evidence = **ADR** (Proposed/Accepted) +
**`DEC-STAGE`/`DEC-*`** + **`rrr`**; storage = **`docs/` + `knowledge/playbooks/` + `memory`**. So
bstSA's **DECs / ADRs / `docs/research/` ARE its awareness records**; this procedure indexes them.

**Note (do NOT create `AWR-001..005` files):** the "first five awareness records" already exist as
decisions — DEV Glossary = `DEC-DEV-GLOSSARY-001` (**Adopted**); bstAH = `DEC-STAGE-005`
(**Planned**); MCP = `DEC-STAGE-011` (**Aware/Planned** — `bst-memory` in use, broader execution
deferred); Skills Hub = `DEC-STAGE-002` (**Planned/deferred**); research-intake = **this procedure**
(**Adopted**).

## Reason

bstSA already captures research (the `docs/research/` studies), already has a research engine (the
multi-agent deep-research workflow), already stage-maps and risk-checks (the Stage-Gate + the Lean
Gate + ARCHI/REV), and already records adoption (ADR/DEC/`rrr`). What it lacked was a **named rule**
that **awareness is not adoption** — so a study could be mistaken for a build mandate. The template's
answer to this is heavy: a ~15-folder taxonomy, a top-level `evidence/` tree, six template files, and
`AWR-`/`RES-`/`DEC-009` numbering — all of which fork parallel machinery, and the `evidence/` tree
**collides with the L0 `sink_server` evidence sink (a hard invariant)**. The lean answer — and the one
consistent with the Lean Gate (#253) the procedure itself encodes — is to **adopt the *rule* and map
it onto the machinery that already exists**: one doc, one decision, the inline record format, and the
existing `docs/research/` + ADR/DEC + `rrr` as the store. This adds the missing guardrail
("Awareness ≠ Adoption") at **zero** structural cost.

## Scope

The Research & Awareness procedure for bstSA (adopted; formalizes existing practice), and the
knowledge-intake standard for new repos bstSA bootstraps (the portable kit — `regulation.md` §10): run
the flow over the existing `docs/research/` + ADR/DEC + `rrr`; classify by the level model; build a
knowledge engine only on a real, gated trigger. NO-BUMP.

## Included

- `docs/governance/research-awareness-procedure.md` (the flow mapped to existing mechanisms + the
  level model + "Awareness ≠ Adoption" + the bstSA machinery map + the already-existing awareness
  ledger + the inline record format + the reject-list + the DEFER list + the lean wiring note).
- `docs/governance/README.md` updated (navigation only — add the procedure under a Procedures area;
  add `DEC-RESEARCH-AWARENESS-001`).
- This decision record. Status: **Adopted.**

## Excluded (rejected / deferred)

- The **~15-folder taxonomy** — `docs/research/{intake,summaries,source-notes,reviewed}`,
  `docs/knowledge_awareness/{aware,planned,adopted,rejected,archived}`, `docs/11_second_brain/`.
- A **top-level `evidence/` tree** — **collides with the L0 `sink_server`** (hard invariant); rejected.
- The **6 template files** — replaced by the §6 **inline** record format.
- **`AWR-`/`RES-` numbered taxonomies** and the external **`DEC-009`** numbering — use the **bstSA**
  `DEC`/`ADR` series (`DEC-RESEARCH-AWARENESS-001`).
- Creating **`AWR-001..005`** files — the five records already exist as decisions (noted above).
- **DEFERRED (not built):** full **bstAH / Second Brain**, **vector DB**, **knowledge graph**,
  **RAG**, **auto-ingestion** — `DEC-STAGE-005` + `ADR-0002` + #207 (Phase 1 only).
- The optional **AGENTS.md pointer** — omitted to avoid waking the test scope guards (`AGENTS.md` sits
  in ~5 guard allowlists; a pointer would force editing those test files — bloat). Discovery is the
  governance README index.

## Impact

bstSA gains the one missing guardrail — **"Awareness ≠ Adoption"** with an explicit level model — at
**zero structural cost**: one doc + one decision, mapped onto the existing `docs/research/` + the
deep-research engine + the Stage-Gate + the Lean Gate + ADR/DEC/`rrr`. No new folders, no `evidence/`
collision, no template files, no parallel numbering. The five standing awareness items keep their
existing decision records (no `AWR-` fork). The knowledge engine stays deferred. NO-BUMP docs; zero
code.

## Risks

Reading the procedure as "build a knowledge system" (mitigated: §4/§8 + this record state map-only,
engine deferred); a future contributor recreating the heavy taxonomy (mitigated: §7 + this record
explicitly reject it, incl. the `evidence/` L0 collision); "Awareness" silently becoming a build
mandate (mitigated: the level model makes only `Adopted` authoritative); scope-guard churn from the
optional AGENTS.md wiring (mitigated: omitted by design — README index is the discovery path); doc
bloat (mitigated: one doc + one decision + a navigation-only index line; references existing records
rather than restating them).

## Provenance

Operator-directed: "Record the Research & Awareness Knowledge procedure as a LEAN governance doc —
ADOPT (it formalizes what bstSA already does) but MAP-DON'T-FORK. One doc + one decision
(`DEC-RESEARCH-AWARENESS-001`, bstSA series, not the template's `DEC-009`). Record the
capture→summarize→stage-map→score→ARCHI-review→REVIEWER-risk-check→classify→evidence→store flow + the
level model (Noted/Aware/Planned/Adopted/Rejected/Archived) + 'Awareness ≠ Adoption'. Map to existing
machinery: `docs/research/`; the multi-agent deep-research workflow; the Stage-Gate #263; REV + the
Lean Gate #253 (its 'NOT built' table = the Aware/Planned levels); ADR + `DEC-STAGE`/`DEC-*` + `rrr`;
`docs/` + `knowledge/playbooks` + memory. Reject the ~15-folder taxonomy, the top-level `evidence/`
tree (L0 `sink_server` collision), the 6 template files, the `AWR-`/`RES-` taxonomies, and the
`DEC-009` numbering. The first 5 awareness records already exist as decisions — note them, do not
create `AWR-001..005`. Defer full bstAH/Second-Brain, vector DB, knowledge graph, RAG, auto-ingestion
(`DEC-STAGE-005` + `ADR-0002`). Optional lean AGENTS.md pointer IF it doesn't bloat (watch scope
guards)." Verified live: `docs/research/bizera-erp-erpnext-study.md` + `bizera-erp-gl-accounting-model.md`
present; the `deep-research` workflow present (`.claude/`); `DEC-STAGE-002/005/011` + `DEC-DEV-GLOSSARY-001`
+ `ADR-0002` + the Lean Gate (#253) + the Stage-Gate (#263) present; `AGENTS.md` is in ~5 scope-guard
allowlists (so the pointer is omitted). 2026-06-24. Builds on `DEC-STAGE-020`…`DEC-STAGE-001`,
`DEC-DEV-GLOSSARY-001`.
