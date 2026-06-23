# Stage 15 — Continuous Improvement (bstSA)

> **Status: RECORD-AND-DEFER — Continuous-Improvement Loop Already Exists and Runs; This COMPLETES the
> 1–15 Lifecycle.** Decision: `DEC-STAGE-015`. Follows Stage 1 (`DEC-STAGE-001`) … Stage 14
> (`DEC-STAGE-014`). Draws on DEV Glossary **Stage 10** (Postmortem / Root Cause Analysis) + **Stage 2**
> (Roadmap / Backlog) + **Stage 13** (Memory / Lifecycle) + the bstSA-native improvement doctrine. The
> headline finding: **bstSA's continuous-improvement loop already exists and runs.** It is the **`rrr`
> retro discipline** (retrospectives + lessons learned), the **STM→KI promotion criteria** (the
> `rrr → memory.md → AGENTS.md` rule-promotion gate — same lesson earned 2+ times, ISSUE-021), the
> **roadmap + GitHub issues** (the improvement backlog w/ priority/labels), the **Pattern Bridge**
> (error-signature → recurrence-trigger; production learning → prevention), the **Lean Gate (#253)**
> (the scope-creep / over-engineering guard preventing "everything goes to coding"), the **Stage-Gate
> (#263) + the DEV Glossary stages** (stage-re-entry logic), the **ADR / DEC series** (improvement
> decision records), the **`CHANGELOG`** (system history), the **`.claude/` prompts +
> `knowledge/playbooks/`** (agent/skill evolution via PR — e.g. the rrr-promoted "agent-worktree
> git/gh only under owner" + `fenced-pane-operations.md`), and the **memory + #207 Lifecycle-Aware
> Memory** as bstAH knowledge-readiness (trigger-gated). This records the continuous-improvement
> **standard** (the retro / postmortem / intake / prioritization / stage-re-entry / agent-skill-
> evolution method, the portable kit) and **maps bstSA's real CI loop**. It deliberately does **not**
> build an improvement-backlog app/ticketing tool, an agent-performance-metrics dashboard, or activate
> full bstAH/RAG/vector memory — those are deferred (`DEC-STAGE-002` / `DEC-STAGE-005` /
> `DEC-STAGE-009`).

## 1. Definition

> Stage 15 / Continuous Improvement is the **meta-loop that makes the system better over time** —
> **retrospectives + postmortems** feed **lessons**, lessons get **promoted** into durable rules /
> playbooks, an **improvement backlog** is **prioritized** and re-entered into the lifecycle at the
> right stage, and the **agents / skills themselves evolve** — *always* gated against scope-creep so
> improvement doesn't become endless rebuild. For a maturing system it produces a retro cadence + a
> promotion gate + a prioritized backlog; for a system whose **improvement loop already runs** it
> **records the method** and **maps the live loop**, adding machinery only on a real, gated need.

## 2. bstSA reconciliation — improvement is **rrr → promotion → backlog → stage-re-entry → agent evolution**, already running (the value-add)

bstSA is **not** pre-improvement; it **improves itself every cycle** through an explicit, gated loop.
Its "continuous improvement" is **live** — a retro-and-promotion discipline, not a metrics dashboard.

| Stage-15 / CI concept | bstSA's existing realization |
|---|---|
| **Retrospective / lessons learned** | the **`rrr` retro discipline** — retrospectives + lessons captured in `memory.md` (run as a coach stage) after work lands |
| **Postmortem / RCA** | **`rrr` + logged incidents** (#139 fail-open, security #136) + the **Pattern Bridge** (error-signature → recurrence-trigger: production learning → a prevention guard) |
| **Lesson promotion (STM→KI)** | the **rule-promotion criteria** (ISSUE-021): a `memory.md` soft-rule **graduates to an `AGENTS.md` hard rule** only when *earned* (the same lesson applied/recurring 2+ times) — `rrr → memory.md → AGENTS.md` |
| **Improvement backlog** | the **roadmap + GitHub issues** — improvements enter as issues with **priority / labels**, triaged into the same plan → +1 → build → review loop |
| **Prioritization** | **Lean Gate (#253)** — the scope-creep / over-engineering guard: build the **minimum** that solves the task; **defer** later-stage ideas (prevents "everything goes to coding") |
| **Stage-re-entry logic** | the **Stage-Gate (#263) + the DEV Glossary stages** — an improvement re-enters the lifecycle at its **correct stage** (a NO holds the stage), not wherever it's convenient |
| **Improvement decision records** | the **ADR / `DEC-STAGE` series** — every standing improvement is an auditable decision record (this `DEC-STAGE-015` included) |
| **System history** | **`CHANGELOG.md`** — the human-readable trail of what changed and why |
| **Agent / skill evolution** | the **`.claude/` prompts + `knowledge/playbooks/`** evolve **via PR** — e.g. the rrr-promoted "agent-worktree git/gh only under owner" rule + `fenced-pane-operations.md` / `self-driving-loop-operations.md` |
| **Knowledge readiness (future)** | the **memory metadata schema (ADR-0001) + #207 Lifecycle-Aware Memory** — Phase 1 today; the bstAH knowledge engine is **trigger-gated** (Phase 2) |

**So bstSA's "continuous improvement" is the rrr retro → the STM→KI promotion gate → the
issue/roadmap backlog → Lean-Gate prioritization → Stage-Gate re-entry → agent/skill evolution via PR,
recorded in ADR/DEC + the CHANGELOG.** An improvement-backlog app, an agent-metrics dashboard, and a
full RAG/vector memory are **not** created for it.

## 3. The continuous-improvement standard (conventions for a maturing system — and the portable kit)

When a system needs a durable improvement loop (in bstSA or a repo bstSA bootstraps), run it to these
conventions — bstSA already does, and a bootstrapped repo inherits them:

- **Retro cadence:** a **retrospective** after each unit of work (what worked / what didn't / the
  lesson); a **blameless postmortem + RCA** for incidents — both **written down**, not verbal.
- **Promotion gate (HARD INVARIANT):** a lesson becomes a **durable rule** only when **earned by
  evidence** (recurrence / repeated clean application) — `transient note → soft-rule → hard rule`;
  no gut-feel promotion, no rule-doc churn.
- **Recurrence prevention:** every fixed incident yields a **guard** (test / check / rule) so the
  **class** cannot silently recur (the Pattern Bridge).
- **Backlog + prioritization:** improvements are **tracked** (issues) with **priority / labels**;
  prioritized against value, **not** auto-promoted to build — a **Lean Gate** rejects scope-creep and
  premature later-stage work.
- **Stage-re-entry:** an improvement **re-enters at its correct lifecycle stage** (requirement →
  design → build → test …), gated; it does not skip the gate because it's "just an improvement".
- **Decision records + history:** standing changes get an **ADR / decision record**; user-facing
  changes get a **CHANGELOG** entry.
- **Agent/skill evolution:** the system's **own prompts / playbooks / rules evolve via reviewed PRs**,
  under the same gates as code — the improver improves itself, safely.
- **Glossary vocabulary:** name work from the source (Postmortem / Root Cause Analysis / Roadmap /
  Backlog / Memory / Memory Lifecycle) — never invent vocabulary.

## 4. FUTURE / N-A — improvement tooling & knowledge engine (standard only; NOT built)

The improvement loop runs on **docs + discipline + the existing loop**; heavier tooling is **NOT**
built here — `DEC-STAGE-002` deferred the app, `DEC-STAGE-005` established no database, and
`DEC-STAGE-009` reaffirmed the deferral.

| Deferred / N-A surface | Status | Why not now |
|---|---|---|
| An **improvement-backlog app / ticketing tool** | **FUTURE / N-A** | the backlog is **GitHub issues + the roadmap** — a separate tool is redundant |
| An **agent-performance-metrics dashboard** | **FUTURE** | no metrics surface/SLO need yet; retro + the `status.py` board suffice |
| **Full bstAH / RAG / vector memory** activation | **FUTURE** (trigger-gated) | `ADR-0001` Phase 1 is in force; Phase 2 (the knowledge engine) needs the real trigger (#207) — no database (`DEC-STAGE-005`) |

Building any of these now — or activating the RAG/vector memory ahead of its trigger — would
manufacture improvement machinery for a phantom workload, contradict `DEC-STAGE-002/005/009` and the
**Lean Gate the CI loop itself enforces**, and is exactly the scope-creep this stage guards against.
The trigger is a **real, repeated need** (e.g. `ADR-0001`'s Phase-2 archive + workload signal), not
stage sequence.

## 5. The Stage-15 gate (when a NEW improvement / improvement-machinery is built)

Before improvement work proceeds: it addresses a **real, recurring signal** (a retro/postmortem
lesson — not a one-off whim) · a durable rule is **promotion-earned** (recurrence, not gut-feel) ·
it **re-enters at the correct stage** (Stage-Gate) · it passes the **Lean Gate** (minimum that solves
it; no premature tooling/RAG) · a fixed incident ships a **recurrence guard** · it is recorded
(**ADR/DEC + CHANGELOG + `rrr`**) · ARCHI-reviewed · human **+1**. This *is* the existing Loop —
Stage 15 just names the improvement bar, **and the Lean Gate is the meta-control that keeps
"continuous improvement" from becoming continuous rebuild**.

## 6. Stage 15 must NOT do

- ❌ **REJECT a `v0.15.0` tag** — **bstSA is at v0.35.0**; a `v0.15.0` tag is a fresh-repo artifact that
  would **regress / mislead** the version line. **NO-BUMP; no tag.**
- ❌ Build an **improvement-backlog app / ticketing tool** — the backlog is GitHub issues + the roadmap.
- ❌ Build an **agent-performance-metrics dashboard** with no metrics need.
- ❌ **Activate full bstAH / RAG / vector memory** ahead of its #207 Phase-2 trigger (no database;
  `DEC-STAGE-005`).
- ❌ Promote a lesson to a hard rule **without earned evidence**, or let an "improvement" **bypass the
  Lean Gate / Stage-Gate** (that *is* the scope-creep this stage exists to prevent).

## 7. Folder reconciliation (reuse bstSA homes; do not fork)

Reject the template's `docs/15_continuous_improvement/` numbered tree and any top-level `evidence/` /
`evidence/reviews/` tree (fork / L0 `sink_server` collision; improvement evidence is the **`rrr`
notes + `memory.md` + the ADR/DEC records + the `CHANGELOG` + the `knowledge/playbooks/` + GitHub
issues**). This Stage-15 standard lives here; improvement decisions stay `DEC-STAGE` / ADR-native
(`docs/adr/`); the decision is
`docs/governance/decisions/DEC-STAGE-015-continuous-improvement.md`. **No `v0.15.0` tag** (see §6) —
bstSA is at v0.35.0. **NO-BUMP docs.**

## 8. Status & next — the 1–15 lifecycle is COMPLETE

- **Stage 15: RECORD-AND-DEFER — the continuous-improvement loop already exists and runs.** The
  **`rrr` retro discipline**, the **STM→KI promotion criteria** (`rrr → memory.md → AGENTS.md`,
  ISSUE-021), the **roadmap + GitHub-issue backlog**, the **Pattern Bridge** (learning → prevention),
  the **Lean Gate (#253)** (scope-creep guard), the **Stage-Gate (#263) + the DEV Glossary** (stage-
  re-entry), the **ADR/DEC series** + the **`CHANGELOG`**, the **`.claude/` + `knowledge/playbooks/`**
  (agent/skill evolution via PR), and **memory + #207** (knowledge-readiness, trigger-gated) are
  bstSA's live improvement loop; the retro / postmortem / intake / prioritization / stage-re-entry /
  agent-skill-evolution **method is recorded** as the portable kit; the improvement-backlog app, the
  agent-metrics dashboard, and full bstAH/RAG/vector memory are **FUTURE / N-A**. **A `v0.15.0` tag is
  explicitly rejected** (bstSA is v0.35.0).
- **The bstSA `DEC-STAGE` lifecycle (1–15) is now COMPLETE** — Foundation → Product → Requirements →
  Architecture → Data → API → UI → Auth → Core Features → Testing → Integration → Deployment →
  Production → Monitoring → **Continuous Improvement**. The loop now **closes on itself**: Stage 15's
  retro/promotion feeds the next change back through Stage-Gate re-entry. The remaining DEV-Glossary
  stages are the **conditional** ones (SaaS / Multi-Tenant — Glossary Stage 11; Payment & Finance —
  Stage 12; AI / RAG / Agent — Stage 13), invoked **only** if/when bstSA becomes that kind of system;
  **Integration & External Systems** (Stage 14) is already recorded as `DEC-STAGE-011`. **Formalize
  the bar, don't invent new machinery.**
