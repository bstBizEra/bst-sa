# DEC-DEV-GLOSSARY-001 — Adopt DEV Glossary v1.0 as a bstSA Development Governance Regulation

- **Date:** 2026-06-21
- **Status:** Accepted (operator-directed adoption)
- **Responsible agent:** ARCHI (with DEV / QA / DOCS / REVIEWER input)
- **Supersedes:** the proposed DEC-006 awareness layer (consolidated — one record for one initiative)

## Decision

Adopt **DEV Glossary v1.0** as bstSA's official controlled vocabulary (**knowledge**) and a
**binding plan-time scope/stage gate** (**readiness**). Implemented minimally as
docs+doctrine on bstSA's existing surfaces — **no new code, service, database, or
retrieval engine**:

- `docs/governance/dev-glossary/glossary-source-v1.0.md` — the full ~310-term, 14-stage
  bilingual vocabulary (source of truth, change-controlled).
- `docs/governance/dev-glossary/regulation.md` — the binding rule, the 14-stage scope axis
  vs. the orthogonal 0–7 maturity axis, applicability, regulation-vs-awareness criteria,
  scope-boundary rules, change control, onboarding-by-role, and the **new-repo portable
  guide** (§10).
- `docs/governance/dev-glossary/stage-readiness-checklist.md` — the 10 stage-gate
  questions + per-stage readiness cards + QA checkpoints + over-engineering smells.
- Wiring: `AGENTS.md` §"DEV Glossary (regulation)"; glossary duties in
  `.claude/{ARCHITECT,ENGINEER,REVIEWER}.md`; `rrr` records stage(s) + scope deferred.

## Reason

Scope discipline needs a shared, named, binding yardstick across Business, Product, BA,
Developer, QA, DevOps, AI Agent, and Stakeholder. The intent is bstSA-native; the glossary's
own Stage-13 terms (Planner/Executor/Reviewer Agent, Human-in-the-Loop, MCP, Memory
Lifecycle, Provenance) already describe bstSA — so this names what exists rather than
building something new. The full 12-file enterprise structure (parallel `docs/NN_*`,
`con_agents/`, top-level `evidence/`) was **rejected** as premature and convention-forking
(Lean Gate #253, Stage-Gate #263, Governance Rule "no RAG/vector/automation unless ready").

## Scope

1. **bstSA's own work** — every task in this repo declares its glossary stage(s) and maps
   scope before advancing.
2. **Every NEW repo bstSA builds** — the glossary is a **portable governance kit**: bstSA
   carries `glossary-source` + `stage-readiness-checklist` into each new project as the
   Stage-1 Foundation bar, shared vocabulary, and stage-by-stage scope guide (regulation §10).

## Included

- The 3 docs above + this decision record + the AGENTS.md / `.claude/` wiring.
- Binding rule: no stage advances without its glossary terms, scope, out-of-scope,
  deliverables, risks, and acceptance criteria reviewed and mapped.

## Excluded (deferred / rejected)

- Parallel `docs/00_/04_/08_/10_*` taxonomy; `con_agents/` tree (use `.claude/`); top-level
  `evidence/` tree (collides with the L0 sink_server's "evidence") — revisit at ≥3 real
  multi-stage projects.
- Structured/queryable glossary (JSON/DB) — defer until manual lookup is the bottleneck.
- AI/RAG/vector glossary engine — reject now; revisit only at genuine Stage-13 readiness
  with real volume + an eval harness.
- Pre-annotating all terms regulation-vs-awareness; authoring per-stage detail for stages
  no current project touches (seed on need).

## Impact

- Plans, reviews, and retrospectives gain a binding scope declaration.
- Reusable across every bstSA project (coffee tool, BizEra ERP, future verticals) and every
  new repo bstSA bootstraps.
- Zero runtime/code surface; shipped as one NO-BUMP docs/governance PR.

## Risks

- Over-building the regulation (R0) → mitigated: docs+doctrine only; full tree deferred.
- Convention fork (R1) → mitigated: reuse existing surfaces.
- Regulation-vs-awareness mislabeling (R3) → mitigated: criterion tied to HARD INVARIANTS.
- Checklist theater (R4) → mitigated: gate lives in the Stage-Gate + rrr that already run.

## Provenance

Source `Developer System Glossary v1.0` (operator) ingested 2026-06-21 from
`/mnt/c/Users/ounkh/Downloads/` (read via docx stdlib extraction; no Drive/poppler).
14 stages, A/B/C sub-sections, ~310 bilingual TH/EN terms + 3 appendices (learning order,
top-50, executive summary).
