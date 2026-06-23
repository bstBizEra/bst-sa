# Research & Awareness Knowledge — Procedure (bstSA)

> **Status: ADOPTED.** Decision: `DEC-RESEARCH-AWARENESS-001`. A **lean** governance procedure that
> **formalizes what bstSA already does** — it **maps to existing machinery and forks nothing**. The
> governing rule: **"Awareness ≠ Adoption."** Tracking a technology, pattern, or competitor study as
> *interesting* is **not** a decision to build it; only an **Accepted ADR / DEC** authorizes work.
> bstSA's existing **`docs/research/` + ADRs + `DEC-STAGE`/`DEC-*` + `rrr`** already **are** its
> awareness records — this procedure names the flow over them; it creates **no new taxonomy, no
> `evidence/` tree, no template files, and no `AWR-`/`RES-`/`DEC-009` numbering**.

## 1. Purpose

Capture external research/awareness (new technologies, architectural patterns, competitor/market
studies) **without it silently becoming a build mandate**. The procedure records *what we know*, *at
what commitment level*, and *the gate that turns awareness into adoption* — keeping speculative
interest out of the build queue (the same discipline as the Lean Gate).

## 2. The flow (capture → … → store) — each step is an EXISTING bstSA mechanism

| Step | What it does | bstSA mechanism (reuse — do not fork) |
|---|---|---|
| **Capture** | record the source/topic | a `docs/research/` note or an issue |
| **Summarize** | distil the finding | the **multi-agent deep-research workflow** (`.claude/` `deep-research`) → a `docs/research/` summary |
| **Stage-map** | place it on the lifecycle (which DEV-Glossary stage / `DEC-STAGE`) | the **DEV Glossary** + the **Stage-Gate (#263)** |
| **Score** | value vs cost vs strategic fit | the **Lean Gate (#253)** investment discipline ("fund evidence; reject speculation") |
| **ARCHI-review** | is it required now, or later-stage? | **ARCHI** at plan time (the readiness/stage gate) |
| **REVIEWER risk-check** | scope-creep / over-engineering / security | **REV** + the **Lean Gate's "NOT built" discipline** |
| **Classify** | assign an awareness level (§3) | recorded in the ADR/DEC status |
| **Evidence** | the durable record | an **ADR** (Proposed/Accepted) + a **`DEC-STAGE`/`DEC-*`** + **`rrr`** |
| **Store** | where it lives | **`docs/`** + **`knowledge/playbooks/`** + **`memory`** |

There is **no new pipeline to build** — this is the existing plan → +1 → build → review loop applied
to *knowledge intake*.

## 3. The awareness level model — "Awareness ≠ Adoption"

| Level | Meaning | Build authority? |
|---|---|---|
| **Noted** | seen; logged; no opinion yet | **No** |
| **Aware** | understood + summarized; relevant to watch | **No** |
| **Planned** | a future hook is named + gated (a trigger recorded), but not built | **No** — gated |
| **Adopted** | an **Accepted ADR / DEC** authorizes building it | **Yes** |
| **Rejected** | considered + declined (with the reason recorded) | **No** |
| **Archived** | once-relevant, now retired | **No** |

**Only `Adopted`** (an Accepted decision) carries build authority. `Noted`/`Aware`/`Planned` are
knowledge, **not** a mandate — this is the load-bearing rule that stops "we read about X" from
becoming "we must build X". It mirrors the Lean Gate's **"NOT built" tables**, which are exactly the
`Aware`/`Planned` levels written down per stage.

## 4. Map to bstSA existing machinery (the value-add — fork nothing)

| Awareness concern | bstSA's existing realization |
|---|---|
| **Research intake / summaries** | **`docs/research/`** — already holds `bizera-erp-erpnext-study.md` + `bizera-erp-gl-accounting-model.md` (+ `coffee-export-cost-model.md`) |
| **The research ENGINE** | the **multi-agent deep-research workflow** (`.claude/` `deep-research`) — fan-out search → fetch → adversarially verify → cited synthesis |
| **Stage-mapping + over-engineering review** | the **Stage-Gate (#263)** + the DEV Glossary readiness checklist |
| **Risk / scope-creep check** | **REV** + the **Lean Gate (#253)** — its **"NOT built" table = the `Aware`/`Planned` levels** |
| **Adopted / evidence** | **ADR** (Proposed/Accepted) + **`DEC-STAGE` / `DEC-*`** + **`rrr`** |
| **Storage** | **`docs/`** + **`knowledge/playbooks/`** + **`memory`** |

**So bstSA's `DEC`s / `ADR`s / `docs/research/` ARE its awareness records.** This procedure is the
index over them, not a new store.

## 5. The awareness ledger — bstSA's records ALREADY EXIST (no `AWR-`/`RES-` files)

The "first five awareness records" a fresh-repo template would create as `AWR-001..005` **already
exist** as bstSA decisions. **Do not create `AWR-`/`RES-` files** — point at the existing record:

| Awareness item | Level | Existing record (the awareness record) |
|---|---|---|
| DEV Glossary as controlled vocabulary | **Adopted** | `DEC-DEV-GLOSSARY-001` |
| bstAH (Second Brain / knowledge layer) | **Planned** (future hook, gated) | `DEC-STAGE-005` (+ #207 + `ADR-0002`) |
| MCP (tool/knowledge protocol) | **Aware/Planned** — `bst-memory` MCP already in use; broader MCP execution deferred | `DEC-STAGE-011` |
| Skills Hub | **Planned** (deferred app surface) | `DEC-STAGE-002` |
| Research-intake procedure | **Adopted** | **this procedure** (`DEC-RESEARCH-AWARENESS-001`) |

## 6. Inline awareness-record format (no 6 template files)

When a new item needs recording, use this **inline** block inside an ADR/DEC or a `docs/research/`
summary — **not** a separate template file:

```
Awareness: <topic>
Source: <link/citation>   Captured: <date>
Summary: <1–3 lines>
Stage-map: <DEV-Glossary stage / DEC-STAGE>
Score: <value vs cost vs fit — Lean Gate verdict>
Level: Noted | Aware | Planned | Adopted | Rejected | Archived
Record: <ADR/DEC id, or "this note">   Owner: <agent/operator>
```

## 7. What this procedure does NOT create (reject over-engineering / forks)

- ❌ The **~15-folder taxonomy** — `docs/research/{intake,summaries,source-notes,reviewed}`,
  `docs/knowledge_awareness/{aware,planned,adopted,rejected,archived}`, `docs/11_second_brain/`. One
  `docs/research/` home + the inline format suffice.
- ❌ A **top-level `evidence/` tree** — it **collides with the L0 `sink_server`** evidence sink
  (**hard invariant**); evidence is the sink hash-chain + ADR/DEC + `rrr`.
- ❌ The **6 template files** — use the §6 inline format in the one doc/record.
- ❌ **`AWR-`/`RES-` numbered taxonomies** — reuse the `DEC`/`ADR` series.
- ❌ The template's external **`DEC-009`** numbering — this is the **bstSA** series
  (`DEC-RESEARCH-AWARENESS-001`), not an external counter.

## 8. DEFER (not built)

Full **bstAH / Second Brain**, a **vector DB**, a **knowledge graph**, **RAG**, and **auto-ingestion**
stay **deferred** — `DEC-STAGE-005` (no database / bstAH future) + `ADR-0002` (context-compression
gateway) + #207 (Lifecycle-Aware Memory, Phase 1 only). This procedure runs on **docs + discipline +
the existing loop**; it does **not** stand up a knowledge engine.

## 9. Status & wiring

- **Adopted.** Lives as **this one doc** + **`DEC-RESEARCH-AWARENESS-001`**, indexed in the governance
  README. The procedure formalizes existing practice; it adds no tooling and no taxonomy.
- **AGENTS.md pointer: deliberately omitted (lean).** `AGENTS.md` sits in several test-scope-guard
  allowlists; adding a pointer would wake those guards and require editing ~5 test files — bloat the
  procedure exists to prevent. Discovery is via the **governance README index**; the optional wiring is
  re-evaluated only if a real navigation gap appears. **NO-BUMP docs.**
