# DEC-STAGE-004 — Stage 4 System Architecture Design

- **Date:** 2026-06-23
- **Status:** Accepted (operator-directed)
- **Responsible agent:** ARCHI
- **Follows:** `DEC-STAGE-003` (Requirement Mapping), `DEC-STAGE-002` (Product Scope), `DEC-STAGE-001` (Foundation Ready)

## Decision

Record the **Stage 4 architecture standard** at `docs/governance/stage-4-system-architecture.md`:
the definition, the architecture bstSA **already has** (a **modular-monolith Python CLI/library** —
`l0` fence + `maw` agent-loop + `memory` + domain modules + CLI, on localhost/git-native infra),
the **ADR-native** recording method (`docs/adr/` MADR-lite + the ARCHI Stage-Gate), the
architecture-quality gate, and the must-not-do.

**Deliberately do NOT redesign the system or introduce distributed-systems infrastructure**
(microservices / Kubernetes / containers / load balancers / message brokers / cloud servers).
Those are conditional Stage-7 concepts for a project type bstSA is not.

## Reason

The operator-supplied Stage track reaches DEV Glossary **Stage 7 — Architecture & Infrastructure**.
bstSA's architecture, however, is **already designed, running, and recorded**: the package seams
(`src/bst_coffee/` → `l0`, `maw`, `memory`, domain, `cli`) are a textbook **modular monolith**;
decisions are captured **ADR-native** (`ADR-0001`, `ADR-0002`) and gated by `.claude/ARCHITECT.md`.
Authoring a forward "architecture document" with C4/UML and a distributed topology for a
single-author CLI/library would duplicate code reality, rot, and pull in conditional Stage-7
vocabulary on a non-matching project — the over-engineering the Lean Gate (#253), the Stage-Gate
(#263), and the readiness checklist's "conditional stage invoked on the wrong project type" flag
exist to prevent. Stage 4's intent is satisfied by **naming the style + formalizing the ADR-native
method**, not by manufacturing diagrams for software that already exists.

## Scope

The Stage-4 architecture *method and recorded baseline* for bstSA, and the architecture-recording
standard for new repos bstSA bootstraps (the portable kit's Stage-7 — DEV Glossary `regulation.md`
§10): name the style that fits the scope, record decisions as ADRs, keep infrastructure minimal
until a real need is proven.

## Included

- `docs/governance/stage-4-system-architecture.md` (definition + ADR-native reconciliation +
  the recorded architecture named in Stage-7 vocabulary + the architecture-quality gate +
  must-not-do + folder reconciliation).
- This decision record. Status: **Architecture Recorded**.

## Excluded (deferred / rejected)

- Re-architecting the working system to match a template diagram (churn / theater).
- **Microservices, Kubernetes, containers, reverse proxy, load balancer, message broker, cloud
  servers / VPS, horizontal scaling** — conditional Stage-7 concepts with no proven need (over-engineering).
- A `docs/04_architecture/` numbered tree or a standalone C4/UML artifact set (fork / duplicates
  the package seams + existing ADRs) — reuse `docs/adr/` + `docs/governance/`.
- A `v0.4.0-architecture-baseline` tag (bstSA is v0.35.0; a fresh-repo artifact that would mislead).

## Impact

Stage 4 has a recorded architecture and a reusable architecture-recording method, without
manufacturing diagrams or standing up infrastructure the project does not need. The
modular-monolith + ADR-native + L0-fence shape is now named governance, defending against a
speculative drift into distributed systems. NO-BUMP docs; zero code.

## Risks

Reading this as "architecture is skipped" (mitigated: §2–§3 name the style, the seams, and the
ADR home + Stage-Gate); doc bloat (mitigated: one consolidated doc, references existing ADRs and
the Stage-2 module map rather than redrawing them).

## Provenance

Derived from the DEV Glossary **Stage 7** vocabulary (operator source, `glossary-source-v1.0.md`)
and the established `DEC-STAGE` doc pattern, assessed and reconciled to bstSA's modular-monolith /
ADR-native reality 2026-06-23. (No separate operator-supplied Stage-4 template was provided; the
`DEC-STAGE-003` "Next" note specifying Stage 4 = System Architecture, ADR-native, is the basis.)
Builds on `DEC-STAGE-003`, `DEC-STAGE-002`, `DEC-STAGE-001`, and `DEC-DEV-GLOSSARY-001`.
