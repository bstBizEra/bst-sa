# Stage 6 — API & Backend Structure (bstSA)

> **Status: Backend Mapped + API Standard Recorded (no REST API).** Decision: `DEC-STAGE-006`.
> Follows Stage 1 (`DEC-STAGE-001`) … Stage 5 (`DEC-STAGE-005`). Maps to DEV Glossary **Stage 4
> — Backend & API**. The headline finding: **bstSA has no REST API and no database
> (`DEC-STAGE-005`).** Its backend today is the **`bst_coffee` CLI + the `maw` orchestrator +
> the `l0` fence**; its one machine-callable external surface is **MCP (`bst-memory`)**; its
> "agents" are the **fenced loop**, not REST endpoints. This records the API/backend **standard**
> (conventions for *if/when* an app backend is built, and as the portable kit for new repos) and
> **maps bstSA's real non-REST backend**. It deliberately does **not** design REST endpoints, a
> FastAPI backend tree, or RBAC/JWT — that is the **deferred 12-module app** (`DEC-STAGE-002`),
> and building it here would contradict that decision and trip the Lean Gate.

## 1. Definition

> Stage 4/Backend fixes **how the system's logic is reached and how systems talk to it** — the
> request/response contract, the endpoints, the protocol, and the cross-cutting controls (auth,
> idempotency, rate-limit, versioning) — *if and when* the system exposes a programmatic surface.
> For a web app it produces an API spec + a backend service layer; for a CLI/agent system it
> records the **actual** invocation surface and keeps the REST conventions on the shelf.

## 2. bstSA reconciliation — the backend is a **CLI + orchestrator + fence**, not REST (the value-add)

bstSA *has* a backend; it is reached by argv and tool-calls, not HTTP. Don't bolt a REST service
onto a single-author CLI/agent system that has no web client and no database to serve.

| Stage-4/Backend concept | bstSA's existing realization |
|---|---|
| Backend logic | the **`bst_coffee` package** — domain modules (costing/pricing/FX/pipeline) |
| Invocation surface ("endpoints") | the **CLI** (`cli.py` / `__main__`) subcommands + the **MCP tools** of `bst-memory` |
| Request / Response | CLI **argv → stdout/files + exit code**; MCP **tool-call → structured result** (not HTTP req/resp) |
| Control plane / orchestration | **`maw/`** — `orchestrator`, `controller`, `drive_cli`, `mailbox`, `mission` (the agent loop) |
| "API gateway" / request admission | the **L0 fence** (`hook_gate` + capability manifests) — gates every agent action; the real gateway analog |
| External protocol surface | **MCP** — the `bst-memory` server is the one machine-callable interface today |
| Auth on the surface | **OS-user fence + P6 identity-gating** (Glossary Stage 6 — already in force) |
| Idempotency / rate-limit | **`l0` lease/halt** + the loop's single-flight dispatch (not HTTP `Idempotency-Key`) |
| API versioning | the package **SemVer** + the extend-only CLI/MCP contract |

**So bstSA's "API" is its CLI subcommands + MCP tools, fronted by the L0 fence.** A REST service,
an HTTP router, controllers, and JWT middleware are **not** created for it.

## 3. The API/backend standard (conventions for if/when an app backend is built — and the portable kit)

When a genuine app backend is triggered (in bstSA or a repo bstSA bootstraps), build it to these
conventions — until then they are a shelf standard, not a work item:

- **Style:** prefer **REST** with resource-noun endpoints; reach for GraphQL/RPC/gRPC only on a
  proven need (default REST — the Lean choice).
- **Contract:** explicit **request/response schemas**, correct **HTTP status codes**, an
  **OpenAPI** spec as the source of truth; **versioned** (`/v1`), additive/extend-only changes.
- **Money & writes (HARD INVARIANT):** **idempotency keys** on non-idempotent writes,
  **rate-limits**, and an **audit trail** — matches the readiness checklist's Stage-4 QA row
  ("endpoints, status codes, idempotency/rate-limit where money/writes are involved").
- **Auth:** authn + **least-privilege** authz (RBAC/JWT) designed at the API edge — but as
  **Glossary Stage 6** work, gated and only when the surface exists.
- **Layering:** keep the modular-monolith seams (`DEC-STAGE-004`) — controller → service →
  domain; don't let HTTP concerns leak into domain logic.
- **MCP as a first-class surface:** for agent-facing systems, an **MCP server** (tools/resources)
  is a legitimate backend interface — schema-typed, versioned, and fence-gated like any API.

## 4. FUTURE (standard + readiness hooks only — defined, not built)

These are **future** intelligence/platform surfaces. Record the standard and note the existing
hook; **do not build** the engine now (Lean Gate; mostly Glossary Stage 13 — trigger-gated):

| Future surface | Existing readiness hook | NOT built |
|---|---|---|
| **bstAH Second Brain** | `ADR-0001` lifecycle/provenance edges; #207; `ADR-0002` (`DEC-STAGE-005` §4) | knowledge store / retrieval engine |
| **MCP marketplace** | MCP already in use (`bst-memory`) | a registry/marketplace service |
| **Skills Hub** | `.claude/` skills already exist | a hosted skills catalog/backend |
| **Wiki** | `docs/` + `knowledge/playbooks/` (git-native) | a wiki app/backend |
| **Knowledge graph / Vector DB / RAG** | `ADR-0001` edges; #207 phased plan | graph DB, vector store, embedding/RAG pipeline |

All stay behind `ADR-0001`'s Phase-2 trigger (archive past ~2–3k `rrr` lines **and** a real
product workload). Standing any up now is premature later-stage over-engineering.

## 5. The Stage-6 gate (when a real backend/API surface is being built)

Before an API surface proceeds: the **surface is actually needed** (a real client / a real DB to
serve — not speculative) · **REST-by-default** unless a need justifies otherwise · contract +
**status codes** defined · **idempotency/rate-limit/audit** on money/writes · **authn/authz** at
the edge (least-privilege) · **versioned**, extend-only · **fence/identity** preserved (nothing
bypasses L0) · over-engineering checked (REV) · ARCHI-reviewed · human **+1**. This *is* the
existing Loop — Stage 6 just names the backend-quality bar.

## 6. Stage 6 must NOT do

- ❌ **Design 80 REST endpoints / a FastAPI `src/` backend tree / controllers** for the deferred
  12-module app (contradicts `DEC-STAGE-002`; theater for a surface that doesn't exist).
- ❌ Add **RBAC/JWT/session middleware** for that deferred app (Glossary Stage 6 work, no surface).
- ❌ Build **bstAH / MCP marketplace / Skills Hub / Wiki / knowledge graph / vector DB / RAG**
  (future — standard + hooks only, trigger-gated).
- ❌ Stand up an HTTP server / API gateway / router with no web client and no DB to serve.
- ❌ Leak HTTP concerns into the domain modules, or bypass the **L0 fence** for an API shortcut.

## 7. Folder reconciliation (reuse bstSA homes; do not fork)

Reject the template's `docs/06_api_backend/` numbered tree and any top-level `evidence/` (fork /
L0 `sink_server` collision). This Stage-6 standard lives here; backend **architecture** decisions
stay ADR-native (`docs/adr/`, `DEC-STAGE-004`); the decision is
`docs/governance/decisions/DEC-STAGE-006-…` (the bstSA `DEC-STAGE` series). **No `v0.6.0` tag** —
bstSA is at v0.35.0; a fresh-repo artifact would mislead.

## 8. Status & next

- **Stage 6: Backend Mapped + API Standard Recorded (no REST API).** bstSA's backend is the
  **`bst_coffee` CLI + `maw` orchestrator + `l0` fence**, with **MCP (`bst-memory`)** as its one
  machine surface; REST conventions are a **shelf standard** for if/when an app backend is built;
  bstAH / MCP marketplace / Skills Hub / Wiki / knowledge-graph / vector / RAG are **future**
  (standard + hooks only).
- **Next:** Stage 7 — Testing & QA (DEV Glossary Stage 9). Note bstSA already runs **pytest + the
  CI gate + scope guards + the REV seat**; Stage 7 should formalize that bar, not invent a new
  test framework.
