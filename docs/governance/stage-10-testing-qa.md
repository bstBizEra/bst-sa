# Stage 10 — Testing & QA (bstSA)

> **Status: RECORD-AND-DEFER — Testing/QA Already Exists and Runs; App Test Suites Deferred.**
> Decision: `DEC-STAGE-010`. Follows Stage 1 (`DEC-STAGE-001`) … Stage 9 (`DEC-STAGE-009`). Maps to
> DEV Glossary **Stage 9 — Testing & Quality Assurance**. The headline finding: **bstSA's
> testing/QA already exists and runs every PR.** It is **pytest** (603 tests across 48 files), the
> **CI gates** (ruff + ruff-format + mypy + pytest in `ci.yml`), the **scope guards**
> (`test_no_unrelated_modifications`, in 20 test files), the **L0 enforcement tests** (the **M6
> subprocess gate** + the full `l0/` suite), the **REV verdicts**, and **`rrr`**. *That* is bstSA QA.
> This records the testing/QA **standard** (test-levels / UAT / defect / release-gate method for
> *if/when* an app is built, and as the portable kit) and **maps bstSA's real, running QA**. It
> deliberately does **not** build app module / API / frontend / E2E / RBAC / UAT test suites — there
> is **no app** to test (`DEC-STAGE-002` / `DEC-STAGE-009`). The **QA agent is REV + CI** — **no new
> QA seat, no new agents**.

## 1. Definition

> Stage 9 / Testing & QA fixes **how quality is proven** — the **test levels** (unit → integration →
> E2E), the **regression / smoke / load / stress / security** types a stage demands, **UAT**, a
> **defect** path, and the **release gate** — *if and when* the system has a surface and users to
> protect. For a web app it produces layered test suites + a UAT sign-off + a release checklist; for
> a system whose QA **already runs** it **records the QA method** and **maps the live gates**,
> adding new test types only on a real, gated need. The readiness checklist's **Stage-9 row** is the
> bar: *unit/integration + the test types the stage demands (regression/load/security/UAT) present*.

## 2. bstSA reconciliation — QA is **pytest + CI gates + scope guards + L0 tests + REV + rrr**, already running (the value-add)

bstSA is **not** pre-QA; quality is **proven on every PR** by an enforced, automated gate. Its
"testing & QA" is **done and running** for its actual scope.

| Stage-9 / Testing-QA concept | bstSA's existing realization |
|---|---|
| **Unit + Integration tests** | **`pytest`** — **603 tests across 48 files** (`uv run pytest`); pure-core unit tests + integration over the CLI/pipeline/`maw`/`l0` seams |
| **Test runner / CI** | **`ci.yml`** — the **pytest** job (`uv run pytest -q`) **and** the **lint + format + types** job (`ruff check` + `ruff format --check` + `mypy`, #246), parallel; **green is the merge gate** |
| **Static-analysis QA** | **ruff** (lint) + **ruff-format** (style) + **mypy** (typed pure cores) — quality gates, not just tests |
| **Scope / regression guard** | **`test_no_unrelated_modifications`** (in **20** test files) — a scope guard that fails a PR reaching outside its declared blast radius |
| **Security / enforcement tests** | the **L0 enforcement suite** — `test_l0_m6_adversarial` (the **M6 subprocess gate**, adversarial) + `test_l0_shim` / `hook_gate` / `sink` / `lease` / `halt` / `monitor` (the fence is **test-enforced**) |
| **UAT / acceptance** | the **human +1** on the issue's **acceptance criteria** (Stage 2/3) — the operator is the acceptance authority |
| **The QA agent / reviewer** | the **REV seat** — identity-gated review verdicts (#205, **no self-approval**); the QA role is **REV + CI**, not a new seat |
| **Defect / postmortem** | GitHub **issues** for defects + **`rrr`** self-learning notes (the retro/learning trail) |
| **QA evidence** | **CI runs** (the gate result) + **REV verdicts** (the review trail) + **`rrr`** — *not* an `evidence/reviews/` tree |
| **Release gate** | `release.yml` + **SemVer** + the green-CI + human-merge gate |

**So bstSA's "QA" is pytest + the CI gates + the scope guards + the L0 enforcement tests + REV + `rrr`,
enforced on every PR.** A separate QA seat, an `evidence/reviews/` tree, and app-level E2E/UAT suites
are **not** created for it.

## 3. The testing/QA standard (conventions for if/when an app is built — and the portable kit)

When a genuine app with a surface + users is triggered (in bstSA or a repo bstSA bootstraps), build
QA to these conventions — until then they are a shelf standard, not a work item:

- **Test pyramid:** many **unit** tests, fewer **integration**, fewest **E2E** — fast feedback at the
  base; don't invert the pyramid.
- **Type-appropriate coverage:** add the types a stage **demands** — **regression** (every fixed bug
  gets a test), **smoke** (post-deploy sanity), **security** (authz/inputs), and **load/stress**
  *only* where a real SLO needs it (Lean — don't load-test a tool with no users).
- **CI as the gate (HARD INVARIANT):** lint + format + types + tests **green is the merge gate**; no
  red merges; flaky tests are fixed or quarantined, not ignored.
- **UAT + acceptance:** features ship against **acceptance criteria** (Stage 2/3); a **UAT** sign-off
  by the business/operator before a user-facing release.
- **Defect lifecycle:** defects are **issues** with a repro + a **regression test**; a **postmortem /
  root-cause** note for incidents.
- **Test data + isolation:** seed/fixtures, no prod data in tests; deterministic (no time/network
  flakiness) — mirror the existing pure-core + injected-seam style.
- **Release gate:** a versioned, reviewed, green-CI release with a **rollback** path (Glossary
  Stage 8 / `DEC-STAGE`-DevOps when recorded).
- **Glossary vocabulary:** name test types from the source (Unit / Integration / E2E / Regression /
  Smoke / Load / Stress / Security / UAT / Test Case) — never invent vocabulary.

## 4. DEFERRED — app test suites (standard only; NOT built)

There is **no app** to test. The deferred 12-module app's QA (module / API / frontend / E2E / RBAC /
UAT test suites) is **NOT** built here — `DEC-STAGE-002` deferred the app and `DEC-STAGE-009`
reaffirmed it.

| Deferred test surface | Status | Gated next step |
|---|---|---|
| App module / API / frontend / E2E / RBAC / UAT suites | **DEFERRED** (no app exists; `DEC-STAGE-002` / `DEC-STAGE-009`) | tests arrive **with** the gated **vertical-slice spike** (one module + its tests), **only if greenlit** — never a standalone test-suite build |

Writing E2E/UAT/RBAC suites for modules that do not exist would manufacture QA for a phantom surface,
contradict `DEC-STAGE-002/009`, and trip the Lean Gate. Tests are written **with** the feature they
cover, behind the Stage gate — not ahead of it.

## 5. The Stage-10 gate (when NEW tests / a new test type are added)

Before new QA work proceeds: it **covers a real feature/risk** (not speculative) · the **right
level** (unit > integration > E2E) · **deterministic** (no flakiness) · **CI-wired** (it runs in
`ci.yml` and gates merge) · a fixed bug **gets a regression test** · **Lean** (no load/UAT/E2E
machinery without a real surface) · evidence is the **CI run + REV verdict + `rrr`** · ARCHI-reviewed
· human **+1**. This *is* the existing Loop — Stage 10 just names the QA bar. **For the deferred app:**
its suites arrive only with an operator-greenlit, Stage-gated slice.

## 6. Stage 10 must NOT do

- ❌ **Build app module / API / frontend / E2E / RBAC / UAT test suites** for the deferred 12-module
  app (no app exists; contradicts `DEC-STAGE-002` / `DEC-STAGE-009`).
- ❌ Add a **new QA seat / new agent** — the QA agent is **REV + CI**.
- ❌ Create an **`evidence/reviews/` tree** — QA evidence is **CI runs + REV verdicts + `rrr`**.
- ❌ Add **load/stress/UAT** machinery with no users or SLO (Lean Gate).
- ❌ Weaken or bypass the **CI gate / L0 enforcement tests** to merge red, or land features **without
  tests**.

## 7. Folder reconciliation (reuse bstSA homes; do not fork)

Reject the template's `docs/10_testing_qa/` numbered tree and any top-level `evidence/` (esp. an
`evidence/reviews/` tree — fork / L0 `sink_server` collision; bstSA QA evidence is **CI runs + REV
verdicts + `rrr`**). This Stage-10 standard lives here; QA/test-architecture decisions stay
`DEC-STAGE` / ADR-native (`docs/adr/`); the decision is
`docs/governance/decisions/DEC-STAGE-010-testing-qa.md`. **No `v0.10.0` tag** — bstSA is at v0.35.0; a
fresh-repo artifact would mislead. **NO-BUMP docs.**

## 8. Status & next

- **Stage 10: RECORD-AND-DEFER — testing/QA already exists and runs.** **pytest** (603 tests) + the
  **CI gates** (ruff + ruff-format + mypy + pytest) + the **scope guards**
  (`test_no_unrelated_modifications`) + the **L0 enforcement tests** (M6 + the `l0/` suite) + **REV
  verdicts** + **`rrr`** prove quality on every PR; the test-levels / UAT / defect / release-gate
  **method is recorded** as the portable kit; app E2E/UAT/RBAC suites stay **deferred** (no app;
  `DEC-STAGE-002` / `DEC-STAGE-009`), arriving only with a greenlit vertical-slice spike. The **QA
  agent is REV + CI** — no new seat.
- **Next:** the remaining DEV-Glossary lifecycle stages as their own `DEC-STAGE` records — e.g.
  **DevOps / CI-CD** (Glossary Stage 8) and **Operations** (Stage 10). bstSA already runs the
  relevant controls (**`ci.yml` + `release.yml`**; the **token/manifest refresh cron**; the **L0
  sink** audit); those stages should **formalize that bar, not invent new machinery**.
