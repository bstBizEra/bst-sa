# DEC-STAGE-007 — Stage 7 UI / UX & Frontend

- **Date:** 2026-06-24
- **Status:** Accepted (operator-directed)
- **Responsible agent:** ARCHI
- **Follows:** `DEC-STAGE-006` (API & Backend) … `DEC-STAGE-001` (Foundation Ready)

## Decision

Record the **Stage 7 UI/UX & frontend standard** at `docs/governance/stage-7-ui-ux-frontend.md`:
the definition, the honest finding that **bstSA has no frontend and no web UI**, a **map of
bstSA's real interface** (the **`bst_coffee` CLI** + the **`bst-maw-drive` console** + the
**read-only `status.py` board** + the **tmux panes** + **GitHub issues/PRs as the UI**), and the
**UI/UX & frontend conventions** to apply *if/when* a web UI is built (and as the portable kit for
new repos).

**Deliberately do NOT design React/Next.js screens, a `src/frontend` tree, a component library, or a
design system** for the **deferred 12-module app** — `DEC-STAGE-002` deferred that app, so building
its frontend here would contradict that decision. **The React/Next.js app UI, knowledge-graph
visualization, RAG search UI, and the full bstAH UI** are classified **FUTURE** — standard +
readiness hooks only.

## Reason

DEV Glossary **Stage 3 (UI / UX / Frontend)** assumes a human-facing screen surface served by an app
backend. bstSA has neither: it has **no web UI** and **no app backend** (`DEC-STAGE-006`). Its
interface is a **text + workflow** one — the CLI (`bst-coffee`/`bst-pipeline`), the `bst-maw-drive`
console, the read-only `status.py` board (`render_board`, P4 #169), the tmux panes, and the
**GitHub issue/PR loop** (plan → +1 → build → review → merge) as the actual human surface. Designing
20+ React screens, a Next.js frontend tree, a component library, and a design system for the
deferred 12-module app would manufacture a frontend for users who do not exist **and** directly
contradict `DEC-STAGE-002` — the over-engineering the Lean Gate (#253) and the Stage-Gate (#263)
exist to prevent. Stage 7's intent is met by **mapping the real interface** and **recording the
web-UI conventions as a shelf standard** (wireframe→mockup→design-system, component-based,
responsive/mobile-first, accessibility-first, form-validation/state, API-contract-driven) for the
moment a genuine web UI is triggered. The future frontend surfaces (React/Next.js app UI,
knowledge-graph viz, RAG search UI, full bstAH UI) have readiness hooks today but stay
**trigger-gated** (the `DEC-STAGE-002` app deferral; Glossary Stage 13; `ADR-0001` Phase-2 trigger).

## Scope

The Stage-7 UI/UX & frontend *standard + recorded baseline* for bstSA, and the frontend standard for
new repos bstSA bootstraps (the portable kit — `regulation.md` §10): map the real human-facing
surface; build a web/app frontend only when real human web users + an app backend actually exist.

## Included

- `docs/governance/stage-7-ui-ux-frontend.md` (definition + numbering note + the real-interface map
  + the UI/UX & frontend conventions + the FUTURE classification with readiness hooks + the gate +
  must-not-do + folder reconciliation).
- This decision record. Status: **Frontend Mapped + UI/UX Standard Recorded (no web UI)**.

## Excluded (deferred / rejected)

- A 20+ React screen catalog, a **Next.js `src/frontend` tree**, a **component library**, or a
  **design system** for the deferred 12-module app (contradicts `DEC-STAGE-002`).
- A frontend dev server / SPA / PWA with no human web users and no app backend to call.
- A **TUI framework** (curses/textual) where the CLI + `status.py` board already suffice.
- Building the **React/Next.js app UI / knowledge-graph viz / RAG search UI / full bstAH UI /
  operator web dashboard** (FUTURE — standard + hooks only; `DEC-STAGE-002` trigger; Glossary
  Stage 13).
- The template's `docs/07_ui_ux_frontend/` numbered tree and top-level `evidence/` (fork / L0
  `sink_server` collision) — reuse `docs/governance/` + `docs/adr/`.
- A `v0.7.0` UI-baseline tag (bstSA is v0.35.0; a fresh-repo artifact that would mislead).

## Impact

Stage 7 has an honest, recorded interface — the `bst_coffee` CLI + `bst-maw-drive` console +
read-only `status.py` board + tmux + GitHub-as-UI — plus a reusable web-UI standard on the shelf,
without manufacturing a frontend the project does not need or contradicting the Stage-2 app deferral.
The future frontend surfaces are named with their hooks, defending against a speculative build of
React/Next.js/RAG-UI machinery. NO-BUMP docs; zero code.

## Risks

Reading this as "bstSA has no UI" (mitigated: §3 maps the CLI + console + board + tmux + GitHub as
the real interface); reading the standard as a build mandate (mitigated: §4/§5 + this record state
shelf-standard + hooks-only, trigger-gated); the Stage-6 "Next: Testing & QA" pointer reading as a
numbering conflict (mitigated: §2 records the operator-sequenced order — Stage 7 = UI/UX, Glossary
Stage 3; Testing & QA = Glossary Stage 9, a later `DEC-STAGE`); doc bloat (mitigated: one
consolidated doc, references `DEC-STAGE-002/004/006`, `ADR-0001`, #207 rather than restating them).

## Provenance

Operator-directed Stage-7: "bstSA has NO frontend / NO web UI; interface = the `bst_coffee` CLI +
the `bst-maw-drive` console + the read-only `status.py` board + the tmux panes + GitHub (issues and
PRs) as the UI. Record the UI/UX & frontend standard + map the real interface; do not design 20+
React screens / a Next.js `src/frontend` tree / a component library / a design system for the
deferred 12-module app; classify the React/Next.js app, knowledge-graph viz, RAG search UI, and full
bstAH UI as future." Derived from the DEV Glossary **Stage 3** vocabulary (`glossary-source-v1.0.md`)
+ the existing bstSA surfaces + the established `DEC-STAGE` pattern, 2026-06-24. Builds on
`DEC-STAGE-006`…`DEC-STAGE-001` and `DEC-DEV-GLOSSARY-001`.
