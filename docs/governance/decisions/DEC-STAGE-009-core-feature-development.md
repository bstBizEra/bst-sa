# DEC-STAGE-009 — Stage 9 Core Feature Development (record-and-defer)

- **Date:** 2026-06-24
- **Status:** Accepted (operator-directed)
- **Responsible agent:** ARCHI
- **Follows:** `DEC-STAGE-008` (Authentication & Permission) … `DEC-STAGE-001` (Foundation Ready)

## Decision

Record the **Stage 9 core-feature-development standard** at
`docs/governance/stage-9-core-feature-development.md` as **RECORD-AND-DEFER**: the definition, the
honest finding that **bstSA's core features already exist and are shipped + tested**, a **map of the
two real cores**, and the **sprint / feature-build conventions** to apply *if/when* an app is built
(and as the portable kit for new repos).

bstSA's real, already-built core, mapped: **the MAW OS** — the fenced 3-agent loop (`maw/orchestrator`
`drive()`/`run_once()`/`build_state()`), the state machine (`maw/controller`), the drive console
(`bst-maw-drive`), the status board (`maw/status`), comms/mission (`maw/mailbox`/`mission`/
`templates`), the **L0 fence** (`l0/`), and the governance suite; **the `bst-coffee` product** —
export cost build-up, `quote`, `breakeven`, ICO-benchmark pricing, FX, and the pipeline, behind
**603 tests across 48 files** + CI + scope guards + the REV seat.

**Deliberately do NOT implement Project Workspace / Stage Management / Task Board or any of the
12-module app.** `DEC-STAGE-002` deferred that app and is **reaffirmed** here; a single
**vertical-slice spike** (one module, end-to-end) is the **gated** next step **only if the operator
greenlights it**. User-facing app modules stay **FUTURE** until a real product workload + greenlight.

## Reason

DEV Glossary **Stage 1** (Feature / Module / Function) + **Stage 2-B** (Product Planning: MVP /
Sprint / Backlog / Epic / Task / Milestone) frame core feature development as the **build phase** that
turns requirements + architecture into working, tested features. For bstSA that phase is **already
complete for its actual scope**: it is a working system at v0.35.0 with two shipped, tested cores
(the MAW OS and the `bst-coffee` product). Implementing the deferred 12-module app's features now —
or scaffolding a `src/` app tree "to be ready" — would manufacture a second product the project has
**not** scoped to build, **directly contradict `DEC-STAGE-002`**, and trip the Lean Gate (#253) and
the Stage-Gate (#263). Stage 9's intent is met by **mapping the real shipped core** and **recording
the feature-build method as a shelf standard** (backlog-driven epics→tasks; vertical slices per PR;
test-first with CI as a merge gate; plan → +1 → build → review with no self-approval → merge; Lean-
minimum; extend-only contracts; glossary vocabulary). The deferred app's modules keep their hook
(the requirement/scope work of Stages 2/3) but stay **trigger-gated**: a vertical-slice spike is the
only sanctioned move, and only on an explicit operator greenlight.

## Scope

The Stage-9 core-feature-development *standard + recorded baseline* for bstSA, and the feature-build
standard for new repos bstSA bootstraps (the portable kit — `regulation.md` §10): map the shipped
core; build a new core feature only on a real, gated need; build the deferred app's modules only
behind an operator-greenlit, Stage-gated vertical-slice spike.

## Included

- `docs/governance/stage-9-core-feature-development.md` (definition + the two-core map of the
  already-built MAW OS and `bst-coffee` product + the sprint/feature-build conventions + the DEFERRED
  12-module app with its gated-spike next step + the gate + must-not-do + folder reconciliation).
- `docs/governance/README.md` updated (navigation only — Stages 1–9 recorded; add Stage 9 +
  `DEC-STAGE-009`).
- This decision record. Status: **RECORD-AND-DEFER — Core Features Already Built; 12-Module App
  Deferred**.

## Excluded (deferred / rejected)

- Implementing **Project Workspace / Stage Management / Task Board / any of the 12 modules** as a new
  app (contradicts `DEC-STAGE-002`).
- **Scaffolding a `src/` app tree / a new service** for that app ahead of need.
- **Rewriting or re-homing** the working MAW OS or `bst-coffee` product as a "feature" exercise.
- Any feature added **without tests**, **outside the review gate**, or **bypassing the L0 fence**.
- The template's `docs/09_core_feature_development/` numbered tree and top-level `evidence/` (fork /
  L0 `sink_server` collision) — reuse `docs/governance/` + `docs/adr/`.
- A `v0.9.0` feature-baseline tag (bstSA is v0.35.0; a fresh-repo artifact that would mislead).

## Impact

Stage 9 has an honest, recorded core — the already-built, tested MAW OS + `bst-coffee` product — plus
a reusable feature-build standard on the shelf, without manufacturing the deferred app or
contradicting `DEC-STAGE-002`. The "core features already exist" finding is **verifiable** (the `maw/`
+ `l0/` modules; the `bst-coffee` CLI; 603 passing tests), not aspirational. The deferred app is
reaffirmed with exactly one sanctioned, gated move (a greenlit vertical-slice spike), defending
against a speculative 12-module build. NO-BUMP docs; zero code.

## Risks

Reading "record-and-defer" as "bstSA built nothing" (mitigated: §2 maps two shipped, tested cores
with their modules); reading the standard as a build mandate for the app (mitigated: §4 + this record
state DEFERRED + reaffirm `DEC-STAGE-002`, spike-only and greenlight-gated); scope creep via "just
scaffold it" (mitigated: §6 must-not-do forbids scaffolding ahead of need); doc bloat (mitigated: one
consolidated doc + a navigation-only index line, references `DEC-STAGE-002`, the `maw`/`l0` modules,
and the test suite rather than restating them).

## Provenance

Operator-directed Stage-9 (record-and-defer; operator confirmed do NOT build the 12-module app,
`DEC-STAGE-002` stands): "bstSA's core features ALREADY EXIST and are shipped + tested — the working
MAW OS (the fenced 3-agent loop, the L0 fence, `drive()` + `orchestrator` + `controller`, the
governance suite incl. DEV Glossary + stage standards) AND the `bst-coffee` product (export / quote /
breakeven / ICO pricing, 580+ tests). Record the core-feature-development standard (the sprint/
feature-build method, the portable kit) + map the real already-built core; do not implement Project
Workspace / Stage Mgmt / Task Board etc. as a new app (that is the deferred 12-module app); reaffirm
`DEC-STAGE-002` and note a vertical-slice spike is the gated next step IF ever greenlit." Verified
live: `maw/` + `l0/` modules present; `bst-coffee` `quote`/`breakeven`/export subcommands present;
**603 tests across 48 files** collected via `uv run pytest`. Derived from the DEV Glossary **Stage 1
+ Stage 2-B** vocabulary (`glossary-source-v1.0.md`) + the established `DEC-STAGE` pattern,
2026-06-24. Builds on `DEC-STAGE-008`…`DEC-STAGE-001` and `DEC-DEV-GLOSSARY-001`.
