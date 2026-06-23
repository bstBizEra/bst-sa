# DEC-STAGE-002 — Stage 2 Product Scope & Module Definition

- **Date:** 2026-06-23
- **Status:** Accepted (operator-directed)
- **Responsible agent:** ARCHI
- **Follows:** `DEC-STAGE-001` (Stage 1 Foundation Ready)

## Decision

Define bstSA's product as the **Multi-Agent Workflow OS** in
`docs/governance/stage-2-product-scope.md`: positioning, user roles, a **reconciled module
map**, the MVP boundary, non-MVP/future scope, conceptual data objects, and must-not-do.

**MVP = the MAW OS as it already exists** (git/GitHub-native flows + doctrine + the fenced
loop + the CLI). The proposed 12 product modules are mapped to their existing bstSA
realizations — **11 of 12 already exist**; the only thin area is a richer status/KPI surface
(trigger-gated). **No new 12-module application is built or committed to.** Second Brain and
all UI/SaaS/automation layers are **defined as future, not built**.

## Reason

The operator-supplied Stage-2 template frames bstSA as a 12-module product application
(Project Workspace, Task Board, Dashboards, etc.). But those modules already exist as bstSA
mechanisms: Stage-Gate + DEV Glossary (Stage Management), GitHub issues/PRs (Requirement +
Task Board), `.claude/` + L0 + `drive()` (Agent Control Center), `docs/` + `knowledge/`
(Documentation Hub), `docs/adr/` + `decisions/` + `rrr` + L0 sink_server (Evidence Log),
REV + CI (Review/QA), `CHANGELOG` + `release.yml` (Release Log), the Lean Gate (Risk Check).
Building a separate application would duplicate the OS — the over-engineering the Lean Gate
(#253) and Stage-Gate (#263) exist to prevent. Stage 2 is a definition stage; defining the
MVP as "what exists + named gaps" is the honest, lean scope.

## Scope

Product-scope definition for bstSA (the OS) and the scoping standard for new repos bstSA
builds (the portable kit's Stage-2 — DEV Glossary `regulation.md` §10).

## Included

- `docs/governance/stage-2-product-scope.md` (positioning + reconciled module map + MVP +
  future + conceptual objects + must-not-do + folder reconciliation).
- This decision record. Status: **Product Scope Defined**.

## Excluded (deferred / rejected)

- Building any of the 12 modules as a new application; any web/UI/backend/DB/SaaS layer.
- **Second Brain** implementation (define-only; maps to memory + #207 + ADR-0002, trigger-gated).
- The template's `docs/02_product/` 9-file numbered tree and top-level `evidence/` (fork /
  L0 collision) — reuse `docs/governance/` + `docs/governance/decisions/`.
- New QA/DOCS agent seats (folded as duties; "no new agents").

## Impact

bstSA has a written, honest product scope: it is the MAW OS, MVP-complete in mechanism form;
future app/intelligence layers are explicitly deferred. Prevents a pivot into building a
duplicate PM/ERP SaaS. NO-BUMP docs; zero code.

## Risks

Mis-reading the doc as a build mandate (mitigated: §3/§4 + this record state MVP = existing,
no app build); governance-doc bloat (mitigated: one consolidated doc, cross-references
existing mechanisms).

## Provenance

Operator-supplied Stage-2 template, assessed and reconciled to bstSA reality 2026-06-23.
Builds on `DEC-STAGE-001` and `DEC-DEV-GLOSSARY-001`.
