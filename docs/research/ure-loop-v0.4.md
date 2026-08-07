# URE-Loop v0.4 — vendored source (superseded)

> **SUPERSEDED by [`ure-loop-v0.9.md`](ure-loop-v0.9.md), supplied 2026-08-07.**
> Retained rather than deleted because ADR-0009 rev 4 was decided against *this*
> version, and a decision record whose evidence has been overwritten cannot be
> audited. §§1–6 are byte-identical in v0.9; §§7–12 are new there.
>
> **Two claims below are corrected by v0.9 and must not be cited from here:**
> the authorship note (v0.9 self-identifies *Developer: BST*, so this is bstSA's
> own upstream framework, not a third-party import), and the absence of `G0–G7`
> (v0.9 §10 defines all eight gates). The absence of `R0–R4` still holds in both.
>
> ---
>
> **Provenance.** Supplied by the operator on 2026-08-07 as *"Unified Review
> Engineer Loop (URE-Loop) v0.4"*. **Author unattributed** — the document names
> none, and the supplier is not the author of record. This is the first
> externally-authored document in `docs/research/`, a directory otherwise holding
> bstSA's own work; the distinction matters when a later reader cites it.
> Vendored verbatim except that mojibake in the
> original transfer (emoji and arrows arriving as `Ã¯Â¸Â`-style byte sequences)
> has been repaired; no wording was changed. The heading *"The 4 Core Mechanisms"*
> is the source's own and is inaccurate — six are listed. Left as-is.
>
> **Why this file exists.** ADR-0009 and issue #450 cited URE-Loop as
> authoritative while pointing at a sandbox path unreachable from this repo, and
> at "the originating conversation". A citation that cannot be opened is the
> defect class this repo has already been bitten by — `docs/research/git-worktree-substrate-2026-08.md:128-193`
> was cited as live evidence in ADR-0009 rev 1 one day after #430 closed it. This
> file makes the chain resolve.
>
> **Version note.** ADR-0009 and #450 both cite **v0.3**. This is **v0.4**, and it
> contains neither the `R0–R4` risk tiers nor the `G0–G7` gates those documents
> attribute to it. See `docs/governance/ure-loop-reconciliation.md` for what that
> changes.
>
> This is a third-party design document held for reference. It is **not** bstSA
> governance and nothing in it binds this repo. Where it conflicts with
> `AGENTS.md`, `AGENTS.md` wins.

---

## Executive Overview

The **Unified Review Engineer Loop (URE-Loop)** bridges three previously disconnected pillars of software engineering:

1. **AI Agent Engineering Loop**: Autonomous goal planning, multi-file code editing, tool execution, and iterative self-correction.
2. **Interview / Assessment Framework**: High-bar engineering rubrics (System Design scalability, algorithmic efficiency, edge-case testing, code maintainability).
3. **Developer Workflow Optimization**: Ultra-fast inner feedback loops (< 1s local linting/testing) and automated outer CI/CD pipeline review gates.

By synthesizing these three domains, **URE-Loop** treats every code change — whether written by an AI agent or a human developer — as an **agentically executed, interview-panel-graded, high-velocity PR pipeline**.

---

## Architecture Diagram

```mermaid
graph TD
    subgraph "Phase 1: Spec & Architect"
        REQ["User Request / PR Issue"] --> PLAN["Agent Plan Generator"]
        PLAN --> SD_RUBRIC{"System Design Interview Panel (Scalability, Edge Cases, Security)"}
        SD_RUBRIC -- Revision Needed --> PLAN
    end

    subgraph "Phase 2: High-Velocity Inner Loop (Execution)"
        SD_RUBRIC -- Approved Plan --> EXEC["Agent Execution Engine (Multi-file Code Edits)"]
        EXEC --> FAST_TEST["Ultra-Fast Local Checks (LSP, TypeCheck, Micro-Tests)"]
        FAST_TEST -- Error --> SELF_CORRECT["Agent Self-Correction Loop"]
        SELF_CORRECT --> EXEC
    end

    subgraph "Phase 3: Multi-Agent Review Panel (Outer Loop)"
        FAST_TEST -- Pass --> PANEL["Panel Review Engine"]
        PANEL --> R_ARCH["1. Staff Architect Agent (System Boundaries & Patterns)"]
        PANEL --> R_SEC["2. Security & Edge Case Agent (Threats, Boundaries, Failure Modes)"]
        PANEL --> R_DEV["3. Performance & QA Agent (Benchmarking, Coverage, Latency)"]
    end

    subgraph "Phase 4: Synthesis & CI/CD Merge"
        R_ARCH & R_SEC & R_DEV --> GRADE{"Unified Rubric Grade (Pass / Needs Refactoring)"}
        GRADE -- Needs Refactoring --> SELF_CORRECT
        GRADE -- Pass --> PR_MERGE["Automated PR Merge & CI/CD Pipeline"]
        PR_MERGE --> MEMORY["Knowledge Graph & Skill Synthesis (Learns for Next Iteration)"]
    end
```

---

## Detailed Component Matrix

| Phase | AI Agent Engineering Role | Interview & Rubric Alignment | Developer Workflow Optimization |
| :--- | :--- | :--- | :--- |
| **Phase 1: Architecture & Spec** | Autonomous context discovery, schema parsing, and step-by-step task breakdown. | **System Design Interview**: Evaluates single points of failure, scaling boundaries, data models, and API contracts. | **Pre-flight Check**: Instant workspace analysis (< 500ms), schema validation, zero-latency prompt loading. |
| **Phase 2: Inner-Loop Execution** | Context-aware code modification, local tool calls, subagent delegation. | **Coding & Algorithm Interview**: Evaluates clean code standards, time/space complexity ($O(N)$ bounds), modularity. | **Micro-Feedback**: Sub-second unit testing (e.g. `uv`, `vitest`, `pytest-xdist`), real-time AST/LSP linting. |
| **Phase 3: Multi-Agent Panel Review** | Automated PR description generation, diff synthesis, visual preview artifacts. | **Behavioral & Code Review Panel**: Simulated Senior/Staff panel reviewing readability, edge-case safety, trade-offs. | **CI/CD Integration**: Parallelized test suites, containerized sanity runs, automated PR diff visualizers. |
| **Phase 4: Reflection & Synthesis** | Updating self-knowledge, generating reusable skills, indexing error lessons. | **Candidate Performance Scorecard**: Quantitative score matrix across Reliability, Security, Speed, and Quality. | **Zero-Downtime Deployment**: Continuous delivery, canary verification, automated rollback triggers. |

---

## The 4 Core Mechanisms of URE-Loop

### 1. Simulated "Interview Panel" Review

Instead of relying on a single prompt or single LLM review step, URE-Loop spawns three specialized agent personas acting as a **Senior Engineering Interview Panel**:

* 🛡️ **Security & Edge-Case Specialist**: Probes input bounds, SQL/Command injections, null pointer vulnerabilities, and concurrency race conditions.
* 🏛️ **Staff System Architect**: Verifies modular isolation, API backward compatibility, database query efficiency ($N+1$ problems), and extensibility.
* ⚡ **Performance & Quality Benchmark Specialist**: Verifies unit test coverage, benchmark regressions, and execution speed.

### 2. Multi-Tier Feedback Latency Reduction

To maintain sub-second feedback during execution:

* **Tier 1 (Instant / IDE level)**: Language server protocol (LSP) diagnostics and AST linting fire on every file edit (< 100ms).
* **Tier 2 (Inner Loop / Test level)**: Selective test execution running only impacted downstream modules (< 1s).
* **Tier 3 (Panel Review / Outer level)**: Parallelized agent review evaluation (< 15s).

### 3. Objective Scoring & Grading Matrix

Every change is evaluated against a 100-point standardized rubric:

```text
Total Score = 0.30(Functional Correctness)
            + 0.25(System Architecture & Scalability)
            + 0.20(Security & Failure Safety)
            + 0.15(Code Cleanliness & Documentation)
            + 0.10(Execution Speed & Test Latency)
```

* **Score >= 85**: Auto-approved for PR merge.
* **Score 60 - 84**: Triggers targeted Agent Self-Correction with specific panel feedback.
* **Score < 60**: Escalated to human tech lead with full diagnostic report artifact.

### 4. Continuous Skill & Memory Synthesis

When a bug is fixed or a complex pattern is successfully reviewed and approved, the URE-Loop automatically distills the solution into a **Reusable Agent Skill** or **Architecture Guideline**, ensuring the system never repeats past mistakes.

### 5. Token Cost Optimization Architecture (70–85% Cost Reduction)

To prevent quadratic token accumulation ($O(N^2)$ trajectory cost growth) across multi-turn agent iterations, URE-Loop incorporates a 5-layer Token Cost Optimization Engine:

```text
+-------------------------------------------------------------------------------+
|  1. Static KV Prefix Caching      (System Prompts, Tool Schemas, Repo Maps)   |
+-------------------------------------------------------------------------------+
|  2. Tree-sitter AST Pruning       (Signatures only, strip function bodies)    |
+-------------------------------------------------------------------------------+
|  3. Model Cascading & Routing     (Flash/Lite for Intake -> Pro for Design)   |
+-------------------------------------------------------------------------------+
|  4. Subagent Context Isolation    (Exploratory searches in disposable frames) |
+-------------------------------------------------------------------------------+
|  5. Compact Search/Replace Diffs  (Zero full-file output rewrites)            |
+-------------------------------------------------------------------------------+
```

* **Static KV Prompt Caching**: Prompts are ordered strictly from static to dynamic (`System Persona` → `Tool Schemas` → `AST Repo Map` → `Cache Breakpoint Marker` → `Dynamic Turns`). Achieves **50–90% cost discounts** on prompt reads across Anthropic, OpenAI, and Gemini APIs.
* **Phase-Based Model Cascading**:
  * **Lite/Flash Tier**: Used for intake triage, regex search parsing, AST signature generation, and PR report formatting (~1/10th cost).
  * **Pro/Frontier Tier**: Reserved strictly for deep vulnerability audits, architectural reasoning, and patch generation.
  * **Deterministic Escalation**: Attempts patch generation with Lite models first; escalates to Pro models only if automated unit tests or linters fail.
* **AST-Based Context Pruning**: Tree-sitter extracts class signatures, function definitions, and imports while stripping method bodies, generating a compact <2k token repository map instead of dumping raw source files.
* **Subagent Context Isolation**: Multi-file searches and verbose tool runs execute inside short-lived, isolated subagent context windows. Subagents return only distilled JSON summaries to the main trajectory before their raw history is discarded.
* **Search/Replace Block Diffs**: Forces LLMs to generate targeted search/replace blocks instead of rewriting entire files, reducing output token consumption by up to 90%.

### 6. Autonomous Git Lifecycle Engine (End-to-End Git Management)

To enable AI Agents to systematically manage git workflows end-to-end (Branch → Commit → PR → Merge), URE-Loop incorporates a dedicated **Git Automation Protocol**:

```mermaid
graph TD
    A["Task Request / Issue"] --> B["1. Dynamic Branch Creation (feature/ag-123-slug)"]
    B --> C["2. Atomic Micro-Commits (Conventional Commits + Signed-off)"]
    C --> D["3. Automated PR Generation (Rich Markdown + Diffs + Test Metrics)"]
    D --> E["4. CI/CD Watcher & Self-Correction (Auto-fix build & lint failures)"]
    E --> F{"5. Merge Gate Evaluation (Rubric Score >= 85 & CI Green)"}
    F -- Pass --> G["6. Squash & Merge to Main + Branch Cleanup"]
    F -- Needs Review --> H["Escalate to Human Tech Lead"]
```

#### Key Git Automation Protocols

1. **Dynamic Branching Strategy**:
   * Agents check out fresh feature/fix branches off `main` following strict naming conventions:
     * `feature/ag-{issue_id}-{slug}`
     * `fix/ag-{issue_id}-{slug}`
     * `refactor/ag-{issue_id}-{slug}`
2. **Atomic Conventional Commits**:
   * Micro-commits created after each passing micro-test iteration using standard syntax:
     * `feat(auth): add OAuth2 token validation logic`
     * `test(auth): add unit test for expired token edge case`
   * Every commit includes a digital co-authorship trailer:
     `Co-authored-by: URE-Loop Agent <agent@antigravity.local>`
3. **Automated Pull Request (PR) Synthesis**:
   * Uses GitHub API / `gh` CLI to open Pull Requests with auto-generated rich metadata:
     * High-level summary of architectural changes.
     * Table of modified files and unit test pass rates.
     * Attached URE-Loop Rubric Scorecard (Quality, Security, Latency scores).
4. **CI/CD Polling & Self-Healing Push**:
   * Agent listens to GitHub Actions / CI webhook events.
   * If CI fails, the agent checks out the branch, reads CI log artifacts, applies a targeted patch, and pushes a `fix(ci): ...` commit automatically without human intervention.
5. **Auto-Merge & Branch Cleanup**:
   * **Auto-Merge Criteria**: If `Rubric Score >= 85` AND all CI checks are green AND no breaking API changes are detected → agent triggers `gh pr merge --squash --delete-branch`.
   * **Human Approval Fallback**: If score is between 60–84 or flags breaking changes → PR is tagged `needs-human-review` with a concise reviewer summary.

---

## Practical Implementation Workflow

To apply URE-Loop to any project or repository:

1. **Define the Spec**: Write a concise goal or issue description.
2. **Launch Agent Engine**: The primary agent creates a dynamic branch (`feature/ag-123-...`) and drafts the implementation plan.
3. **Execute & Micro-Commit**: The agent edits code, verifies with LSP/tests, and pushes conventional commits.
4. **Trigger Panel Review & Open PR**: Spawns subagents to grade code quality, opens GitHub PR via `gh pr create`.
5. **Auto-Merge & Learn**: If CI passes & score >= 85, auto-merges to `main`, deletes working branch, and distills new knowledge into workspace guidelines.
