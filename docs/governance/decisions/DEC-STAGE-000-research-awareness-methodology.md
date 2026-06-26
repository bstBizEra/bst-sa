# DEC-STAGE-000 — Stage 0 (Research & Awareness Logical Thinking Methodology)

- **Date:** 2026-06-25
- **Status:** Accepted (operator-directed)
- **Responsible agent:** ARCHI
- **Precedes:** `DEC-STAGE-001` (Stage 1 Foundation Ready)
- **Closes:** [#313](https://github.com/bstBizEra/bst-sa/issues/313)

## Decision

Record the **Stage 0 — Research & Awareness Logical Thinking Methodology** standard at
`docs/governance/stage-0-research-awareness.md`: the 15-stage pre-execution thinking canvas,
the governing rule ("Do not design, build, or invest before understanding the context"), the
full reconciliation showing **bstSA's existing machinery already implements every stage**, and
the **portable kit gate** — the bar a new repo must clear before proceeding to Stage 1.

Mark **bstSA Stage 0 = retrospectively complete** (the MAW OS passed this bar implicitly
through the DEV Glossary, the Research & Awareness procedure, the Stage-Gate, and the Lean
Gate — all of which embody Stage 0's intent). Stage 0 is now a written, reusable standard.

## Reason

The operator supplied a 15-stage Research & Awareness Logical Thinking Methodology as the
pre-execution thinking framework for any project: research → awareness → logical thinking →
decision → execution. It is conceptually correct and complements the existing stage chain
(Stage 1–16 + optional extensions). However, bstSA already implements every one of the 15
stages through existing machinery — recording the standard *mapped to reality* prevents future
re-proposal of redundant process layers and gives the portable kit a documented Stage 0 gate.

The existing `research-awareness-procedure.md` (`DEC-RESEARCH-AWARENESS-001`) covers **ongoing
knowledge intake** (tracking technologies/patterns throughout the lifecycle). Stage 0 is
distinct: it is the **structured pre-project thinking methodology** applied once before a new
initiative begins. The two documents are complementary, not redundant.

## Scope

The Stage 0 pre-execution *method* for bstSA and for every new repo bstSA bootstraps (the
portable kit's Stage 0 gate — precedes Stage 1 Foundation Readiness).

## Included

- `docs/governance/stage-0-research-awareness.md` (methodology definition + 15-stage canvas +
  full reconciliation table + portable kit gate + must-not-do).
- This decision record. Status: **Stage 0 Method Defined; bstSA Stage 0 Complete**.

## Excluded (rejected as over-engineering / theater)

- A filled-in 15-stage canvas for the existing MAW OS (the OS is built — applying Stage 0
  retroactively is documentation theater; the work was done).
- Mandatory full 15-stage execution for every task or PR (overhead; Stage 0 is scoped to
  *pre-project* or *major new-initiative* decisions, not incremental development).
- AWR-/RES- numbered catalog files (already rejected in `DEC-RESEARCH-AWARENESS-001`; bstSA's
  awareness records live in ADRs / `DEC-*` / `docs/research/`).
- New folders, template files, or `AWR-`/`RES-` numbering schemes — reuse existing homes.
- A Stage-0 "readiness badge" or version tag (the OS is already past Stage 3; a fresh tag
  would mislead).

## Impact

Stage 0 is now a written, reusable standard. New contributors and repos bootstrapped by bstSA
have a defined pre-execution bar before Stage 1 Foundation. NO-BUMP docs; zero code.

## Risks

Governance-doc bloat (mitigated: one focused doc, cross-references existing governance, no
new folders); the 15-stage canvas being interpreted as mandatory overhead (mitigated: the
standard explicitly scopes it to pre-project / new-initiative decisions, not routine PRs).

## Provenance

Operator-supplied Research & Awareness Logical Thinking Methodology, assessed and mapped to
bstSA conventions 2026-06-25. Builds on `DEC-RESEARCH-AWARENESS-001`, `DEC-DEV-GLOSSARY-001`,
the Lean Gate (#253), and the Stage-Gate (#263).
