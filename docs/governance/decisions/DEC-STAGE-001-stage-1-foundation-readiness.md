# DEC-STAGE-001 — Stage 1 (Foundation & Repository Readiness) standard

- **Date:** 2026-06-23
- **Status:** Accepted (operator-directed)
- **Responsible agent:** ARCHI

## Decision

Record the **Stage 1 — Foundation & Repository Readiness** standard at
`docs/governance/stage-1-foundation-readiness.md`: the definition, the five pillars, the
readiness gate, the "must-not-do" (Lean Gate), and — critically — the **reconciliation
table** mapping the generic Stage-1 template's proposed folders onto bstSA's real
conventions. Mark **bstSA Stage 1 = Foundation Ready** (already met, audited at v0.35.0).

## Reason

bstSA had the foundation *readiness* but not a written *standard*. The operator supplied a
Stage-1 definition; it is conceptually correct, but its proposed structure
(`/agents/`-as-roles, `/con_agents/`, top-level `/evidence/`, 5 agents, `.env.example`)
**conflicts** with bstSA's battle-tested conventions (`.claude/` prompts, `/agents/` =
fenced worktrees, `docs/governance/decisions/` + `docs/adr/` + `rrr` + L0 sink_server
evidence, 3 agents, `keys/`+`.envrc` secrets). Recording the standard *mapped to reality*
prevents future re-proposal of the colliding folders and seeds the new-repo portable kit.

## Scope

The recorded standard governs the foundation gate for bstSA (already passed) and for every
new repo bstSA bootstraps (the portable kit's first gate — DEV Glossary `regulation.md` §10).

## Included

- `docs/governance/stage-1-foundation-readiness.md` (the standard + reconciliation table).
- This decision record. Status set to **Foundation Ready**.

## Excluded (rejected as premature / convention-forking)

- A parallel `/agents/`-as-roles folder, `/con_agents/`, and a top-level `/evidence/` tree
  (the last collides with the L0 sink_server's "evidence") — reuse existing homes.
- New QA / DOCS agent seats (fold as duties; Hard Rule "no new agents").
- A `.env.example` file (bstSA uses `keys/` + `.envrc` + the L0 fence — stronger).
- Bundling the README/roadmap refresh (separate, tracked follow-up).

## Impact

Stage 1 is now a written, reusable standard; future contributors and new-repo bootstraps
have one foundation bar and won't re-fork the structure. NO-BUMP docs; zero code.

## Risks

Governance-doc bloat (mitigated: one focused doc, cross-references existing governance,
no new folders); the standard drifting from reality (mitigated: the reconciliation table
is the single source for the mapping).

## Provenance

Operator-supplied Stage-1 definition, assessed and mapped to bstSA conventions 2026-06-23.
Builds on the prior Foundation & Repository Readiness audit and the DEV Glossary regulation
(`DEC-DEV-GLOSSARY-001`).
