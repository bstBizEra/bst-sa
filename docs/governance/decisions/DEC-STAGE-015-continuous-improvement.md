# DEC-STAGE-015 — Stage 15 Continuous Improvement (record-and-defer) — completes the 1–15 lifecycle

- **Date:** 2026-06-24
- **Status:** Accepted (operator-directed)
- **Responsible agent:** ARCHI
- **Follows:** `DEC-STAGE-014` (Monitoring & Support) … `DEC-STAGE-001` (Foundation Ready)

## Decision

Record the **Stage 15 continuous-improvement standard** at
`docs/governance/stage-15-continuous-improvement.md` as **RECORD-AND-DEFER**, **completing the bstSA
1–15 `DEC-STAGE` lifecycle**: the definition, the honest finding that **bstSA's continuous-improvement
loop already exists and runs**, a **map of the live loop**, and the **retro / postmortem / intake /
prioritization / stage-re-entry / agent-skill-evolution conventions** to apply as a maturing system
(and as the portable kit for new repos).

bstSA's real, running CI loop, mapped: the **`rrr` retro discipline** (retrospectives + lessons in
`memory.md`); the **STM→KI promotion criteria** (`rrr → memory.md → AGENTS.md`, earned by recurrence —
ISSUE-021); the **roadmap + GitHub issues** (the priority/labelled improvement backlog); the **Pattern
Bridge** (error-signature → recurrence-trigger: production learning → prevention); the **Lean Gate
(#253)** (the scope-creep / over-engineering guard preventing "everything goes to coding"); the
**Stage-Gate (#263) + the DEV Glossary stages** (stage-re-entry logic); the **ADR / `DEC-STAGE`
series** (improvement decision records); the **`CHANGELOG`** (system history); the **`.claude/`
prompts + `knowledge/playbooks/`** (agent/skill evolution via PR — e.g. the rrr-promoted
"agent-worktree git/gh only under owner" + `fenced-pane-operations.md`); and **memory + #207
Lifecycle-Aware Memory** (ADR-0001 Phase 1) as bstAH knowledge-readiness, trigger-gated.

**Deliberately do NOT build an improvement-backlog app/ticketing tool, an agent-performance-metrics
dashboard, or activate full bstAH/RAG/vector memory** — those are deferred (`DEC-STAGE-002` /
`DEC-STAGE-005` / `DEC-STAGE-009`) and classified **FUTURE / N-A**. **A `v0.15.0` tag is explicitly
REJECTED**: bstSA is at **v0.35.0**, so a `v0.15.0` tag is a fresh-repo artifact that would
regress/mislead the version line.

## Reason

Continuous Improvement (DEV Glossary **Stage 10** postmortem/RCA + **Stage 2** roadmap/backlog +
**Stage 13** memory/lifecycle + the bstSA-native doctrine) is the meta-loop that makes the system
better over time without becoming endless rebuild. For bstSA that loop **already runs**: `rrr`
retros capture lessons, the STM→KI gate promotes only earned rules, GitHub issues + the roadmap hold a
prioritized backlog, the Pattern Bridge turns incidents into prevention guards, the Lean Gate (#253)
blocks scope-creep, the Stage-Gate (#263) routes improvements back to the right stage, ADR/DEC + the
CHANGELOG record the history, and the agents' own prompts/playbooks evolve via reviewed PRs. Building
an improvement-backlog app, an agent-metrics dashboard, or activating a RAG/vector memory engine would
manufacture machinery for a workload that does not exist, **directly contradict `DEC-STAGE-002/005/
009`**, and — most pointedly — **violate the Lean Gate that this very stage enforces**: continuous
improvement that builds tooling for itself is the textbook scope-creep the loop guards against. A
`v0.15.0` tag would additionally **regress** a project already at v0.35.0. Stage 15's intent is met by
**mapping the live loop** and **recording the improvement method as a shelf standard** (a written
retro/postmortem cadence; an evidence-earned promotion gate; recurrence guards; a prioritized,
Lean-gated backlog; stage-re-entry; ADR/DEC + CHANGELOG; agent/skill evolution via PR). The knowledge
engine keeps its hook (ADR-0001 Phase 1 + #207) but stays **trigger-gated** to Phase 2.

## Scope

The Stage-15 continuous-improvement *standard + recorded baseline* for bstSA, and the improvement
standard for new repos bstSA bootstraps (the portable kit — `regulation.md` §10): map the live loop;
add improvement machinery only on a real, recurring, Lean-gated need; activate the knowledge engine
only on its #207 Phase-2 trigger. No `v0.15.0` tag; NO-BUMP. **This decision completes the bstSA
`DEC-STAGE` lifecycle 1–15.**

## Included

- `docs/governance/stage-15-continuous-improvement.md` (definition + the live-loop map: `rrr` + the
  STM→KI promotion gate + the issue/roadmap backlog + the Pattern Bridge + the Lean Gate + the
  Stage-Gate + ADR/DEC + the CHANGELOG + agent/skill evolution + memory/#207 + the improvement
  conventions + the FUTURE/N-A classification + the gate + must-not-do (incl. the `v0.15.0`
  rejection) + folder reconciliation).
- `docs/governance/README.md` updated (navigation only — **Stages 1–15 recorded; the lifecycle is
  complete**; add Stage 15 + `DEC-STAGE-015`).
- This decision record. Status: **RECORD-AND-DEFER — CI Loop Already Runs; Improvement Tooling /
  Knowledge Engine Deferred / N-A. Completes the 1–15 lifecycle.**

## Excluded (deferred / rejected)

- A **`v0.15.0` continuous-improvement tag** — **REJECTED** (bstSA is v0.35.0; it would regress/mislead).
- An **improvement-backlog app / ticketing tool** — redundant (GitHub issues + the roadmap).
- An **agent-performance-metrics dashboard** — no metrics/SLO need (retro + the `status.py` board
  suffice).
- **Activating full bstAH / RAG / vector memory** ahead of the #207 Phase-2 trigger (no database;
  `DEC-STAGE-005`).
- Promoting a lesson to a hard rule **without earned evidence**, or any "improvement" that **bypasses
  the Lean Gate / Stage-Gate**.
- The template's `docs/15_continuous_improvement/` numbered tree and a top-level `evidence/` /
  `evidence/reviews/` tree (fork / L0 `sink_server` collision) — reuse `docs/governance/` +
  `docs/adr/`; improvement evidence is the `rrr` notes + `memory.md` + the ADR/DEC records + the
  CHANGELOG + the `knowledge/playbooks/` + GitHub issues.

## Impact

Stage 15 has an honest, recorded continuous-improvement function — `rrr` retros, the STM→KI promotion
gate, the issue/roadmap backlog, the Pattern Bridge, the Lean Gate, the Stage-Gate, ADR/DEC + the
CHANGELOG, and agent/skill evolution via PR — plus a reusable improvement standard on the shelf,
without manufacturing improvement tooling the project does not need or regressing the version line.
The "loop already runs" finding is **verifiable** (the `rrr` notes in `memory.md`; ISSUE-021's
promotion criteria; `BST-SA_MINIMALITY_POLICY.md` #253; the Stage-Gate #263; `ADR-0001` / #207; the
`knowledge/playbooks/`; the `CHANGELOG`). The improvement tooling + knowledge engine are named
FUTURE/N-A with their trigger, defending against the very scope-creep this stage guards. **This
decision closes the bstSA 1–15 lifecycle**, with the loop now closing on itself (Stage 15 feeds the
next change back through Stage-Gate re-entry). NO-BUMP docs; zero code.

## Risks

Reading "record-and-defer" as "bstSA doesn't improve" (mitigated: §2 maps the live loop with its
mechanisms + the promoted rules + the logged incidents); reading the standard as a build mandate for
improvement tooling (mitigated: §4 + this record state FUTURE/N-A + reaffirm `DEC-STAGE-002/005/009`
and the Lean Gate the stage itself enforces); a regressive `v0.15.0` tag (mitigated: §6 + this record
explicitly reject it — bstSA is v0.35.0, NO-BUMP); the irony of over-building the improvement loop
(mitigated: §5 names the Lean Gate as the meta-control — improvement must not become rebuild); doc
bloat (mitigated: one consolidated doc + a navigation-only index line, references `rrr`/`memory.md`,
ISSUE-021, #253/#263, `ADR-0001`/#207, the `knowledge/playbooks/` rather than restating them).

## Provenance

Operator-directed Stage-15 (record-and-defer; **final stage — completes the 1–15 lifecycle**): "bstSA
continuous-improvement loop ALREADY EXISTS — the `rrr` retro discipline (retrospectives + lessons
learned), the STM→KI promotion criteria (global CLAUDE.md rule 19: same error 2+ times etc.), the
roadmap + GitHub issues (improvement backlog w/ priority/labels), the Pattern Bridge
(error_signatures/recurrence_triggers — production learning → prevention), the Lean Gate #253 (the
scope-creep/over-engineering guard preventing 'everything goes to coding'), the Stage-Gate #263 + the
DEV Glossary stages (stage-re-entry logic), the ADR/DEC series (improvement decision records), the
CHANGELOG (system history), the `.claude/` prompts + `knowledge/playbooks` (agent/skill evolution via
PR — e.g. rrr-promoted 'agent-worktree git/gh only under owner' + `fenced-pane-operations.md`), and
the memory + #207 Lifecycle-Aware Memory as bstAH knowledge-readiness (trigger-gated). Record the
continuous-improvement standard (retro/postmortem/intake/prioritization/stage-re-entry/agent-skill-
evolution method, the portable kit) + map the real CI loop; do not build an improvement-backlog
app/ticketing tool, an agent-performance-metrics dashboard, or activate full bstAH/RAG/vector memory
(`DEC-STAGE-002/005/009`); classify those FUTURE/N-A. REJECT the `v0.15.0` tag (bstSA is v0.35.0)."
Verified live: the `rrr` notes in `memory.md`; ISSUE-021 rule-promotion criteria; `BST-SA_MINIMALITY_
POLICY.md` (#253); the Stage-Gate (#263); `ADR-0001` (#207 Phase 1); the `knowledge/playbooks/` suite;
the `CHANGELOG`. Derived from the DEV Glossary **Stage 10 + Stage 2 + Stage 13** vocabulary
(`glossary-source-v1.0.md`) + the established `DEC-STAGE` pattern, 2026-06-24. Builds on
`DEC-STAGE-014`…`DEC-STAGE-001` and `DEC-DEV-GLOSSARY-001`. **This is the final stage of the bstSA
1–15 lifecycle.**
