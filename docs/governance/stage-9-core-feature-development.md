# Stage 9 — Core Feature Development (bstSA)

> **Status: RECORD-AND-DEFER — Core Features Already Built (MAW OS + bst-coffee); 12-Module App
> Deferred.** Decision: `DEC-STAGE-009`. Follows Stage 1 (`DEC-STAGE-001`) … Stage 8
> (`DEC-STAGE-008`). Draws on DEV Glossary **Stage 1** (Feature / Module / Function) + **Stage 2-B**
> (Product Planning: MVP / Sprint / Backlog / Epic / Task / Milestone). The headline finding:
> **bstSA's core features already exist and are shipped + tested.** Two cores: the working **MAW OS**
> (the fenced 3-agent loop + the **L0 fence** + `drive()` + `orchestrator` + `controller` + the
> governance suite) **and** the **`bst-coffee` product** (export / quote / breakeven / ICO-benchmark
> pricing — **603 tests across 48 files**). This records the core-feature-development **standard**
> (the sprint / feature-build method for *if/when* an app is built, and as the portable kit) and
> **maps bstSA's real, already-built core**. It deliberately does **not** implement Project
> Workspace / Stage Management / Task Board or any of the **deferred 12-module app** — `DEC-STAGE-002`
> deferred that app and is **reaffirmed** here; a single **vertical-slice spike** is the gated next
> step **only if the operator greenlights it**.

## 1. Definition

> Stage 9 / Core Feature Development is the **build phase**: turning the requirements (Stage 2/3) and
> architecture (Stage 4) into **working, tested features** — iterated in **sprints** over a
> **backlog** (epics → tasks), each feature shipped behind tests and the review gate. For a
> greenfield app it produces the **MVP** feature set; for a system whose core **already exists** it
> **records the build method** and **maps the shipped features**, building new ones only on a real,
> gated need.

## 2. bstSA reconciliation — the core is **already built, shipped + tested** (the value-add)

bstSA is **not** pre-build; it is a working system at **v0.35.0**. Its "core feature development" is
**done** for its actual scope. There are two shipped cores:

### 2a. The MAW OS — the agent operating system (already built + tested)

| Component | Module(s) | What it does |
|---|---|---|
| The fenced loop | `maw/orchestrator.py` — `drive()` / `run_once()` / `build_state()` + `GitHubReader` | the self-driving 3-agent loop (ARCHI → ENGIN → REV): reads state, dispatches the next seat |
| The state machine | `maw/controller.py` — `next_action` / `MawState` | decides what the loop does next at each phase |
| The drive console | `maw/drive_cli.py` (`bst-maw-drive`) | the supervised per-cycle entry to the loop |
| The status board | `maw/status.py` — `render_board` | a read-only snapshot of where each issue sits |
| Comms / mission | `maw/mailbox.py`, `maw/mission.py`, `maw/templates.py` | inter-agent messages + signed mission envelopes |
| The **L0 fence** | `l0/` — `hook_gate`, `shim`, `sink_server`/`sink_client`, `lease`, `halt`, `monitor` | signed-manifest authorization + tamper-evident audit (`DEC-STAGE-008`) |
| The governance suite | `docs/governance/` — DEV Glossary + Stage 1–8 standards + Lean Gate + the stage-gate | the method/rules the loop runs under |

### 2b. The `bst-coffee` product — the shipped domain product (already built + tested)

| Feature | Module(s) |
|---|---|
| Export cost build-up (farm-gate → EXW → FOB; DAP-bonded) | `export_cost`, `coffee_cost`, `cost_report`, `consolidate` |
| **`quote`** (export build-up subcommand) | `cli.py` (`quote`), `selling_price` |
| **`breakeven`** (buying-side ceiling: target-margin + market price → max farm-gate) | `cli.py` (`breakeven`), `selling_price` |
| ICO-benchmark pricing / margin analysis | `ico_pricing`, `ico_normalizer` |
| FX | `exchange_rate`, `fx_cache`, `rate_fetchers` |
| Pipeline / IO / release | `pipeline`, `pipeline_runner`, `csv_io`, `config`, `log_emit`, `release` |
| Surface | `cli.py` / `__main__` (`bst-coffee` / `bst-pipeline`) |
| Tested | **603 tests across 48 files** (`uv run pytest`), the CI gate + scope guards + the REV seat |

**So bstSA's core features exist, are shipped, and are tested.** There is **no MVP to build here** —
the MVP shipped. New core features are added **only on a real, gated need**, via the method in §3.

## 3. The core-feature-development standard (the build method for if/when an app is built — and the portable kit)

The sprint / feature-build method bstSA already runs (and that a bootstrapped repo inherits):

- **Backlog-driven:** work from **epics → tasks**, each a GitHub issue; sized to a **sprint /
  milestone**; **scope + acceptance criteria** defined *before* build (Stage 2/3).
- **Vertical slices:** one feature per **branch/PR**, built **domain → surface** (a working slice),
  not a horizontal layer dump.
- **Test-first / test-with (HARD INVARIANT):** every feature ships with **unit + integration tests**;
  **CI green** is a merge gate; **scope guards** block out-of-stage scope.
- **Plan → +1 → build → review → merge:** ARCHI plans (readiness gate) · human **+1** · ENGIN builds
  · REV reviews (**no self-approval**, #205) · human merges.
- **Lean Gate:** build the **minimum** that correctly solves the task; **defer** later-stage concepts;
  record **evidence** (decision record + `rrr`).
- **Extend-only contracts:** CLI / MCP / API changes are additive; **SemVer** the package.
- **Glossary vocabulary:** name work with the source terms (Feature / Module / Function; Sprint /
  Backlog / Epic / Task / Milestone; Business Logic) — never invent vocabulary.

## 4. DEFERRED — the 12-module app (standard + a gated spike only; NOT built)

The "core features" of the deferred bstAH/ERP app (**Project Workspace, Stage Management, Task
Board**, and the rest of the **12 modules**) are **NOT** built here. `DEC-STAGE-002` deferred that
app; this stage **reaffirms** that decision.

| Deferred surface | Status | Gated next step |
|---|---|---|
| The **12-module app** (Project Workspace / Stage Mgmt / Task Board / …) | **DEFERRED** (`DEC-STAGE-002`) | a **single vertical-slice spike** — **one** module, end-to-end (one user flow + one feature + its tests) — **if and only if the operator greenlights it**, behind the Stage gate |

Building the 12-module app now — or even **scaffolding** it "to be ready" — would contradict
`DEC-STAGE-002` and trip the Lean Gate. The trigger is a **real product workload + an explicit
operator greenlight**, not stage sequence. A spike is **one** slice to learn from, never the app.

## 5. The Stage-9 gate (when a NEW core feature is built)

Before a new feature proceeds: a **real need** (a requested feature with scope + acceptance — not
speculative) · **one vertical slice per PR** · **tests ship with it** · **CI green** ·
**Lean-minimum** (no later-stage scaffolding) · **plan → +1 → build → review (no self-approval) →
merge** · evidence recorded (DEC / `rrr`) · ARCHI-reviewed · human **+1**. This *is* the existing
Loop — Stage 9 just names the feature-build bar. **For the deferred app specifically:** also requires
an **explicit operator greenlight** to start even a spike (`DEC-STAGE-002`).

## 6. Stage 9 must NOT do

- ❌ **Implement Project Workspace / Stage Management / Task Board / any of the 12 modules** as a new
  app (contradicts `DEC-STAGE-002`).
- ❌ **Scaffold a `src/` app tree / a new service** for that app "to be ready".
- ❌ **Rewrite or re-home** the working MAW OS or the `bst-coffee` product as a "feature" exercise.
- ❌ Add features **with no tests**, **outside the review gate**, or **bypassing the L0 fence**.
- ❌ Invent vocabulary where the glossary already has a term.

## 7. Folder reconciliation (reuse bstSA homes; do not fork)

Reject the template's `docs/09_core_feature_development/` numbered tree and any top-level `evidence/`
(fork / L0 `sink_server` collision). This Stage-9 standard lives here; feature / architecture
decisions stay ADR-native (`docs/adr/`) and `DEC-STAGE`; the decision is
`docs/governance/decisions/DEC-STAGE-009-core-feature-development.md`. **No `v0.9.0` tag** — bstSA is
at v0.35.0; a fresh-repo artifact would mislead. **NO-BUMP docs.**

## 8. Status & next

- **Stage 9: RECORD-AND-DEFER — core features already built.** The **MAW OS** (the fenced loop + L0
  fence + `drive`/`orchestrator`/`controller` + the governance suite) and the **`bst-coffee`
  product** (export / quote / breakeven / ICO pricing, **603 tests**) are shipped + tested; the
  sprint / feature-build **method is recorded** as the portable kit; the **deferred 12-module app is
  reaffirmed** (`DEC-STAGE-002`), with a **vertical-slice spike** named as the gated next step **only
  if greenlit**.
- **Next:** the remaining DEV-Glossary lifecycle stages as their own `DEC-STAGE` records — e.g.
  **DevOps / CI-CD** (Glossary Stage 8), **Testing & QA** (Stage 9), **Operations** (Stage 10).
  bstSA already runs the relevant controls (**CI + pytest + scope guards + the REV seat**; the
  **token/manifest refresh cron**; the **L0 sink** audit); those stages should **formalize that bar,
  not invent new machinery**.
