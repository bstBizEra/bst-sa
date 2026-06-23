# Stage 4 — System Architecture Design (bstSA)

> **Status: Architecture Recorded.** Decision: `DEC-STAGE-004`. Follows Stage 1
> (`DEC-STAGE-001`), Stage 2 (`DEC-STAGE-002`), Stage 3 (`DEC-STAGE-003`). Maps to DEV
> Glossary **Stage 7 — Architecture & Infrastructure**. This records the architecture bstSA
> **already has** and formalizes its **ADR-native** recording method; it deliberately does
> **not** redesign the system or pull in distributed-systems infrastructure. bstSA is a
> single-author **Python CLI/library** (a modular monolith), not a multi-server web platform —
> so prescribing microservices / Kubernetes / load balancers / message brokers would be
> Stage-7 vocabulary applied to a project that isn't that type: the exact over-engineering the
> Lean Gate, the Stage-Gate, and the readiness checklist's "conditional stage" flag forbid.

## 1. Definition

> Stage 4 fixes **how the system is structured** — its architecture style, the boundaries
> between its parts, and the infrastructure it runs on — and records the **decisions** behind
> those choices *before* they ossify. It turns approved scope (Stage 2) and requirements
> (Stage 3) into a structural shape that the build stages (DB, API, security, DevOps) hang off.

## 2. bstSA reconciliation — architecture is **ADR-native** (the value-add)

bstSA's architecture is **already designed, in use, and recorded**. Don't author a parallel
"architecture document" that duplicates code reality and rots; name the style and keep
recording decisions where they already live.

| Stage-4 concept | bstSA's existing realization |
|---|---|
| Architecture style | a **Modular Monolith** — one `bst_coffee` package, clear sub-package seams |
| Layer / boundary record | the package layout itself + the **Stage-2 module map** (`stage-2-product-scope.md` §3) |
| Architecture decision | an **ADR** in `docs/adr/` (MADR-lite) — e.g. `ADR-0001` memory schema, `ADR-0002` context gateway |
| Architecture review / gate | the **ARCHI Stage-Gate** (`.claude/ARCHITECT.md`, maturity 0–7) at plan time + REV at review |
| Infrastructure | **localhost + git/GitHub + a fenced 3-agent loop** — no servers, containers, or cluster |
| Cross-cutting / agent-safety | the **L0 fence** (`l0/`: shim, hook_gate, lease, halt, sink_server) — a security kernel, not a network tier |
| Change to architecture | a new **ADR** (+ `DEC-*` when governance-bound) + `CHANGELOG` — extend-only, git-native |

**So bstSA's "architecture spec" is its package seams + `docs/adr/` + the Stage-Gate.** A
standalone C4/UML deck or a `docs/04_architecture/` tree is **not** created for it.

## 3. The recorded architecture (names, from DEV Glossary Stage 7 vocabulary)

- **Style: Modular Monolith** — a single deployable Python package with explicit internal seams.
  Chosen over **Microservices** deliberately: one author, one process, no network boundary to
  justify the operational cost. **Layered** within (entry → orchestration → domain → kernel).
- **Seams** (the modules, each a sub-package or module of `src/bst_coffee/`):
  - **`l0/`** — the **L0 fence**: capability manifests, the hook gate, lease/halt, the
    `sink_server` evidence sink. A security/safety kernel that every agent action passes through.
  - **`maw/`** — the **Multi-Agent Workflow** layer: `orchestrator`, `controller`, `drive_cli`,
    `mailbox`, `mission` (signed envelopes), `status`, `templates`. The ARCHI/ENGIN/REV loop.
  - **`memory/`** — the memory `store` + MCP server (the agent long-term-memory surface).
  - **Domain modules** — coffee-costing/pricing/FX/pipeline (`coffee_cost`, `selling_price`,
    `exchange_rate`, `pipeline*`, …): the business logic the OS was first built to serve.
  - **`cli.py` / `__main__.py`** — the entry layer (the CLI/lib boundary; no HTTP surface).
- **Infrastructure (deliberately minimal):** runs on **localhost** under the OS-user fence;
  source + collaboration are **git/GitHub-native**; "deployment" is `uv` + the package, not a
  server. No **VPS / Cloud Server / Container / Kubernetes / Reverse Proxy / Load Balancer**.
- **Agent topology:** three fixed seats (**ARCHI / ENGIN / REV**) + Watcher, isolated by **git
  worktrees** (`agents/1–3`) and the L0 fence — the architectural realization of role
  separation, not a service mesh.

## 4. The Stage-4 gate (when a real architecture decision is being made)

Before a structural choice proceeds: the **style fits the scope** (no microservices/cluster
for a CLI/lib) · the **seam is justified** (a new sub-package earns its boundary) · **agent-safety
& least-privilege** preserved (nothing bypasses the L0 fence) · **infrastructure stays minimal**
unless a real load/availability need is proven (trigger-gated) · the decision is **recorded as an
ADR** (+ `DEC-*` if governance-bound) · **ARCHI Stage-Gate** says build-now is justified ·
over-engineering checked (REV) · human **+1**. This *is* the existing Loop + Stage-Gate — Stage 4
just names the architecture-quality bar and the ADR as its evidence.

## 5. Stage 4 must NOT do

- ❌ **Redesign or "re-architect" the working system** to match a template diagram (churn / theater).
- ❌ Introduce **microservices, Kubernetes, containers, a reverse proxy, a load balancer, or a
  message broker** for a single-author CLI/library (conditional Stage-7 terms on a non-matching
  project — the first over-engineering flag).
- ❌ Stand up **cloud servers / VPS / horizontal scaling** with no proven load or availability need.
- ❌ Author a parallel `docs/04_architecture/` numbered tree or a C4/UML artifact set that
  duplicates the package seams and the existing ADRs.
- ❌ Pull in DB schema, API endpoints, or security controls here (Stages 5/4-API/6 own those).
- ❌ Bypass the **L0 fence** for "architectural convenience" (HARD INVARIANT — agent-safety).

## 6. Folder reconciliation (reuse bstSA homes; do not fork)

Reject the template's `docs/04_architecture/` numbered tree and any top-level `evidence/`
(fork / L0 `sink_server` collision). Architecture **decisions** live in `docs/adr/` (MADR-lite,
the existing home); this Stage-4 **standard** lives here; the decision is
`docs/governance/decisions/DEC-STAGE-004-…` (the bstSA `DEC-STAGE` series). **No
`v0.4.0-architecture-baseline` tag** — bstSA is at v0.35.0; a fresh-repo artifact would mislead.

## 7. Status & next

- **Stage 4: Architecture Recorded** — bstSA is a **modular-monolith Python CLI/library**
  (`l0` fence + `maw` loop + `memory` + domain + CLI), localhost/git-native, recorded
  **ADR-native** + gated by the ARCHI Stage-Gate. No redesign, no distributed infrastructure.
- **Next:** Stage 5 — Database & Data Model (DEV Glossary Stage 5). Note bstSA currently has
  **no database** (CSV/JSON + git-native evidence); Stage 5 should record *that* honestly and
  define the data model only **if/when** a persistent store is actually triggered — not stand
  one up speculatively.
