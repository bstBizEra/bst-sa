# DEC-STAGE-005 — Stage 5 Database & Data Model

- **Date:** 2026-06-23
- **Status:** Accepted (operator-directed)
- **Responsible agent:** ARCHI
- **Follows:** `DEC-STAGE-004` (System Architecture), `DEC-STAGE-003` (Requirement Mapping), `DEC-STAGE-002` (Product Scope), `DEC-STAGE-001` (Foundation Ready)

## Decision

Record the **Stage 5 data-model standard** at `docs/governance/stage-5-data-model.md`:
the definition, the honest finding that **bstSA has no database** (data today = **git + files +
the `ADR-0001` memory metadata schema**), the data-model-as-standard (record the model at the
level the system has it; build a DB only on a proven persistence trigger), and the
classification of **bstAH** as the **future Second Brain / knowledge layer** fed by bstSA's
evidence, decisions, and retrospectives — with **readiness hooks only**.

**Deliberately do NOT design a relational ERD / 35-table schema / migrations** (that belongs to
the deferred 12-module app — `DEC-STAGE-002`) and **do NOT build bstAH** — no knowledge graph,
no vector database, no embedding/retrieval engine (Stage-13 machinery, trigger-gated).

## Reason

DEV Glossary **Stage 5** is **conditional** — it "applies when that surface exists"
(`regulation.md` §3). bstSA has no persistent multi-user store: it persists everything in
**git** (versioned, provenance-grounded) plus flat **CSV/JSON** domain files, and its one
machine-readable schema is the **`ADR-0001` memory front-matter**. Drawing an ERD, writing DDL,
and standing up a migration tool for a single-author CLI/library with no concurrent-write
surface would manufacture a schema for a database that does not exist — the over-engineering the
Lean Gate (#253) and the readiness checklist's "later-stage deliverable before its stage" flag
forbid. Stage 5's intent is met by **recording the real, git-native data model honestly** and
naming the trigger that would justify a real database. **bstAH** (the Second Brain) is the
future knowledge layer; its seeds already exist as readiness hooks (`ADR-0001` lifecycle/
provenance edges, #207's phased plan, `ADR-0002`'s compression gateway), so building a knowledge
graph or vector DB now would be premature Stage-13 work.

## Scope

The Stage-5 data-model *method and recorded baseline* for bstSA, and the data-model standard for
new repos bstSA bootstraps (the portable kit's Stage-5 — `regulation.md` §10): record the model
at the level the project has it; design a DB schema only when a real persistence trigger fires.

## Included

- `docs/governance/stage-5-data-model.md` (definition + git+files reconciliation + the
  data-model standard + the bstAH future-knowledge-layer classification with readiness hooks +
  must-not-do + folder reconciliation).
- This decision record. Status: **Data Model Recorded (no database)**.

## Excluded (deferred / rejected)

- A relational **ERD / 35-table schema / DDL / migrations / ORM** for the non-existent store
  (theater; the deferred 12-module app owns that — `DEC-STAGE-002`).
- Building **bstAH** — knowledge graph, vector DB, embedding/semantic-search, retrieval engine
  (Stage-13 machinery; trigger-gated behind `ADR-0001`'s Phase-2 trigger).
- Normalization/indexing/transaction design for flat files (Lean Gate).
- The template's `docs/05_database/` numbered tree and top-level `evidence/` (fork / L0
  `sink_server` collision) — reuse `docs/governance/` + `docs/adr/`.
- A `v0.5.0-data-model-baseline` tag (bstSA is v0.35.0; a fresh-repo artifact that would mislead).

## Impact

Stage 5 has an honest, recorded data model — git + files + the `ADR-0001` schema — without
manufacturing a relational database or a knowledge system the project does not need. **bstAH**
is named as the future Second Brain with its readiness hooks made explicit, defending against a
speculative drift into building a vector DB / knowledge graph before a real workload triggers it.
NO-BUMP docs; zero code.

## Risks

Reading this as "data is unmanaged" (mitigated: §2 maps git/files/the `ADR-0001` schema as the
real model); reading bstAH as a build mandate (mitigated: §4 + this record state readiness-hooks-
only, trigger-gated); doc bloat (mitigated: one consolidated doc, references `ADR-0001`/#207/
`ADR-0002` rather than restating them).

## Provenance

Operator-directed Stage-5: "bstSA has no database — record honestly; do not design a 35-table
ERD; classify bstAH as the future Second Brain fed by evidence/decisions/retrospectives,
readiness hooks only." Derived from the DEV Glossary **Stage 5** vocabulary
(`glossary-source-v1.0.md`) + `ADR-0001` (memory schema) + the established `DEC-STAGE` doc
pattern, reconciled to bstSA reality 2026-06-23. Builds on `DEC-STAGE-004`…`DEC-STAGE-001` and
`DEC-DEV-GLOSSARY-001`.
