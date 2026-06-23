# Stage 5 — Database & Data Model (bstSA)

> **Status: Data Model Recorded (no database).** Decision: `DEC-STAGE-005`. Follows Stage 1
> (`DEC-STAGE-001`), Stage 2 (`DEC-STAGE-002`), Stage 3 (`DEC-STAGE-003`), Stage 4
> (`DEC-STAGE-004`). Maps to DEV Glossary **Stage 5 — Database & Data Model**. The headline
> finding: **bstSA has no database.** Its data today is **git + files + the `ADR-0001` memory
> metadata schema**. This records that honestly and sets the data-model *standard*; it
> deliberately does **not** design a relational ERD (no 35-table schema, no migrations, no
> normalization) — that belongs to the **deferred 12-module app** (`DEC-STAGE-002`), and Stage
> 5 is **conditional** ("applies when that surface exists" — `regulation.md` §3). Inventing a
> schema for a store that doesn't exist is the over-engineering the Lean Gate forbids.

## 1. Definition

> Stage 5 fixes **how data is structured, related, persisted, and protected** — the entities,
> their relationships, the schema, and the migration / backup / retention disciplines — *if and
> when* the system holds persistent state. For a project with a real database it produces an
> **ERD + schema + migration/rollback + retention plan**; for a file/git-native project it
> records *that* honestly and names the conceptual data model instead.

## 2. bstSA reconciliation — data is **git + files**, not a database (the value-add)

bstSA persists everything it needs in version control and flat files. Don't bolt a relational
database onto a single-author CLI/library that has no multi-user concurrent-write surface.

| Stage-5 concept | bstSA's existing realization |
|---|---|
| System of record | **git** — versioned, provenance-grounded, history/blame intrinsic |
| "Tables" / entities | the **conceptual objects** of `stage-2-product-scope.md` §6 (Project, Requirement, Decision, …) |
| The one machine-readable schema | **`ADR-0001` memory metadata** — per-entry YAML front-matter (the only formal schema) |
| Domain data | flat **CSV/JSON** files (coffee costing/pricing/FX: `ico_pricing`, `fx_cache`, …) |
| Records / rows | **GitHub issues** (Requirement/Task), **PRs** (Change), **ADR/`DEC-*`** (Decision), **`rrr`** (Retrospective/Evidence) |
| Relationships / "foreign keys" | git-native links: **issue ↔ PR ↔ ADR/`DEC` ↔ `rrr` ↔ `CHANGELOG`** + `source_refs` / `supersedes` edges in the memory schema |
| Migration | a doc/schema edit via **PR** (extend-only; `ADR-0001` legacy-alias rules), not a DDL migration |
| Backup / restore | the **git remote** (GitHub) + worktrees — distributed copies, not a DB dump |
| Data retention | git history is **append-only**; memory lifecycle (`type: archived`, `superseded_by`) is the retention vocabulary |

**So bstSA's "schema" is its conceptual objects + the `ADR-0001` front-matter + its CSV/JSON
files, all in git.** A relational ERD, DDL, and a migration tool are **not** created for it.

## 3. The data-model standard (what to record, and when a DB is actually justified)

- **Record the data model honestly at the level the system has it.** For bstSA that is:
  (a) the conceptual objects (Stage 2 §6), (b) the `ADR-0001` memory schema, (c) the CSV/JSON
  domain files. No ERD is drawn because there are no tables/relations to draw.
- **A real database is justified only when a persistence trigger fires** — concurrent
  multi-user writes, transactional integrity across records, query/scale needs flat files can't
  meet, or money/ledger correctness (Stage 12). Until then a DB is premature (Lean Gate).
- **If/when a DB is triggered**, *then* Stage 5's full kit applies: ERD · normalized schema ·
  constraints · **migration + rollback path** · **backup/retention** named (per the readiness
  checklist's Stage-5 QA row). Not before.
- **File/front-matter schemas are first-class.** A YAML/CSV/JSON schema (like `ADR-0001`) is a
  legitimate, change-controlled data model — record and PR-gate it like any schema.

## 4. bstAH — the FUTURE Second Brain / knowledge layer (readiness hooks only)

**bstAH** is bstSA's **future intelligence layer**: a Second Brain / knowledge store *fed by
bstSA's own output* — its **evidence** (`rrr`, the L0 `sink_server` log), **decisions** (`ADR`/
`DEC-*`), and **retrospectives** (`rrr`). It is **defined, not built** (per `DEC-STAGE-002`'s
"Second Brain = future, defined not built").

What already exists are **readiness hooks**, deliberately *not* a knowledge system:

| Hook (exists today) | Why it is the seed, and why it is NOT the built thing |
|---|---|
| **`ADR-0001` lifecycle/provenance schema** | `source_refs` + `supersedes`/`superseded_by` are **knowledge-graph edges in waiting** — but advisory front-matter, no graph engine |
| **#207 Lifecycle-Aware Memory** (phased) | the roadmap for retrieval — Phase-1 foundation only; heavy layers **trigger-gated** |
| **`ADR-0002` Context Compression Gateway** | the future ingestion/compression seam — **Proposed**, not implemented |
| **git-native evidence/decision/retro corpus** | the future *content* of bstAH — already accumulating, already provenance-grounded |

**Explicitly NOT built now:** no **knowledge graph**, no **vector database**, no **embedding /
semantic-search** store, no retrieval engine. Those are DEV Glossary **Stage 13** (AI/RAG)
machinery and stay **trigger-gated** behind `ADR-0001`'s Phase-2 trigger (archive past ~2–3k
`rrr` lines **and** a real product workload). Standing any of them up now would be the exact
premature later-stage over-engineering the readiness checklist blocks.

## 5. Stage 5 must NOT do

- ❌ **Design a relational ERD / 35-table schema / DDL / migrations** for a database that does
  not exist (theater; belongs to the deferred 12-module app — `DEC-STAGE-002`).
- ❌ Stand up **Postgres/MySQL/SQLite/any DB**, an ORM, or a migration tool with no proven
  persistence need.
- ❌ Build **bstAH** — no knowledge graph, no vector DB, no embedding/semantic-search store,
  no retrieval engine (Stage-13 machinery, trigger-gated).
- ❌ Normalize/denormalize, add indexes, or design transactions for flat files (Lean Gate).
- ❌ Pull in API endpoints, security controls, or operations concerns (Stages 4-API/6/10 own those).

## 6. Folder reconciliation (reuse bstSA homes; do not fork)

Reject the template's `docs/05_database/` numbered tree and any top-level `evidence/` (fork / L0
`sink_server` collision). This Stage-5 standard lives here; the schema of record stays in
`docs/adr/` (`ADR-0001`); the decision is `docs/governance/decisions/DEC-STAGE-005-…` (the bstSA
`DEC-STAGE` series). **No `v0.5.0-data-model-baseline` tag** — bstSA is at v0.35.0; a fresh-repo
artifact would mislead.

## 7. Status & next

- **Stage 5: Data Model Recorded (no database)** — bstSA's data is **git + files + the
  `ADR-0001` memory schema**; conceptual objects + CSV/JSON, not tables. A DB is built only on a
  proven persistence trigger. **bstAH** (Second Brain / knowledge layer) is **future**, with
  readiness hooks (`ADR-0001`, #207, `ADR-0002`) but **no built knowledge graph or vector DB**.
- **Next:** Stage 6 — Authentication, Authorization & Security (DEV Glossary Stage 6). Note
  bstSA's "auth" is already the **L0 fence + OS-user boundary + P6 identity-gating + the +1/merge
  gates**; Stage 6 should formalize that (a HARD-INVARIANT, regulation-level stage), not invent a
  web login system.
