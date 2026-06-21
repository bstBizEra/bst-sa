# bstSA DEV Glossary Regulation (v1.0)

> **Status:** Active regulation (adopted 2026-06-21 — `DEC-DEV-GLOSSARY-001`).
> **Knowledge:** the controlled vocabulary lives in [`glossary-source-v1.0.md`](glossary-source-v1.0.md).
> **Readiness:** the binding gate lives in [`stage-readiness-checklist.md`](stage-readiness-checklist.md).

DEV Glossary v1.0 is bstSA's **official controlled vocabulary** (knowledge) and a
**binding plan-time scope/stage gate** (readiness). It governs **two scopes**:

1. **bstSA's own work** — every task inside this repo.
2. **Every NEW repo/project bstSA builds** — this glossary is a **portable governance
   kit**: bstSA carries it (and the readiness checklist) into each new project it
   bootstraps, as the Stage-1 Foundation bar, the shared vocabulary, and the
   stage-by-stage scope guide (see §10).

This regulation is doctrine, **not code** — it rides on the surfaces bstSA already has
(AGENTS.md, the ARCHI Stage-Gate, `rrr`, ADR/decision records). No new tool, service,
database, or retrieval engine (that would be the over-engineering this gate exists to
prevent — see Lean Gate `docs/governance/BST-SA_MINIMALITY_POLICY.md`).

## 1. The binding rule

> **No project may proceed to the next implementation stage unless the relevant DEV
> Glossary stage's terms, scope definition, out-of-scope items, deliverables, risks, and
> acceptance criteria have been reviewed and mapped.**

Enforced at the two surfaces that already run:
- **Plan time — ARCHI** declares the task's glossary stage(s) and maps them (`.claude/ARCHITECT.md` Stage-Gate).
- **Review time — REVIEWER** rejects if a stage was skipped, a later-stage concept was pulled in early, or the mapping is missing.

## 2. Two axes — do not conflate them

| Axis | What it answers | Where defined | Values |
|---|---|---|---|
| **Glossary stage (this regulation)** | *What kind of work / scope* is this? | `glossary-source-v1.0.md` | Stages **1–14** |
| **Maturity gate (existing)** | *Is building it now justified?* | `.claude/ARCHITECT.md` | Stages **0–7** + Continue/Defer/Monitor/Reject |

A task **declares its glossary stage(s)** (scope axis) **and** passes the maturity gate
(is it justified now?). Pulling in a *later* glossary stage's terms/deliverables is a
scope signal that usually means **Defer** on the maturity axis.

## 3. Stage applicability (Control A)

| Glossary stage | Applies |
|---|---|
| 1 Foundation · 2 Product & Requirement · 8 DevOps/CI-CD · 9 Testing & QA | **Universal** — every project |
| 3 UI/UX · 4 Backend & API · 5 Database · 6 Security · 7 Architecture/Infra · 10 Operations | **When that surface exists** |
| 11 SaaS/Multi-Tenant · 12 Payment/Finance · 13 AI/RAG/Agent · 14 Integration | **Conditional** — only for that project type |

Invoking a **conditional** stage on a project that isn't that type is itself an
over-engineering flag.

## 4. Regulation-level vs awareness-level terms (Q4)

- **Regulation-level (blocking):** a term tied to a **HARD INVARIANT** — auth/security,
  money/financial correctness, data-loss/rollback, audit/provenance, a required
  deliverable, or an acceptance gate. Misusing or skipping it **blocks stage progress**.
  (Reuses the Minimality Policy's HARD INVARIANTS.)
- **Awareness-level (advisory):** descriptive/conceptual terms that improve shared
  language; misuse is a nudge in review, not a block.

The reviewer applies this criterion per term; the glossary is not pre-annotated (that
would be premature — annotate on first real need).

## 5. Scope-boundary decisions (Control C)

When work belongs to a future glossary stage, ARCHI/REVIEWER tag it exactly one of:
**allow now · defer to its stage (file an issue) · drop from MVP · convert to roadmap ·
require approval before proceeding.** Default when unsure = **defer**.

## 6. How agents reference the glossary

- **ARCHI (plan):** name the stage(s); map terms/scope/out-of-scope/deliverables/risks/acceptance.
- **DEV (build):** use only the current stage's vocabulary; a need for a later-stage term = STOP, raise it.
- **QA:** turn the stage's terms into validation checkpoints; block stage closure if acceptance criteria are missing.
- **REVIEWER:** detect scope creep, skipped stages, premature concepts, and over-engineering — **including over-engineering of this regulation itself.**
- **DOCS:** every project doc uses the controlled vocabulary; this regulation + glossary are maintained extend-only.

## 7. Change control

The glossary is **extend-only and PR-gated**. Add or alter a term only via PR; never
silently redefine. A new bump of the source (v1.1, …) lands as a new
`glossary-source-vX.Y.md` with a decision record noting what changed and why. Agents
**reference** terms; they do not redefine them.

## 8. Onboarding by role (read your row first)

| Role | Start at stages |
|---|---|
| Business / Product / Stakeholder | 1, 2, 11, 12 |
| BA | 2, 5, 9 |
| Developer | 1, 3–8 |
| QA | 9 (+ acceptance terms in 2) |
| DevOps / SRE | 8, 10, 7 |
| AI Agent | 13 (bstSA is itself a Stage-13 system) |

## 9. Evidence (Control E)

Every glossary-bound decision is logged in `docs/governance/decisions/` (this
regulation = `DEC-DEV-GLOSSARY-001`). Each `rrr` records the task's **glossary stage(s)**
and any **scope deferred** (see AGENTS.md §Memory).

## 10. Using the glossary to build a NEW repo (the portable guide)

bstSA is the **factory**; this glossary is the **kit it carries into every new repo it
builds** (BizEra ERP, future verticals, client projects). When bstSA bootstraps a new
project, ARCHI runs this 5-step kit — *before* any feature code:

1. **Classify the project type** → select the applicable glossary stages: the
   **universal** ones (1 Foundation, 2 Product & Requirement, 8 DevOps, 9 Testing) +
   the surface/conditional ones it actually needs (e.g. a SaaS billing app pulls in
   3,4,5,6,7,10,11,12; a CLI tool may need only 1,2,8,9). Invoking a conditional stage
   the project doesn't need is the first over-engineering flag.
2. **Order the stages** using the source's *Recommended Stage Order for Team Learning*
   (1→14) — understand the system before the screens before the API before the DB, etc.
3. **Seed the new repo** with the **portable two**: copy
   [`glossary-source-v1.0.md`](glossary-source-v1.0.md) (the vocabulary) and
   [`stage-readiness-checklist.md`](stage-readiness-checklist.md) (the gate) into the
   new repo's `docs/governance/dev-glossary/`. Reference this regulation by link —
   **don't** copy bstSA's whole governance apparatus (that would be over-engineering a
   fresh repo; carry vocabulary + gate, grow the rest on need).
4. **Write the new repo's project stage-plan** — a one-pager: which stages apply, in
   what order, owner per stage, and the Stage-1 Foundation readiness bar (reuse the
   prior "Foundation & Repository Readiness" assessment standard).
5. **Gate every stage** with §1's binding rule: no stage advances until its terms,
   scope, out-of-scope, deliverables, risks, and acceptance criteria are mapped.

This makes the glossary bstSA's reusable **tool & guide** — the shared language and
scope discipline travel with every project bstSA spins up, so each new repo starts
aligned instead of re-inventing vocabulary and re-learning scope control.
