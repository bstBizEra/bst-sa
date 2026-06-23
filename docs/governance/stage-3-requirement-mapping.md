# Stage 3 — Requirement & User Story Mapping (bstSA)

> **Status: Requirement Method Defined.** Decision: `DEC-STAGE-003`. Follows Stage 1
> (`DEC-STAGE-001`) and Stage 2 (`DEC-STAGE-002`). This records the Stage-3 **method and
> format**; it deliberately does **not** generate a filled-in requirements catalog. Stage 2
> established bstSA's product is the **MAW OS, already built** (11/12 modules exist) with the
> 12-module app **deferred** — so writing forward BR/FR/US/AC + a traceability matrix for it
> would be requirements-theater (acceptance criteria for shipped or un-chosen software). The
> Lean Gate + this spec's own §10 forbid that.

## 1. Definition

> Stage 3 turns approved product scope into **execution-ready requirements**: what the system
> must do, for whom, under what conditions, and how completion is validated — *before*
> architecture/DB/UI/API/coding. Maps to DEV Glossary Stage 2 (Product & Requirement).

## 2. bstSA reconciliation — requirements are **GitHub-issue-native** (the value-add)

bstSA already runs a lightweight, battle-tested requirement system. Don't bolt a parallel one on.

| Stage-3 concept | bstSA's existing realization |
|---|---|
| Business/Functional requirement | a **GitHub issue** (the "why" + "what" in the body) |
| Acceptance criteria | the **ARCHI plan** on the issue (tests-first; "green" defined before code) |
| User story / role | the issue's framing + the user-groups from Stage 2 |
| Priority (MVP/Phase2/Future) | issue triage + the DEV Glossary stage tag + Lean Gate "defer" calls |
| Requirement review/approval | ARCHI plan → human **+1** → REV verdict (the Loop) |
| **Traceability** | **issue ↔ PR ↔ `ADR`/`DEC-*` ↔ `rrr` ↔ `CHANGELOG`** — git-native links, not a separate matrix |
| Requirement change | a new issue/PR + `CHANGELOG` entry (extend-only) |

**So bstSA's "requirement baseline" is its issue tracker + the loop.** A standalone BR/FR/NFR
catalog + traceability spreadsheet is **not** created for the already-built OS.

## 3. Requirement format — adopt as a CONVENTION for *new* features / new repos

When a genuinely new feature is scoped (in bstSA or a repo bstSA builds), write it in the
issue using this format. IDs are optional sugar — the GitHub issue number is the real ID.

```md
BR  — business need + value + linked module + priority
FR  — "The system shall …" (specific, testable)
NFR — security · auditability · performance · maintainability · usability · agent-safety
US  — As a <role>, I want <action>, so that <outcome>.
AC  — Given <context>, When <action>, Then <result>.   (tests-first)
```

NFR categories worth keeping as defaults: **security, auditability, performance,
maintainability, usability, and agent-safety (AI output requires human review)** — these
already match bstSA's HARD INVARIANTS (Lean Gate) and the +1/merge gates.

## 4. The Stage-3 gate (when a real feature is being scoped)

Before a feature proceeds to build: business need clear · functional behavior specific ·
NFRs considered · user role identified · **acceptance criteria defined (tests-first)** ·
priority set (MVP/Phase-2/Future) · over-engineering checked (REV) · ARCHI-reviewed · human
+1. This *is* the existing Loop + Stage-Gate — Stage 3 just names the requirement-quality bar.

## 5. Stage 3 must NOT do

- ❌ **Reverse-engineer a requirements catalog for the already-built OS** (theater).
- ❌ Write requirements for the **deferred 12-module app** (DEC-STAGE-002 deferred it).
- ❌ DB schema, UI screens, backend/API, Second Brain, full CI/CD (later/deferred stages).
- ❌ Vague "nice-to-have" requirements; promoting every future idea to MVP (scope creep).
- ❌ Agents approving their own outputs (MAW separation).
- ❌ Start coding before the requirement passes review.

## 6. Folder reconciliation (reuse bstSA homes; do not fork)

Reject the template's `docs/03_requirements/` 10-file numbered tree and top-level
`evidence/decisions/` (fork / L0 sink_server collision). This standard lives here; the
decision is `docs/governance/decisions/DEC-STAGE-003-…` (the bstSA `DEC-STAGE` series; the
template's "DEC-006" is external numbering). **No `v0.3.0-requirement-baseline` tag** — bstSA
is at v0.35.0; that tag is a fresh-repo artifact and would mislead.

## 7. Status & next

- **Stage 3: Requirement Method Defined** — bstSA's requirement baseline is issue-native + the
  Loop; the BR/FR/US/AC format is the convention for new features and new repos (the portable kit).
- **Next:** Stage 4 — System Architecture Design (DEV Glossary Stage 7). Note bstSA's
  architecture is **ADR-native** (`docs/adr/`) — Stage 4 should formalize that, not replace it.
