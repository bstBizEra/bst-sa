# URE-Loop v0.9 — vendored source (current)

> **Provenance.** Supplied by the operator on 2026-08-07. The document self-identifies:
> **Developer: BST · Date: 2026-08-07 · Version: 0.9**. So this is bstSA's own
> upstream framework, not a third-party import — which corrects the note on
> [`ure-loop-v0.4.md`](ure-loop-v0.4.md) that its author was unattributed.
>
> **Fidelity — read this before citing any line as source text.** This file is
> **not uniformly verbatim**, and an earlier header claimed it was.
>
> | Part | Fidelity |
> | --- | --- |
> | §9's boundary box · §10's G0–G7 table · §12's ballot matrix · §11's 8 skills | **Verbatim** (mojibake repaired only) |
> | §7's ADR schema · §8's three pillars · §10's folder list and standards · §11's 9 layers · §12's flow | **Digested** — narrated in the vendorer's voice, not the source's |
> | §§1–6 | **Not reproduced.** Byte-identical to v0.4; read them there |
>
> Mojibake in transfer (emoji, `→`, and `â` for em-dash) has been repaired
> throughout; no wording was changed in the verbatim parts. Mermaid node labels
> had literal `\n` sequences unwrapped for renderability. The heading *"The 4
> Core Mechanisms"* is the source's own and is inaccurate — **twelve** are
> listed. Left as-is.
>
> Where a decision rests on exact wording, cite only the verbatim rows above,
> and prefer the operator's original over this file.
>
> **Supersedes** [`ure-loop-v0.4.md`](ure-loop-v0.4.md), which is retained rather
> than deleted because ADR-0009 rev 4 was decided against it. §§1–6 are
> byte-identical between the two versions; **§§7–12 are new in v0.9.**
>
> **This is reference material, not bstSA governance.** Where it conflicts with
> `AGENTS.md`, `AGENTS.md` wins. See
> [`docs/governance/ure-loop-reconciliation.md`](../governance/ure-loop-reconciliation.md).

---

## §§1–6 — unchanged from v0.4

Executive Overview, Architecture Diagram, Detailed Component Matrix, and mechanisms
**1 Interview Panel Review · 2 Multi-Tier Feedback Latency · 3 Objective Scoring &
Grading Matrix · 4 Continuous Skill & Memory Synthesis · 5 Token Cost Optimization
Architecture · 6 Autonomous Git Lifecycle Engine** are byte-identical to
[`ure-loop-v0.4.md`](ure-loop-v0.4.md) and are not duplicated here. Read them there.

The two clauses this repo has ruled on remain present and unchanged in v0.9:

- **§3** — `Score >= 85`: auto-approved for PR merge · `60–84`: agent self-correction · `<60`: escalate to human tech lead.
- **§6.5** — *"If `Rubric Score >= 85` AND all CI checks are green AND no breaking API changes are detected → agent triggers `gh pr merge --squash --delete-branch`."*

---

## 7. Agentic ADR Engine (Architecture Decision Records)

To ensure long-term architectural integrity, URE-Loop incorporates an **Agentic Architectural Decision Record (ADR) Protocol**. Whenever an agentic task introduces significant trade-offs or structural changes, an ADR is automatically drafted, evaluated, and committed to the repository's permanent history.

```mermaid
graph TD
    A["Phase 1: Architect Agent Analysis"] --> B{"Requires Architectural Trade-off? (Schema, Stack, Security, API)"}
    B -- Yes --> C["Draft ADR Document (docs/adr/000X-short-slug.md)"]
    B -- No --> D["Proceed with Standard Task Execution"]
    C --> E["Staff Architect Panel Review (Validate Rationale & Trade-offs)"]
    E --> F["Commit ADR with PR (Status: Proposed -> Accepted)"]
    F --> G["Index ADR into Workspace Knowledge Graph (Enforces Decision on Future Tasks)"]
```

### Standardized Agent-Generated ADR Schema (`docs/adr/000X-{slug}.md`)

Sections: Status · Date · Author / Agent · PR Reference · Context & Problem Statement · Decision Drivers · Considered Options · Decision Outcome & Rationale · Consequences & Trade-offs (Positive / Negative / Risk Mitigation). The source gives a worked example, *ADR-0004: Introduce Distributed Caching Layer via Redis*.

### ADR Rules for Agents

1. **Auto-Detection Trigger**: Spawns ADR drafting if changes involve DB schema changes, introducing new external dependencies, auth model modifications, or breaking API contracts.
2. **Knowledge Graph Indexing**: Once merged, all ADRs are stored in the agent's long-term workspace memory. Future agent runs automatically read active ADRs to prevent reversing past architectural decisions.

## 8. Continuous State & Telemetry Reconciliation Engine

Maintains alignment between **Desired State** (Git `main`, ADR specs, OpenAPI contracts) and **Actual State** (production runtime, telemetry, environment configs) via a background reconciliation loop: observe → diff → root-cause → `fix/reconcile-*` branch → patch + regression test → URE-Loop panel review → converged.

### 3 Pillars of Reconciliation

1. **Spec & Code Alignment (API & Contract Drift)** — agent scans AST against OpenAPI schemas and active `docs/adr/` files, generates a `refactor/reconcile-spec-drift` PR.
2. **Infrastructure & Environment Drift** — compares live environment metadata against IaC in `main`; generates corrective PRs or triggers `terraform apply`.
3. **Production Telemetry & Observability (Post-Merge Auto-Healing)** — an APM alert spawns an agent with the stack trace; it writes a failing regression test, applies a patch, and **auto-merges if Rubric Score ≥ 85**.

## 9. Governance & Analytical Review Lens Binding (`DEC-URE-ARCHITECT-LENS`)

To ensure AI Agents act strictly as **analytical evaluation lenses** without overstepping operational boundaries or acquiring unauthorized authority:

```text
+---------------------------------------------------------------------------+
|                      ANALYTICAL REVIEW LENS SEAT                          |
|  - Status: IN FORCE via DEC-URE-ARCHITECT-LENS (AGENTS.md §26.2)          |
|  - Scope: Staff Architect Lens (System Design, Scalability, Boundaries)   |
+---------------------------------------------------------------------------+
|                              FOUR BOUNDARIES                              |
|  1. NOT a Verifier Seat: EBIV R1-R5 governs human ballot voting.          |
|  2. NOT an Identity: Zero entries in agent-identity-register.json.        |
|  3. NOT an Authority over ADRs: Does not supersede human ADR dispositions. |
|  4. NOT a Quorum Contribution: Cannot count toward formal release quorum.  |
+---------------------------------------------------------------------------+
```

### Key Governance Principles

1. **Incremental Lens Seating** — lenses are promoted individually via targeted DECs. `DEC-URE-ARCHITECT-LENS` seats only the Staff Architect Lens under `AGENTS.md §26.2`, keeping Security and Performance lenses **described-but-unseated** until named.
2. **Strict Authority Separation** — evaluates strictly against architectural rubrics with `execution_authority: false`, `approval_authority: false`. **Final release authority remains with human operators (`approver: BizEra`)** and established EBIV verification rules.

## 10. Enterprise Documentation & Stage-Gate Governance Standard

All project artifacts structured into a **13-folder documentation topology**, governed by **8 stage gates (G0–G7)**, bound by the **Requirements Traceability Matrix (RTM)** as primary master control.

### The 8 Stage-Gate Authorizations

| Gate | Authorization Decision | Minimum Evidence Required |
| :--- | :--- | :--- |
| **G0 — Initiation** | Authorize Project | Charter, Business Case, Scope Statement, Governance Plan |
| **G1 — Requirements Baseline** | Authorize Design | PRD/SRS, ISO/IEC 25010 NFRs, RTM, Regulatory Register |
| **G2 — Design Freeze** | Authorize Implementation | UX Specs, Architecture, Data Models, APIs, Threat Models, ADRs |
| **G3 — Build Complete** | Authorize Formal Testing | Code Review, CI Evidence, SAST/SCA Scans, SBOM, Test Readiness |
| **G4 — Quality Acceptance** | Authorize Security Testing | QA Report, Performance/Load Results, UAT Acceptance |
| **G5 — Security Acceptance** | Authorize Production Prep | Pentest Closure (OWASP WSTG), Security Review, Residual Risk Approval |
| **G6 — Production Authorization** | Approve Deployment | Cutover/Rollback Plan, DR Verification, Monitoring, Go/No-Go |
| **G7 — Stabilization Exit** | Transfer to Operations | Hypercare Results, Operational Handover, KPI Baseline |

### 13-Directory Documentation Topology (`docs/pack/`)

`00-governance` · `01-product-requirements` · `02-ux-service-design` · `03-architecture` · `04-data-api-integration` · `05-security-privacy` · `06-ai-agents` · `07-engineering-devsecops` · `08-testing-uat` · `09-penetration-testing` · `10-release-production` · `11-operations-resilience` · `12-post-production-closure`

### Key Standards Alignment

ISO/IEC 25010:2023 (9 quality characteristics) · NIST SP 800-218 SSDF & OWASP ASVS v4.0 · NIST AI RMF, NIST SP 800-218A GenAI Profile, OWASP Top 10 for Agentic Applications 2026 · SLSA Level 3 Build Provenance and SBOM (CycloneDX / SPDX).

### Master Control: RTM Chain

> Business Objective → Requirement (BR/FR/NFR/SEC/AI) → Architecture & ADR → Work Package / Code Commit → Test / Pentest Control → Release Evidence → Production KPI

## 11. Core Engineering Skills & Capability Matrix for AI Coding Agents

An 8-skill baseline governed by a 9-layer capability model, anchored by the mandatory rule **Verification Before Completion**.

### The 8 Core Baseline Skills

1. **Requirements Traceability** — unbroken `Requirement → Acceptance Criterion → ADR → Code Commit → Test → Evidence`.
2. **Context Engineering** — minimum sufficient, authoritative, fresh context (`AGENTS.md`, ADRs, Tree-sitter AST maps).
3. **Test-Driven Development (TDD Contract)** — strict `RED` (write test, observe failure) → `GREEN` (minimum production fix, confirm success) → `REFACTOR` → `VERIFY` (record execution commands and coverage impact).
4. **Systematic Debugging** — evidence-based reproduction, backward data/control flow tracing, disprovable root-cause hypothesis, smallest sufficient fix, broader regression verification. Eliminates speculative editing.
5. **Verification Before Completion (#1 Mandatory Control)** — **no `DONE` status is accepted without fresh command execution logs and verified runtime output. Unverified edits remain classified as incomplete.**
6. **Security & Authorization Review** — threat modeling, OWASP ASVS, RBAC/ABAC verification, SBOM and dependency risk scanning.
7. **Agent Orchestration & Subagent Isolation** — sequential, parallel, coordinator-specialist, and worktree-isolated subagents returning structured statuses (`DONE`, `DONE_WITH_CONCERNS`, `BLOCKED`, `NEEDS_CONTEXT`).
8. **Safe Integration Engineering** — secure MCP integration (typed bounds, OAuth 2.1, least privilege) and production database engineering (expand-migrate-contract, lock-impact analysis, `TIMESTAMPTZ` for UTC instants).

### The 9-Layer Capability Matrix

Governance · Context · Design · Execution · Diagnosis · Coordination · Integration · Assurance · Delivery.

## 12. Project Ballot Governance & Governed Decision Engine (`BAL-GOV-001`)

Governs high-stakes milestone decisions (phase gates G0–G7, architecture choices, scope changes, production releases, risk acceptances, policy changes).

Flow: create ballot and lock package → freeze voter eligibility snapshot → open ballot and collect votes (conflict/recusal check) → calculate quorum and threshold → condition-precedent verification → independent certification → `EFFECTIVE`.

### Key Governance Principles & Invariants

1. **Separation of Approval vs. Effectiveness** — an approved ballot remains `NOT_EFFECTIVE` or `PENDING_CONDITIONS` until condition precedents are independently verified and certified.
2. **Hard Technical Invariant Protection (`BAL-INV-020`)**:
   > **A Ballot CANNOT override non-waivable Security, Legal, or Safety Controls.** No ballot vote — human or agent — can bypass failing unit tests, OWASP ASVS security gates, or hard safety invariants.
3. **AI Agent Role Boundaries** — AI agents **do not vote** on ballots as human voters and **do not count toward human quorums**. They prepare decision packages, run automated verification checks on condition precedents, and synthesize evidence for voters.

### Ballot Classification Matrix

| Class | Scope | Quorum | Approval Threshold |
| :--- | :--- | :--- | :--- |
| **A — Critical** | Legal, Security, Production Releases, High Budget | 100% mandatory roles & ≥75% total | ≥75% or unanimous |
| **B — Material** | Budget, Scope, Vendor Selection, Architecture Choices | ≥67% | ≥66.67% |
| **C — Standard** | Phase Gates (G0–G7), General Project Decisions | >50% | >50% |
| **D — Advisory** | Non-binding Feedback / Polling | Per ballot | Plurality / Majority |

---

## Practical Implementation Workflow (v0.9)

1. **Initialize Documentation Pack & RTM** — 13-folder structure under `docs/pack/`, RTM populated with `BR-*`, `FR-*`, `NFR-*`, `SEC-*`, `AI-*` IDs.
2. **Launch Agent Engine & Branching** — `feature/ag-123-...`, plan aligned to G0/G1/G2.
3. **Apply TDD & Systematic Debugging** — `RED` → `GREEN` → refactor → **Verification Before Completion**.
4. **Check ADRs, Ballots & Micro-Commit** — read `docs/pack/03-architecture/adr/`, draft an ADR or Ballot Decision Package if making material trade-offs.
5. **Trigger Panel Review & Open PR** — subagents grade quality, security (OWASP ASVS) and ADR validity using seated lenses (`DEC-URE-ARCHITECT-LENS`).
6. **Stage-Gate Validation & Auto-Merge** — pass automated G3/G4 checks (CI, SAST, SBOM), verify ballot certification; **if score ≥ 85, auto-merge to `main`**, delete branch, update RTM.
7. **Continuous Reconciliation** — background engine monitors telemetry, ISO 25010 metrics and spec drift, auto-healing discrepancies.
