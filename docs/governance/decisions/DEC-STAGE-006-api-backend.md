# DEC-STAGE-006 — Stage 6 API & Backend Structure

- **Date:** 2026-06-24
- **Status:** Accepted (operator-directed)
- **Responsible agent:** ARCHI
- **Follows:** `DEC-STAGE-005` (Data Model) … `DEC-STAGE-001` (Foundation Ready)

## Decision

Record the **Stage 6 API & backend standard** at `docs/governance/stage-6-api-backend.md`:
the definition, the honest finding that **bstSA has no REST API and no database**, a **map of
bstSA's real non-REST backend** (the **`bst_coffee` CLI + the `maw` orchestrator + the `l0`
fence**, with **MCP `bst-memory`** as its one machine-callable surface and the **fenced loop** as
its "agents" — not REST endpoints), and the **API/backend conventions** to apply *if/when* an app
backend is built (and as the portable kit for new repos).

**Deliberately do NOT design REST endpoints, a FastAPI `src/` backend tree, or RBAC/JWT** for the
**deferred 12-module app** — `DEC-STAGE-002` deferred that app, so building its backend here would
contradict that decision. **bstAH Second Brain, MCP marketplace, Skills Hub, Wiki, knowledge
graph, vector DB, and RAG** are classified **FUTURE** — standard + readiness hooks only.

## Reason

DEV Glossary **Stage 4 (Backend & API)** assumes a programmatic surface over persistent state.
bstSA has neither a REST API nor a database (`DEC-STAGE-005`): its backend is reached by **CLI
argv** and **MCP tool-calls**, fronted by the **L0 fence** (the real "API gateway" analog), and
its agents are the orchestrated loop, not HTTP endpoints. Designing ~80 endpoints, a FastAPI
backend tree, and JWT/RBAC for the deferred 12-module app would manufacture a backend for a
surface that does not exist **and** directly contradict `DEC-STAGE-002` — the over-engineering
the Lean Gate (#253) and the Stage-Gate (#263) exist to prevent. Stage 6's intent is met by
**mapping the real non-REST backend** and **recording the REST conventions as a shelf standard**
(REST-by-default, OpenAPI, versioning, idempotency/rate-limit/audit on money-writes, least-privilege
auth) for the moment a genuine app backend is triggered. The future intelligence/platform surfaces
(bstAH, MCP marketplace, Skills Hub, Wiki, knowledge graph/vector/RAG) have readiness hooks today
but stay **trigger-gated** (Glossary Stage 13; `ADR-0001` Phase-2 trigger).

## Scope

The Stage-6 API/backend *standard + recorded baseline* for bstSA, and the backend standard for
new repos bstSA bootstraps (the portable kit — `regulation.md` §10): map the real invocation
surface; build a REST/app backend only when a real client + persistent state actually exist.

## Included

- `docs/governance/stage-6-api-backend.md` (definition + non-REST backend map + the API/backend
  conventions + the FUTURE classification with readiness hooks + the gate + must-not-do + folder
  reconciliation).
- This decision record. Status: **Backend Mapped + API Standard Recorded (no REST API)**.

## Excluded (deferred / rejected)

- A REST endpoint catalog (~80 endpoints), a **FastAPI `src/` backend tree**, controllers, or
  **RBAC/JWT/session** middleware for the deferred 12-module app (contradicts `DEC-STAGE-002`).
- An HTTP server / API gateway / router with no web client and no DB to serve.
- Building **bstAH / MCP marketplace / Skills Hub / Wiki / knowledge graph / vector DB / RAG**
  (FUTURE — standard + hooks only; Glossary Stage 13, trigger-gated).
- The template's `docs/06_api_backend/` numbered tree and top-level `evidence/` (fork / L0
  `sink_server` collision) — reuse `docs/governance/` + `docs/adr/`.
- A `v0.6.0` API-baseline tag (bstSA is v0.35.0; a fresh-repo artifact that would mislead).

## Impact

Stage 6 has an honest, recorded backend — the `bst_coffee` CLI + `maw` orchestrator + `l0` fence,
with MCP `bst-memory` as its machine surface — plus a reusable REST/app-backend standard on the
shelf, without manufacturing a backend the project does not need or contradicting the Stage-2 app
deferral. The future platform surfaces are named with their hooks, defending against a speculative
build of REST/RAG/marketplace machinery. NO-BUMP docs; zero code.

## Risks

Reading this as "bstSA has no backend" (mitigated: §2 maps the CLI + orchestrator + fence + MCP
as the real backend); reading the standard as a build mandate (mitigated: §3/§4 + this record
state shelf-standard + hooks-only, trigger-gated); doc bloat (mitigated: one consolidated doc,
references `DEC-STAGE-002/004/005`, `ADR-0001`, #207 rather than restating them).

## Provenance

Operator-directed Stage-6: "bstSA has NO REST API and NO database; backend = `bst_coffee` CLI +
`maw` orchestrator + `l0` fence; MCP = `bst-memory`; agents are the fenced loop, not REST. Record
the API/backend standard + map the real non-REST backend; do not design 80 endpoints / a FastAPI
tree / RBAC/JWT for the deferred app; classify bstAH / MCP marketplace / Skills Hub / Wiki /
knowledge-graph / vector / RAG as future." Derived from the DEV Glossary **Stage 4** vocabulary
(`glossary-source-v1.0.md`) + the existing bstSA surfaces + the established `DEC-STAGE` pattern,
2026-06-24. Builds on `DEC-STAGE-005`…`DEC-STAGE-001` and `DEC-DEV-GLOSSARY-001`.
