# Stage 1 — Foundation & Repository Readiness (bstSA standard)

> **Status: Foundation Ready ✅** (met; audited at v0.35.0). This document **records the
> standard** — it does not gate bstSA backwards (bstSA has long since built through later
> stages: the `bst_coffee` product and the MAW OS). It serves two purposes now:
> (1) the written foundation bar, and (2) the **portable kit** every new repo bstSA builds
> must pass first (DEV Glossary `regulation.md` §10). Decision: `DEC-STAGE-001`.

## 1. Definition

> Stage 1 is the foundation gate where a repo prepares its **structure, governance, agent
> operating rules, documentation baseline, environment standard, and evidence discipline
> before any product feature code begins.** In one line: *Stage 1 makes the repo safe,
> understandable, controlled, and ready for humans and AI agents to work in.*

It maps to **DEV Glossary Stage 1 (Foundation)** on the scope axis, and is the readiness
floor for every project — bstSA's own and every repo it bootstraps.

## 2. The five pillars

| Pillar | Meaning | bstSA artifact |
|---|---|---|
| 1. Project Definition | What the repo is, who it's for, the boundary | `README.md` + `AGENTS.md` §Mission |
| 2. Repository Structure | Predictable folders | `src/ tests/ docs/ knowledge/ scripts/ keys/` |
| 3. Development Environment | Reproducible setup + test | `pyproject.toml` + `uv` + `.envrc` + CI gate |
| 4. Documentation Foundation | How knowledge is written | `README`, `AGENTS.md`, `CHANGELOG`, `docs/governance/`, `docs/adr/` |
| 5. Team & Agent Working Rules | How humans + agents cooperate | `AGENTS.md` (the Loop, Hard Rules, Git Conventions) + `.claude/{ARCHITECT,ENGINEER,REVIEWER,WATCHER}.md` |

## 3. Readiness gate (all must be YES to close Stage 1)

A new developer or AI agent can: understand the project (README/docs), know their role
(`AGENTS.md` + `.claude/`), trace work (decision records + `rrr`), have secrets protected,
follow controlled branches/reviews (no self-merge), reproduce setup, and avoid scope creep
(anti-over-engineering rules) — **without asking basic operational questions** — and feature
coding is blocked until that holds. bstSA satisfies all of these.

## 4. bstSA reconciliation — map the generic Stage-1 folders to bstSA's real conventions (do NOT fork)

The generic Stage-1 template proposes folders that **collide** with bstSA's battle-tested
conventions. Reuse the existing homes; do not create parallel trees (a parallel structure is
the *inconsistent-structure* problem the foundation stage exists to prevent — Lean Gate
`BST-SA_MINIMALITY_POLICY.md`).

| Generic template proposes | bstSA reality | Use |
|---|---|---|
| `/agents/` = role profiles | `/agents/` = the **fenced git worktrees** (bst-agent-owned working dirs) | Role defs live in **`.claude/*.md`** — do **not** repurpose `/agents/` |
| `/con_agents/` | does not exist in bstSA | role prompts = **`.claude/`** — don't create it |
| `/docs/governance/agents/` (canonical for rules) | `.claude/` (prompts) + `docs/governance/` (regulations) | keep the split; no third home |
| `/evidence/{decisions,reviews,changes,releases}/` | `docs/adr/` + `docs/governance/decisions/` + `rrr` in `memory.md` + the **L0 `sink_server` hash-chain** | use existing — a top-level `/evidence/` **collides with the L0 "evidence"** meaning |
| 5 agents (ARCHI/DEV/QA/DOCS/REVIEWER) | **3** agents (Architect/Engineer/Reviewer) + Watcher; Hard Rule *"no new agents"* | DEV = Engineer; **QA** = Reviewer gate + CI; **DOCS** = a duty of all three |
| `.env.example` | bstSA has **no `.env`**; secrets in `keys/` (gitignored) + `.envrc` + L0 fence + token broker | N/A — that posture is *stronger* than `.env.example`, not missing |

Everything the template requires (README, AGENTS.md, role definitions, governance, evidence,
gitignore, CHANGELOG, branch/PR rules, setup) already exists in these bstSA homes.

## 5. Stage 1 must NOT do (Lean Gate)

No product modules, no deep DB schema, no full CI/CD build-out, no complex permission matrix,
no AI memory/RAG, **no feature coding** — and **no polishing the foundation after readiness**
(a foundation is a gate, not a permanent construction project). When the workbench is ready,
stop and move to Stage 2.

## 6. Status & how this standard is used

- **bstSA: Foundation Ready** — met. bstSA has since proceeded through later stages; this
  standard is the recorded bar, not a backward gate.
- **New repos bstSA builds:** this is the first gate of the portable kit — carry it (plus
  the DEV Glossary + `stage-readiness-checklist.md`) into the new repo, pass Stage 1, then
  proceed. See `dev-glossary/regulation.md` §10.

**Next stage:** Stage 2 — Product Scope & Module Definition (DEV Glossary Stage 2).
