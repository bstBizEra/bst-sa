# DEC-STAGE-010 — Stage 10 Testing & QA (record-and-defer)

- **Date:** 2026-06-24
- **Status:** Accepted (operator-directed)
- **Responsible agent:** ARCHI
- **Follows:** `DEC-STAGE-009` (Core Feature Development) … `DEC-STAGE-001` (Foundation Ready)

## Decision

Record the **Stage 10 testing & QA standard** at `docs/governance/stage-10-testing-qa.md` as
**RECORD-AND-DEFER**: the definition, the honest finding that **bstSA's testing/QA already exists and
runs every PR**, a **map of the live QA gates**, and the **test-levels / UAT / defect / release-gate
conventions** to apply *if/when* an app is built (and as the portable kit for new repos).

bstSA's real, running QA, mapped: **pytest** (603 tests across 48 files); the **CI gates** in
`ci.yml` (the **pytest** job + the **lint + format + types** job — ruff + ruff-format + mypy, #246),
green as the **merge gate**; the **scope guards** (`test_no_unrelated_modifications`, in 20 test
files); the **L0 enforcement tests** (`test_l0_m6_adversarial` — the **M6 subprocess gate** — + the
full `l0/` suite); the **REV verdicts** (identity-gated, #205, no self-approval); and **`rrr`**. QA
evidence is **CI runs + REV verdicts + `rrr`**.

**Deliberately do NOT build app module / API / frontend / E2E / RBAC / UAT test suites** — there is
**no app** to test (`DEC-STAGE-002` / `DEC-STAGE-009`). The **QA agent is REV + CI** — **no new QA
seat, no new agents**. App test suites stay **deferred**, arriving only **with** a greenlit
vertical-slice spike.

## Reason

DEV Glossary **Stage 9 (Testing & Quality Assurance)** frames QA as the layered proof of quality
(unit → integration → E2E; regression / smoke / load / stress / security; UAT; a defect path; a
release gate). For bstSA that proof **already runs on every PR**: pytest (603 tests), the `ci.yml`
lint/format/type/test gates, the scope guards, the test-enforced L0 fence, the REV review verdicts,
and `rrr`. Building E2E / UAT / RBAC / module / API / frontend test suites for the deferred 12-module
app would manufacture QA for a surface that does not exist, **directly contradict `DEC-STAGE-002` /
`DEC-STAGE-009`**, and trip the Lean Gate (#253) and the Stage-Gate (#263). Adding a new "QA seat"
would also contradict the single-loop model — the reviewer (REV) + CI **is** the QA function. Stage
10's intent is met by **mapping the live QA** and **recording the QA method as a shelf standard**
(the test pyramid; type-appropriate coverage; CI-as-the-gate; UAT/acceptance; the defect lifecycle;
deterministic test data; the release gate). The deferred app's suites keep their hook (the feature
they will cover) but stay **trigger-gated**: tests arrive **with** an operator-greenlit, Stage-gated
vertical slice, never as a standalone test-suite build.

## Scope

The Stage-10 testing/QA *standard + recorded baseline* for bstSA, and the QA standard for new repos
bstSA bootstraps (the portable kit — `regulation.md` §10): map the live QA gates; add new tests/types
only on a real, gated need; write app test suites only **with** a greenlit vertical-slice spike. The
QA function is **REV + CI** — no new seat.

## Included

- `docs/governance/stage-10-testing-qa.md` (definition + the live-QA map of pytest + the CI gates +
  the scope guards + the L0 enforcement tests + REV + `rrr` + the QA conventions + the DEFERRED app
  suites with their gated-spike next step + the gate + must-not-do + folder reconciliation).
- `docs/governance/README.md` updated (navigation only — Stages 1–10 recorded; add Stage 10 +
  `DEC-STAGE-010`).
- This decision record. Status: **RECORD-AND-DEFER — Testing/QA Already Runs; App Suites Deferred**.

## Excluded (deferred / rejected)

- **App module / API / frontend / E2E / RBAC / UAT test suites** for the deferred 12-module app (no
  app exists; contradicts `DEC-STAGE-002` / `DEC-STAGE-009`).
- A **new QA seat / new agent** (the QA agent is **REV + CI**).
- An **`evidence/reviews/` tree** (QA evidence is **CI runs + REV verdicts + `rrr`**).
- **Load / stress / UAT** machinery with no users or SLO (Lean Gate).
- The template's `docs/10_testing_qa/` numbered tree and top-level `evidence/` (fork / L0
  `sink_server` collision) — reuse `docs/governance/` + `docs/adr/`.
- A `v0.10.0` QA-baseline tag (bstSA is v0.35.0; a fresh-repo artifact that would mislead).

## Impact

Stage 10 has an honest, recorded QA function — pytest + the CI lint/format/type/test gates + the
scope guards + the test-enforced L0 fence + REV verdicts + `rrr`, enforced on every PR — plus a
reusable QA standard on the shelf, without manufacturing app test suites the project does not need or
adding a redundant QA seat. The "QA already runs" finding is **verifiable** (`ci.yml`; 603 collected
tests; the `test_no_unrelated_modifications` guard in 20 files; `test_l0_m6_adversarial`), not
aspirational. The deferred app suites are reaffirmed with exactly one sanctioned path (tests with a
greenlit slice), defending against a speculative E2E/UAT build. NO-BUMP docs; zero code.

## Risks

Reading "record-and-defer" as "bstSA has no QA" (mitigated: §2 maps the live, enforced gates with
their files); reading the standard as a build mandate for app suites (mitigated: §4 + this record
state DEFERRED + reaffirm `DEC-STAGE-002/009`, slice-gated); scope creep via a "QA seat" or
`evidence/reviews/` tree (mitigated: §6 must-not-do forbids both — QA is REV + CI, evidence is CI +
verdicts + `rrr`); doc bloat (mitigated: one consolidated doc + a navigation-only index line,
references `ci.yml`, the L0 suite, `DEC-STAGE-002/009` rather than restating them).

## Provenance

Operator-directed Stage-10 (record-and-defer): "bstSA testing/QA ALREADY EXISTS and runs — pytest
(603 tests), the CI gates (ruff + ruff-format + mypy + pytest in `ci.yml`), the scope guards
(`test_no_unrelated_modifications`), the L0 enforcement tests (the M6 subprocess gate), REV verdicts,
and `rrr`. THAT is bstSA QA. Record the Testing/QA standard (test-levels / UAT / defect / release-gate
method, the portable kit) + map the real QA; do not build app module/API/frontend/E2E/RBAC/UAT test
suites for the deferred 12-module app (no app exists; `DEC-STAGE-002/009`); QA agent = REV + CI (no
new QA seat, no new agents); QA evidence = CI runs + REV verdicts + `rrr`." Verified live: `ci.yml`
runs ruff + ruff-format + mypy + pytest; **603 tests across 48 files**; the
`test_no_unrelated_modifications` guard in **20** files; `test_l0_m6_adversarial` + the `l0/` suite
present. Derived from the DEV Glossary **Stage 9** vocabulary (`glossary-source-v1.0.md`) + the
established `DEC-STAGE` pattern, 2026-06-24. Builds on `DEC-STAGE-009`…`DEC-STAGE-001` and
`DEC-DEV-GLOSSARY-001`.
