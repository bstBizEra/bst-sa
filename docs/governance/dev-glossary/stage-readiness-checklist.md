# DEV Glossary Stage-Readiness Checklist (the binding gate)

> Run by **ARCHI at plan time** and **REVIEWER at review time**. Any **NO** holds the
> project at its current stage (per `regulation.md` §1). Companion to
> [`glossary-source-v1.0.md`](glossary-source-v1.0.md) and [`regulation.md`](regulation.md).

## A. Stage-gate questions (must all be YES to advance)

1. Are we using the **correct DEV Glossary stage(s)** for the current work?
2. Are we using the **correct vocabulary and definitions** (from the source of truth)?
3. Is this work **required now**, or does it belong to a **future stage**?
4. Has the **business scope** been clearly defined?
5. Are **out-of-scope** items documented?
6. Are **acceptance criteria** defined?
7. Is the architecture decision **supported by glossary terms** (not invented vocabulary)?
8. Are **security, QA, DevOps, operations** terms considered at the **correct time** (not too early, not skipped)?
9. Is **evidence** recorded (decision record + rrr stage note)?
10. Has **REVIEWER checked for over-engineering** (incl. premature later-stage concepts)?

## B. Per-stage readiness card (fill before entering a stage — Control B)

For each applicable glossary stage, confirm:

- [ ] **Relevant terms** — the stage's terms this task touches (named from the source).
- [ ] **In scope now** — what we build at this stage.
- [ ] **Out of scope** — what we explicitly defer (and to which later stage).
- [ ] **Required documents** — what must exist (e.g. Stage 2 → user stories + acceptance; Stage 5 → ERD/schema; Stage 6 → threat/permission model).
- [ ] **Owner / responsible agent** — who.
- [ ] **Acceptance criteria** — how "done" is proven.
- [ ] **Evidence required** — what gets logged (tests, decision record, rrr).

## C. Scope-boundary call (Control C)

Any work that belongs to a *future* stage is tagged exactly one of:
`allow now` · `defer to its stage (file issue)` · `drop from MVP` · `roadmap` · `require approval`.
**Default when unsure: defer.**

## D. QA checkpoints by stage (apply only to applicable stages)

| Stage | QA must confirm |
|---|---|
| 2 Product & Requirement | acceptance criteria + out-of-scope exist before any build |
| 4 Backend & API | endpoints, status codes, idempotency/rate-limit where money/writes are involved |
| 5 Database | migration + rollback path; constraints; backup/retention named |
| 6 Security | authn/authz, least-privilege, secret handling, audit trail (regulation-level — blocking) |
| 8 DevOps | CI green; rollback plan; semantic version/tier correct |
| 9 Testing & QA | unit/integration + the test types the stage demands (regression/load/security/UAT) present |
| 10 Operations | logs/metrics/alerts + runbook before production launch |
| 11/12/13/14 | invoked **only** if the project is that type; if invoked, the stage's controls present |

## E. Over-engineering smells (REVIEWER blocks on these)

- A **conditional** stage (11/12/13/14) invoked on a project that isn't that type.
- Later-stage terms/deliverables appearing before their stage.
- New vocabulary invented when a glossary term exists.
- Building a tool/structure where a doc/checklist/manual step would do (Lean Gate).
- This regulation itself growing beyond docs+doctrine without a proven, repeated need.
