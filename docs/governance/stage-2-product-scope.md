# Stage 2 — Product Scope & Module Definition (bstSA)

> **Status: Product Scope Defined.** Decision: `DEC-STAGE-002`. Stage 1 = Foundation Ready
> (`DEC-STAGE-001`). This is a **definition** stage — it scopes the product; it does **not**
> build it. The headline finding: **bstSA's product is the MAW OS, and ~11 of the 12 proposed
> "modules" already exist** as git/GitHub-native flows + doctrine + the fenced loop. So the
> Stage-2 MVP is "name what exists + the genuinely-new gaps," **not** "build a 12-module app"
> (that would be the over-engineering the Lean Gate prevents).

## 1. Positioning

> bstSA is a **Multi-Agent Workflow OS** that helps business, product, architecture, dev, QA,
> docs, and AI-agent roles plan → execute → review → document → improve software projects
> through staged workflows, role-separated agents, evidence records, decision logs, and
> anti-over-engineering controls.

Form factor today: **git/GitHub-native + doctrine + a fenced 3-agent loop + a Python CLI/lib** —
**not** a web application. That is a deliberate scope choice, not a gap.

## 2. User groups (roles, not new seats)

Business Owner · Product Owner · System Architect (**ARCHI**) · Developer (**ENGIN**) ·
QA/Tester (**= the Reviewer gate + CI**) · Docs (**= a duty of all**) · Reviewer (**REV**) ·
Project Manager (**= the operator/coach**) · Executive/Stakeholder. The *agent* seats stay
**three** (ARCHI/ENGIN/REV) + Watcher — Hard Rule "no new agents."

## 3. Module map — reconciled to bstSA reality (the value-add)

| Proposed module | Already realized in bstSA as | Status |
|---|---|---|
| Project Workspace | the repo + per-agent **git worktrees** (`agents/1-3`) | ✅ git-native (no app UI) |
| Stage Management | **ARCHI Stage-Gate (0–7)** + **DEV Glossary stages (1–14)** | ✅ doctrine |
| Requirement Management | **GitHub issues** + the ARCHI plan (acceptance criteria) | ✅ issue-native |
| Architecture Center | `docs/adr/` + `.claude/ARCHITECT.md` + the Stage-Gate | ✅ docs |
| Development Task Board | **GitHub issues/PRs** + the loop + `drive()` | ✅ GitHub-native |
| Agent Control Center | `.claude/` prompts + **L0 fence** + manifests + `drive()` | ✅ loop+fence |
| Documentation Hub | `docs/` + `knowledge/playbooks/` + the DEV Glossary | ✅ |
| Evidence & Decision Log | `docs/adr/` + `docs/governance/decisions/` + `rrr` + **L0 sink_server** | ✅ |
| Review & QA Center | **REV** + CI gate (ruff/mypy/pytest) + scope guards | ✅ |
| Release & Change Log | `CHANGELOG.md` + `release.yml` + tags | ✅ |
| Risk & Over-Engineering Check | the **Lean Gate** (`BST-SA_MINIMALITY_POLICY.md`) | ✅ doctrine |
| Dashboard & KPI | the watcher / `maw/status.py` (read-only board) | ⚠️ partial — the one real gap |

**Conclusion:** 11/12 exist. The only genuinely-thin area is a richer **status/KPI surface**
(`status.py` is a start). Building a separate 12-module application would *duplicate* the OS.

## 4. MVP boundary

**MVP = the MAW OS as it exists** — the eleven mechanisms above, used through git/GitHub + the
fenced loop + the CLI. The MVP is *operational*, not a new app. The only candidate net-new
MVP work is incremental: a slightly richer **status/KPI** view, **if** a real need shows
(trigger-gated). Everything else is "name and use what's built."

## 5. Non-MVP / future (define, do not build)

Full GitHub-sync app · full CI/CD product · multi-tenant SaaS billing · advanced AI memory ·
**Second Brain** · complex permission matrix · real-time collaboration · custom workflow
builder · advanced analytics · plugin/marketplace · **any web/UI application layer**.

> **Second Brain = future intelligence layer, defined not built.** In bstSA it maps to the
> existing memory (`memory.md` + `INDEX.md`) plus the roadmapped Lifecycle-Aware Memory
> (#207) and the Context Compression Gateway (`ADR-0002`) — both trigger-gated, correctly
> unbuilt.

## 6. Conceptual data objects (concepts, not DB tables — Stage 5 owns schema)

Project · Workspace · User · Role · Agent · Stage · Requirement · Module · Feature · Task ·
Prompt · Evidence · Decision · Review · Risk · Release · Retrospective · Document · Approval.
Most already have a **git/GitHub-native** realization: Issue ≈ Requirement/Task, PR ≈
Change, ADR/`DEC-*` ≈ Decision, `rrr` ≈ Retrospective/Evidence, the `+1`/merge ≈ Approval,
`CHANGELOG`/tag ≈ Release, `.claude/*` ≈ Agent/Prompt/Role.

## 7. Stage 2 must NOT do

No UI screens, no backend/API, no DB schema, no SaaS billing, no advanced automation, no
permission-matrix over-design, **no building the 12-module application**, and — explicitly —
**don't treat bstSA as a full ERP/PM SaaS**. Stage 2 defines; later stages (only if triggered)
build.

## 8. Folder reconciliation (reuse bstSA homes; do not fork)

The template proposes `docs/02_product/` (9 files) + top-level `evidence/decisions/`. As in
Stage 1, **reject** the numbered taxonomy and the top-level `evidence/` (collides with the L0
sink_server). This scope lives in **one** doc here (`docs/governance/stage-2-product-scope.md`);
the decision is `docs/governance/decisions/DEC-STAGE-002-…` (the bstSA `DEC-STAGE` series;
the template's "DEC-005" is external numbering).

## 9. Status & next

- **Stage 2: Product Scope Defined** — bstSA = the MAW OS; MVP = the existing mechanisms;
  app/UI/SaaS/Second Brain = deferred future.
- **Next:** Stage 3 — Requirement & User Story Mapping (DEV Glossary Stage 2/3). Note bstSA
  already does requirements **GitHub-issue-native**; Stage 3 should formalize that, not replace it.
