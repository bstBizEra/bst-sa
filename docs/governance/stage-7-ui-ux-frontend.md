# Stage 7 — UI / UX & Frontend (bstSA)

> **Status: Frontend Mapped + UI/UX Standard Recorded (no web UI).** Decision: `DEC-STAGE-007`.
> Follows Stage 1 (`DEC-STAGE-001`) … Stage 6 (`DEC-STAGE-006`). Maps to DEV Glossary **Stage 3
> — UI / UX / Frontend**. The headline finding: **bstSA has no frontend and no web UI.** Its
> interface today is the **`bst_coffee` CLI**, the **`bst-maw-drive` console**, the **read-only
> `status.py` board**, the **tmux panes**, and **GitHub itself (issues + PRs as the UI)**. This
> records the UI/UX & frontend **standard** (conventions for *if/when* a web UI is built, and as
> the portable kit for new repos) and **maps bstSA's real interface**. It deliberately does **not**
> design React/Next.js screens, a component library, or a design system — that is the **deferred
> 12-module app** (`DEC-STAGE-002`), and building it here would contradict that decision and trip
> the Lean Gate.

## 1. Definition

> Stage 3 / UI-UX-Frontend fixes **what the user sees and how they move through the system** — the
> screens, the flows, the components, and the cross-cutting frontend controls (responsive layout,
> form validation, state, accessibility) — *if and when* the system presents a human-facing surface.
> For a web app it produces wireframes → mockups → a design system → a component-based frontend; for
> a CLI/agent system it records the **actual** human-facing surface (text UI + operator console +
> the issue/PR workflow) and keeps the web-UI conventions on the shelf.

## 2. Numbering note (operator-sequenced)

The bstSA `DEC-STAGE` series walks the lifecycle in the operator's chosen order, **not** the raw
Glossary numbering: `DEC-STAGE-004` → Architecture (Glossary 7), `DEC-STAGE-005` → Database
(Glossary 5), `DEC-STAGE-006` → Backend & API (Glossary 4). **Stage 7 here is UI/UX & Frontend
(Glossary Stage 3)**, operator-directed. The Stage-6 doc's "Next: Testing & QA" was a loose forward
pointer; **Testing & QA (Glossary Stage 9)** remains a later `DEC-STAGE` record (see §8).

## 3. bstSA reconciliation — the frontend is a **CLI + console + board + tmux + GitHub**, not a web UI (the value-add)

bstSA *has* a user interface; it is a **text + workflow** interface reached through a terminal and
through GitHub, not a browser. Don't bolt a React/Next.js frontend onto a single-author CLI/agent
system that has no web users and no app backend (`DEC-STAGE-006`) to serve.

| Stage-3 / UI-UX-Frontend concept | bstSA's existing realization |
|---|---|
| Frontend / UI | the **`bst_coffee` CLI** (`cli.py` / `__main__`, console scripts `bst-coffee` / `bst-pipeline`) — a text UI: argv → stdout/files + exit code |
| Operator console | **`bst-maw-drive`** (`maw/drive_cli.py`) — the supervised drive console for the self-driving loop |
| Dashboard | the **read-only `status.py` board** (`maw/status.py`, `render_board`, P4 #169) — a pure text snapshot of where each issue sits in the loop |
| UX / User Flow | the **MAW loop** (issue → plan → **+1** → build → review → merge), surfaced on **GitHub** |
| Navigation | **CLI subcommands** + **tmux panes/windows** (operator pane-switching across agent seats) |
| Forms / input | **CLI args/flags** + **GitHub issue/PR forms** (issue body, PR body, review comments) |
| State / Session | the **fenced loop state** (`orchestrator.build_state`) + the **tmux session** — not browser state/cookies |
| Notifications | **GitHub notifications** + the maw **mailbox/ping** (`maw/mailbox`) — not an in-app notification center |
| Auth on the surface | **OS-user fence + P6 identity-gating** + GitHub auth — not a login screen / JWT session |
| Design System / Component library | **none needed** — text conventions stand in (CLI `--help`, board glyphs, commit/PR format) |
| Accessibility | **terminal-native** (screen-reader-friendly plain text, scriptable `--json`) — no bespoke a11y layer |

**So bstSA's "frontend" is its CLI + `bst-maw-drive` console + `status.py` board + tmux +
GitHub-as-UI.** React, Next.js, a component library, and a design system are **not** created for it.

## 4. The UI/UX & frontend standard (conventions for if/when a web UI is built — and the portable kit)

When a genuine web/human UI is triggered (in bstSA or a repo bstSA bootstraps), build it to these
conventions — until then they are a shelf standard, not a work item:

- **Design before build:** **wireframe → mockup → prototype** approved *before* a line of UI; a
  **design system** (color, typography, spacing, components) defined once and reused.
- **Component-based:** compose from a small **component** set (Button/Card/Modal/Form), not bespoke
  one-off screens; a consistent **layout** + **navigation** model.
- **Responsive & mobile-first:** the layout adapts to device; design from the small screen up.
- **Accessibility (HARD INVARIANT):** **a11y is first-class, not a retrofit** — semantic markup,
  keyboard paths, contrast, labels (WCAG-aligned). A UI that excludes users is not "done".
- **Forms & state:** **form validation** at the edge with clear errors; explicit **state**
  management; **SSR vs CSR** chosen by need (default SSR for content; SPA/PWA only when
  interactivity demands it).
- **Talk to the backend through the contract:** the frontend consumes the **versioned API**
  (`DEC-STAGE-006`) only — never reach into domain logic or a datastore directly; keep the modular
  seams (`DEC-STAGE-004`) so UI concerns don't leak into business logic.
- **CLI/text UI is a legitimate frontend:** for an agent/dev system, a **discoverable** (`--help`),
  **scriptable** (`--json`), **stable/extend-only** CLI + a read-only board *is* the UI — keep it
  honest and don't replace it with a heavier surface that has no users.

## 5. FUTURE (standard + readiness hooks only — defined, not built)

These are **future** frontend surfaces. Record the standard and note the existing hook; **do not
build** the UI now (Lean Gate; tied to the `DEC-STAGE-002` app deferral and Glossary Stage 13):

| Future surface | Existing readiness hook | NOT built |
|---|---|---|
| **React / Next.js 12-module app UI** | `DEC-STAGE-002` deferred app; `DEC-STAGE-006` API standard | the React/Next.js `src/frontend` tree, component library, design system |
| **Knowledge-graph visualization** | `ADR-0001` lifecycle/provenance edges; #207 | a graph-viz UI |
| **RAG search UI** | `bst-memory` MCP; `ADR-0001` | a retrieval/search frontend |
| **Full bstAH UI** | bstAH Second Brain (`DEC-STAGE-006` §4) | the bstAH web app/frontend |
| **Operator web dashboard** | the text `status.py` board (`render_board`) | a hosted web dashboard / SPA |

All stay behind the `DEC-STAGE-002` app trigger and `ADR-0001`'s Phase-2 trigger (a real product
workload + real human web users). Standing any up now is premature later-stage over-engineering.

## 6. The Stage-7 gate (when a real web/human UI is being built)

Before a UI surface proceeds: the **surface is actually needed** (real human web users — not the
operator-on-CLI) · **wireframe/mockup approved** before build · a **design system** defined ·
**responsive + accessible** (WCAG) · talks to the **versioned API only** (no domain/DB reach-in) ·
**state/validation** modeled · over-engineering checked (REV) · ARCHI-reviewed · human **+1**. This
*is* the existing Loop — Stage 7 just names the frontend-quality bar.

## 7. Stage 7 must NOT do

- ❌ **Design 20+ React screens / a Next.js `src/frontend` tree / a component library / a design
  system** for the deferred 12-module app (contradicts `DEC-STAGE-002`; theater for a surface with
  no users).
- ❌ Build **knowledge-graph viz / RAG search UI / the full bstAH UI / an operator web dashboard**
  (future — standard + hooks only, trigger-gated).
- ❌ Invent a **TUI framework** (curses/textual) where the CLI + `status.py` board already suffice.
- ❌ Stand up a frontend dev server / SPA with no human web users and no app backend to call.
- ❌ Leak **UI concerns into the domain modules**, or let a UI shortcut bypass the **L0 fence** /
  identity-gating.

## 8. Folder reconciliation (reuse bstSA homes; do not fork)

Reject the template's `docs/07_ui_ux_frontend/` numbered tree and any top-level `evidence/` (fork /
L0 `sink_server` collision). This Stage-7 standard lives here; UI-affecting **architecture**
decisions stay ADR-native (`docs/adr/`, `DEC-STAGE-004`); the decision is
`docs/governance/decisions/DEC-STAGE-007-ui-ux-frontend.md` (the bstSA `DEC-STAGE` series). **No
`v0.7.0` tag** — bstSA is at v0.35.0; a fresh-repo artifact would mislead. **NO-BUMP docs.**

## 9. Status & next

- **Stage 7: Frontend Mapped + UI/UX Standard Recorded (no web UI).** bstSA's interface is the
  **`bst_coffee` CLI + `bst-maw-drive` console + read-only `status.py` board + tmux panes +
  GitHub (issues/PRs) as the UI**; web-UI conventions (wireframe→mockup→design-system, responsive,
  accessible, component-based, API-contract-driven) are a **shelf standard** for if/when a web UI is
  built; the React/Next.js app UI, knowledge-graph viz, RAG search UI, and full bstAH UI are
  **future** (standard + hooks only).
- **Next:** the remaining DEV-Glossary lifecycle stages as their own `DEC-STAGE` records — e.g.
  **Security** (Glossary Stage 6), **DevOps/CI-CD** (Stage 8), **Testing & QA** (Stage 9),
  **Operations** (Stage 10). bstSA already runs the relevant controls (the **L0 fence +
  P6 identity-gating** for security, **CI + pytest + scope guards + the REV seat** for testing, the
  **token/manifest refresh cron** for ops); those stages should **formalize that bar, not invent new
  machinery**.
