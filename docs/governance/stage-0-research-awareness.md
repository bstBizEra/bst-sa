# Stage 0 — Research & Awareness Logical Thinking Methodology

> **Status: ADOPTED.** Decision: `DEC-STAGE-000`. bstSA **Stage 0 = retrospectively complete**
> (the MAW OS passed this bar through the DEV Glossary, the Research & Awareness procedure, the
> Stage-Gate, and the Lean Gate). This document records the pre-execution thinking standard for
> new repos bstSA bootstraps (the portable kit's Stage 0 gate) and for any major new initiative.
>
> Governing rule: **"Do not design, build, or invest before understanding the context, problem,
> stakeholders, data, constraints, and decision logic."**

## 1. Purpose

Stage 0 is the structured pre-execution thinking phase run **before** product design, system
development, business planning, or major strategic decisions. It converts scattered information
into logical, actionable direction.

Stage 0 is **not** the same as the ongoing Research & Awareness procedure
(`research-awareness-procedure.md`, `DEC-RESEARCH-AWARENESS-001`), which covers continuous
knowledge intake throughout the lifecycle. Stage 0 runs **once**, at the start of a new
initiative; the procedure runs continuously.

**Scope:** apply Stage 0 when:
- Starting a new repository or product
- Making a major architectural or strategic pivot
- Evaluating a significant new initiative (new market, new product line, major platform change)

**Do NOT apply** as mandatory overhead for routine PRs, incremental features, or bug fixes —
bstSA's issue → ARCHI plan → PR → REV loop handles those.

---

## 2. The 15-Stage Thinking Canvas

| Stage | Name | Key Output |
|---|---|---|
| 1 | Context Awareness | Context statement |
| 2 | Problem Identification | Problem statement (symptom / root cause / impact) |
| 3 | Information Collection | Research evidence base (fact / assumption / hypothesis / risk / opportunity) |
| 4 | Stakeholder Awareness | Stakeholder map + responsibility matrix |
| 5 | Goal & Objective Clarification | Vision → Goal → Objective → KPI → Milestone |
| 6 | Logical Decomposition | Business / User / Process / Data / System / Risk / Governance layers |
| 7 | Cause-and-Effect Thinking | Root cause analysis (5 Whys / fishbone / logic tree) |
| 8 | Assumption Testing | Assumption register (what is believed but unproven) |
| 9 | Risk Awareness | Risk register + mitigation plan |
| 10 | Opportunity Awareness | Opportunity map |
| 11 | Feasibility Thinking | Feasibility assessment (Technical / Financial / Operational / Legal / Market / Timeline) |
| 12 | Strategic Alignment | Alignment statement (supports company direction?) |
| 13 | Decision Logic | Decision matrix — Proceed / Conditional Proceed / Hold / Stop |
| 14 | Insight Synthesis | Research summary: learned / confirmed / uncertain / risks / opportunities / recommendation |
| 15 | Action Recommendation | Action plan: owner / timeline / KPI / next stage |

**Logical thinking tools available** (use as needed — none are mandatory):
- **First Principles** — break to basic truths when the problem is unclear or full of assumptions
- **MECE** — structure categories, scope, modules, risks so nothing overlaps or is missed
- **5 Whys** — find root cause iteratively
- **Logic Tree** — decompose one problem into structured branches
- **SWOT** — internal strength/weakness vs external opportunity/threat
- **PESTEL** — external macro environment (Political / Economic / Social / Technological / Environmental / Legal)
- **Cost-Benefit Analysis** — compare implementation cost vs expected value before committing

---

## 3. Reconciliation — bstSA's existing machinery (fork nothing)

Every stage of the 15-stage canvas already has a realization in bstSA. **Do not create new
folders, tools, or numbering schemes.**

| Stage 0 canvas stage | bstSA mechanism (reuse — do not fork) |
|---|---|
| **Context Awareness** | `CHANGELOG.md` + `AGENTS.md` (organism definition) + `README.md` + `roadmap.html` |
| **Problem Identification** | GitHub issue (title = the problem) + ARCHI plan (root cause, acceptance criteria) |
| **Information Collection** | `docs/research/` (summaries) + `.claude/` `deep-research` workflow (multi-agent fan-out) + `research-awareness-procedure.md` classification |
| **Stakeholder Awareness** | `AGENTS.md` constitution (ARCHI / ENGIN / REV roles + operator) + GitHub issue/PR assignees |
| **Goal & Objective** | `roadmap.html` + `DEC-STAGE-002` MVP scope + GitHub milestone |
| **Logical Decomposition** | `AGENTS.md` constitutional layers + `src/bst_coffee/maw/` OS decomposition + `docs/governance/` stage chain |
| **Cause-and-Effect** | `rrr` retrospectives (root-cause + lesson-learned) + ADR "context" section |
| **Assumption Testing** | Lean Gate (#253) "NOT built" tables (= the assumption register) + ADR "alternatives" section |
| **Risk Awareness** | REV agent review + ADR "risks/trade-offs" section + DEC "Risks" section |
| **Opportunity Awareness** | ADR "context / consequences" sections + DEC "Impact" section |
| **Feasibility Thinking** | Stage-Gate (#263) readiness checklist + Lean Gate investment discipline |
| **Strategic Alignment** | `DEC-STAGE-002` scope guard + Lean Gate "fund evidence; reject speculation" |
| **Decision Logic** | ADR (Proposed → Accepted/Rejected) + `DEC-*` decision record |
| **Insight Synthesis** | `rrr` (retrospective records) + `docs/research/` synthesis notes |
| **Action Recommendation** | GitHub issue → ARCHI plan → PR → REV gate |

**bstSA Stage 0 realization of the key deliverables:**

| Deliverable | bstSA record (existing) |
|---|---|
| Research Brief | `docs/research/` note or `rrr` entry |
| Awareness Map | `research-awareness-procedure.md` §3 + awareness level in ADR/DEC |
| Problem Statement | GitHub issue title + ARCHI plan first paragraph |
| Stakeholder Map | `AGENTS.md` + issue assignees |
| Assumption Register | Lean Gate "NOT built" table in the relevant `DEC-STAGE-*` |
| Risk Register | REV review + ADR risks section |
| Opportunity Map | ADR context/consequences + DEC Impact section |
| Feasibility Snapshot | Stage-Gate readiness checklist result |
| Decision Matrix | ADR alternatives comparison + DEC decision section |
| Recommendation Report | ARCHI plan (the pre-PR narrative) + `rrr` final record |

---

## 4. Stage 0 gate for new repos (portable kit)

A new repo bootstrapped by bstSA must pass Stage 0 before Stage 1 Foundation Readiness.
The gate is **lightweight by default** — a short context note is enough for simple repos; the
full 15-stage canvas applies to complex products or major initiatives.

**Stage 0 gate checklist (new repo):**

- [ ] Context statement written (what is this, why now, who initiated it)
- [ ] Problem statement written (root cause, not just symptom)
- [ ] Key assumptions identified (what is believed but unproven)
- [ ] Primary risk identified (what could fail)
- [ ] Decision: Proceed / Conditional Proceed / Hold / Stop — recorded in a DEC or issue

**Minimum artifact:** a single issue or a short `docs/research/` note covering all five
checklist items. A full 15-stage canvas doc is optional unless the initiative is complex.

---

## 5. Must-not-do (Stage 0 anti-patterns)

| Anti-pattern | Why it is forbidden |
|---|---|
| Running Stage 0 on every PR or incremental feature | Overhead; the issue → plan → review loop already covers routine work |
| Creating AWR-/RES- numbered files or a separate awareness catalog | Already rejected: `DEC-RESEARCH-AWARENESS-001` §5 |
| Generating a filled-in canvas for already-built software | Documentation theater; the OS is shipped |
| Treating Stage 0 deliverables as blockers for urgent fixes | Stage 0 applies to new initiatives, not hotfixes |
| Building new folders (`/evidence/`, `/awareness/`) to host deliverables | Fork: reuse `docs/research/`, `docs/governance/`, `knowledge/` |

---

## 6. Position in the DEV stage chain

```
Stage 0 — Research & Awareness   ← this document (pre-project; once per initiative)
Stage 1 — Foundation Readiness
Stage 2 — Product Scope & Module Definition
Stage 3 — Requirement & User Story Mapping
Stage 4 — System Architecture
…
Stage 15 — Continuous Improvement
Stage 16 — Institutionalization & Scaling
```

Stage 0 feeds Stage 1. The context statement, problem statement, and decision (Proceed /
Conditional) from Stage 0 become the rationale for Stage 1 Foundation choices.

---

## 7. Provenance

Operator-supplied Research & Awareness Logical Thinking Methodology, assessed and mapped to
bstSA conventions 2026-06-25. Decision: `DEC-STAGE-000`. Builds on:
`DEC-RESEARCH-AWARENESS-001`, `DEC-DEV-GLOSSARY-001`, Lean Gate (#253), Stage-Gate (#263),
`DEC-STAGE-001` through `DEC-STAGE-003`.
