# bstSA Governance Suite — Index

A navigable index of the bstSA governance documents. Each entry links the document
and states its one-line purpose. This page is **navigation only** — it sets no policy
and restates no content; the linked documents are authoritative.

## Regulation — DEV Glossary

- [dev-glossary/regulation.md](dev-glossary/regulation.md) — the DEV Glossary v1.0 regulation: bstSA's official controlled vocabulary and binding plan-time scope/stage gate.
- [dev-glossary/glossary-source-v1.0.md](dev-glossary/glossary-source-v1.0.md) — the canonical, change-controlled vocabulary (source of truth): ~310 bilingual TH/EN terms across the glossary stages.
- [dev-glossary/stage-readiness-checklist.md](dev-glossary/stage-readiness-checklist.md) — the binding stage-gate checklist run by ARCHI at plan time and REVIEWER at review time; any NO holds the stage.

## Lean / Minimality policy

- [BST-SA_MINIMALITY_POLICY.md](BST-SA_MINIMALITY_POLICY.md) — the Lean Engineering Gate doctrine: build the minimum that correctly solves the task, via the minimality ladder.
- [lean-audit-procedure.md](lean-audit-procedure.md) — the repeatable phase-end bloat-scan procedure (and run log) that supplies evidence for the Lean Gate's deferred phases.

## Procedures

- [research-awareness-procedure.md](research-awareness-procedure.md) — the **Research & Awareness Knowledge** procedure (Adopted): the capture→summarize→stage-map→score→review→classify→evidence→store flow + the level model (Noted/Aware/Planned/Adopted/Rejected/Archived) + **"Awareness ≠ Adoption"**, mapped onto existing machinery (`docs/research/` + the deep-research workflow + the Stage-Gate #263 + the Lean Gate #253 + ADR/DEC/rrr); forks nothing (`DEC-RESEARCH-AWARENESS-001`).

## Historical records (frozen — not canonical)

- [Progress_Log.md](Progress_Log.md) — **FROZEN, do not append.** A 2026-06/07 changelog kept under the legacy `/opt/bizera-smartthink` governance model, which **bstSA never adopted**. Preserved for its history (and for a Rule-13a sidecar that cites it); the canonical record is `memory.md` (`rrr`) + the issue trail + these decisions + `CHANGELOG.md` (`DEC-PROGRESS-LOG-001`).

## ARCHI stage-gate

- [../../.claude/ARCHITECT.md](../../.claude/ARCHITECT.md) — the Architect role prompt: plan-not-build, post a plan, run the readiness gate, and wait for human approval before work proceeds.

## Stage standards

The bstSA stage standards record each stage's bar and method. **Stages 1–15 are recorded — the bstSA `DEC-STAGE` lifecycle is complete** (Foundation → Product → Requirements → Architecture → Data → API → UI → Auth → Core Features → Testing → Integration → Deployment → Production → Monitoring → Continuous Improvement).

- [stage-1-foundation-readiness.md](stage-1-foundation-readiness.md) — Stage 1: Foundation & Repository Readiness; the foundation bar and portable kit (`DEC-STAGE-001`).
- [stage-2-product-scope.md](stage-2-product-scope.md) — Stage 2: Product Scope & Module Definition; scopes the product without building it (`DEC-STAGE-002`).
- [stage-3-requirement-mapping.md](stage-3-requirement-mapping.md) — Stage 3: Requirement & User Story Mapping; records the requirement method and format (`DEC-STAGE-003`).
- [stage-4-system-architecture.md](stage-4-system-architecture.md) — Stage 4: System Architecture Design; records the architecture bstSA already has, ADR-native (`DEC-STAGE-004`).
- [stage-5-data-model.md](stage-5-data-model.md) — Stage 5: Database & Data Model; records the data model (no database — git + files + memory) (`DEC-STAGE-005`).
- [stage-6-api-backend.md](stage-6-api-backend.md) — Stage 6: API & Backend Structure; maps the backend and records the API standard (no REST API) (`DEC-STAGE-006`).
- [stage-7-ui-ux-frontend.md](stage-7-ui-ux-frontend.md) — Stage 7: UI/UX & Frontend; maps the real interface (CLI + maw-drive + status board + tmux + GitHub) and records the web-UI standard (no web UI) (`DEC-STAGE-007`).
- [stage-8-auth-permission.md](stage-8-auth-permission.md) — Stage 8: Authentication & Permission; maps the real auth (GitHub-App identity + L0 fence + human +1/merge + audit hash-chain) and records the auth/RBAC standard (no app-user auth) (`DEC-STAGE-008`).
- [stage-9-core-feature-development.md](stage-9-core-feature-development.md) — Stage 9: Core Feature Development (record-and-defer); maps the already-built core (the MAW OS + the bst-coffee product, 603 tests) and records the feature-build standard; the 12-module app stays deferred (`DEC-STAGE-009`).
- [stage-10-testing-qa.md](stage-10-testing-qa.md) — Stage 10: Testing & QA (record-and-defer); maps the live QA (pytest + CI gates + scope guards + L0 enforcement tests + REV + rrr) and records the testing/QA standard; app test suites stay deferred (`DEC-STAGE-010`).
- [stage-11-integration-automation.md](stage-11-integration-automation.md) — Stage 11: Integration & Automation (record-and-defer); maps the live engine (GitHub-native integration + the human-gated drive() automation + the MAW mailbox + the sink hash-chain + the token cron) and records the integration/automation standard; app connectors stay deferred (`DEC-STAGE-011`).
- [stage-12-deployment-preparation.md](stage-12-deployment-preparation.md) — Stage 12: Deployment Preparation (record-and-defer); maps the live release/deploy (release.yml tag→private GitHub Release of a wheel + SemVer + CHANGELOG + uvx/pip install + CI + rollback) and records the deployment standard; hosted-app infra stays FUTURE/N-A, no v0.12.0 tag (`DEC-STAGE-012`).
- [stage-13-production-launch.md](stage-13-production-launch.md) — Stage 13: Production Launch (record-and-defer); maps the live fenced production (the loop under BST_L0_ENFORCE=1 + signed manifests + self-refreshing tokens + the sink hash-chain + the shipped pilots + v0.35.0 released; go-live = +1/merge, rollback = git revert+re-tag, watch = RuntimeMonitor + REV) and records the launch standard; hosted-app launch stays FUTURE/N-A, no v0.13.0 tag (`DEC-STAGE-013`).
- [stage-14-monitoring-support.md](stage-14-monitoring-support.md) — Stage 14: Monitoring & Support (record-and-defer); maps the live ops (RuntimeMonitor + sink hash-chain + status.py board + L0 halt + GitHub-issue intake + CI/scope-guard health + the cron/TTL jobs + rrr + the Pattern Bridge) and records the monitoring/support standard; hosted-app ops stays FUTURE/N-A, no v0.14.0 tag (`DEC-STAGE-014`).
- [stage-15-continuous-improvement.md](stage-15-continuous-improvement.md) — Stage 15: Continuous Improvement (record-and-defer); maps the live CI loop (rrr retro + STM→KI promotion + the issue/roadmap backlog + the Pattern Bridge + the Lean Gate #253 + the Stage-Gate #263 + ADR/DEC + CHANGELOG + agent/skill evolution + memory/#207) and records the improvement standard; improvement tooling stays FUTURE/N-A, no v0.15.0 tag — **completes the 1–15 lifecycle** (`DEC-STAGE-015`).

### Optional extensions (beyond the core 1–15)

Stages 16–20 are **optional extensions**, **not** lifecycle stages. Their entry-triggers are unmet for
bstSA (single-project, internal tooling), so each carries the stage-gate verdict **DEFER ENTRY** — the
standards are recorded as a portable kit; the stages are **not entered**. Each is gated behind the
prior (17 behind 16; 18 behind 16/17; 19 behind 16/17/18; 20 behind 16–19). Stage 16 has its own doc;
Stage 17+ collect in one stage-agnostic doc (future optional stages **append without renaming**).

- [stage-16-institutionalization-scaling.md](stage-16-institutionalization-scaling.md) — Stage 16: Institutionalization & Ecosystem Scaling (**OPTIONAL EXTENSION — DEFERRED, not entered**); records the enterprise-rollout / multi-project-governance / portfolio / agent-&-automation-maturity / bstAH-activation-review standard and maps bstSA reality (single-project; triggers unmet). bstAH stays Option A; future items map to existing markers (`DEC-STAGE-002` + roadmap; `DEC-STAGE-005` + #207 + `ADR-0002`); no scaling infra, no v0.16.0 tag (`DEC-STAGE-016`).
- [optional-extensions-beyond-stage-15.md](optional-extensions-beyond-stage-15.md) — Stages 17–20 (batched, **OPTIONAL EXTENSIONS — DEFERRED, not entered**): **17** Enterprise Assurance & Governance Certification (records the L1–L5 assurance ladder + control domains; bstSA already ~L2 "Internal Audit Ready" at project scope via existing controls, enterprise + L4/L5 external cert deferred, **no external-cert claim**); **18** External Ecosystem & Partner Interoperability (records the partner access-tier + partner-API/OAuth/cert standard; bstSA has no partner API surface — `DEC-STAGE-006`); **19** Commercialization, Licensing & Platform Business Model (records the commercial options A–F + packaging/licensing/pricing; bstSA is internal tooling Option A — the BizEra ERP study in `docs/research/` is a separate track); **20** Strategic Portfolio Governance & Investment Control (records the executive portfolio dashboard / investment-scoring / capital-allocation / roadmap-governance standard; bstSA has no portfolio/board/capital — its intent is already met in miniature by the roadmap + the Lean Gate #253 + the Stage-Gate #263; executive/capital layer deferred). No infra; no v0.17–v0.20 tags (`DEC-STAGE-017-019`, `DEC-STAGE-020`).

## Decisions (DEC records)

Accepted decision records backing the regulation and stage standards.

- [decisions/DEC-DEV-GLOSSARY-001-adopt-dev-glossary-as-bstsa-regulation.md](decisions/DEC-DEV-GLOSSARY-001-adopt-dev-glossary-as-bstsa-regulation.md) — adopt DEV Glossary v1.0 as a bstSA development governance regulation.
- [decisions/DEC-PROGRESS-LOG-001-freeze-legacy-progress-log.md](decisions/DEC-PROGRESS-LOG-001-freeze-legacy-progress-log.md) — freeze the legacy `Progress_Log.md` and decline the legacy logging rule (preserve, do not adopt); track the two `docs/research/` origin records, which are **live, not historical**.
- [decisions/DEC-RESEARCH-AWARENESS-001.md](decisions/DEC-RESEARCH-AWARENESS-001.md) — adopt the Research & Awareness Knowledge procedure (lean; map-don't-fork; "Awareness ≠ Adoption").
- [decisions/DEC-STAGE-001-stage-1-foundation-readiness.md](decisions/DEC-STAGE-001-stage-1-foundation-readiness.md) — accept the Stage 1 Foundation & Repository Readiness standard.
- [decisions/DEC-STAGE-002-product-scope.md](decisions/DEC-STAGE-002-product-scope.md) — accept the Stage 2 Product Scope & Module Definition.
- [decisions/DEC-STAGE-003-requirement-mapping.md](decisions/DEC-STAGE-003-requirement-mapping.md) — accept the Stage 3 Requirement & User Story Mapping.
- [decisions/DEC-STAGE-004-system-architecture.md](decisions/DEC-STAGE-004-system-architecture.md) — accept the Stage 4 System Architecture Design.
- [decisions/DEC-STAGE-005-data-model.md](decisions/DEC-STAGE-005-data-model.md) — accept the Stage 5 Database & Data Model.
- [decisions/DEC-STAGE-006-api-backend.md](decisions/DEC-STAGE-006-api-backend.md) — accept the Stage 6 API & Backend Structure.
- [decisions/DEC-STAGE-007-ui-ux-frontend.md](decisions/DEC-STAGE-007-ui-ux-frontend.md) — accept the Stage 7 UI/UX & Frontend standard.
- [decisions/DEC-STAGE-008-auth-permission.md](decisions/DEC-STAGE-008-auth-permission.md) — accept the Stage 8 Authentication & Permission standard.
- [decisions/DEC-STAGE-009-core-feature-development.md](decisions/DEC-STAGE-009-core-feature-development.md) — accept the Stage 9 Core Feature Development (record-and-defer) standard.
- [decisions/DEC-STAGE-010-testing-qa.md](decisions/DEC-STAGE-010-testing-qa.md) — accept the Stage 10 Testing & QA (record-and-defer) standard.
- [decisions/DEC-STAGE-011-integration-automation.md](decisions/DEC-STAGE-011-integration-automation.md) — accept the Stage 11 Integration & Automation (record-and-defer) standard.
- [decisions/DEC-STAGE-012-deployment-preparation.md](decisions/DEC-STAGE-012-deployment-preparation.md) — accept the Stage 12 Deployment Preparation (record-and-defer) standard.
- [decisions/DEC-STAGE-013-production-launch.md](decisions/DEC-STAGE-013-production-launch.md) — accept the Stage 13 Production Launch (record-and-defer) standard.
- [decisions/DEC-STAGE-014-monitoring-support.md](decisions/DEC-STAGE-014-monitoring-support.md) — accept the Stage 14 Monitoring & Support (record-and-defer) standard.
- [decisions/DEC-STAGE-015-continuous-improvement.md](decisions/DEC-STAGE-015-continuous-improvement.md) — accept the Stage 15 Continuous Improvement (record-and-defer) standard — completes the 1–15 lifecycle.
- [decisions/DEC-STAGE-016-institutionalization-scaling.md](decisions/DEC-STAGE-016-institutionalization-scaling.md) — accept the Stage 16 Institutionalization & Ecosystem Scaling standard as an **optional extension** with verdict **DEFER ENTRY** (recorded, not entered).
- [decisions/DEC-STAGE-017-019-optional-extensions.md](decisions/DEC-STAGE-017-019-optional-extensions.md) — accept the batched Stages 17–19 (Enterprise Assurance; External Ecosystem & Partner Interop; Commercialization & Licensing) as **optional extensions** with verdict **DEFER ENTRY** (recorded, none entered).
- [decisions/DEC-STAGE-020-strategic-portfolio-governance.md](decisions/DEC-STAGE-020-strategic-portfolio-governance.md) — accept the Stage 20 Strategic Portfolio Governance & Investment Control standard as an **optional extension** with verdict **DEFER ENTRY** (recorded, not entered).
