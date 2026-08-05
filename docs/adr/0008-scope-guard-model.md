<!--
ADR convention (MADR-lite). File: docs/adr/NNNN-kebab-title.md.
Sections: Title · Status · Context · Decision · Consequences.
Status vocabulary: Proposed / Accepted / Superseded by ADR-NNNN.
-->

# ADR-0008: The scope-guard model — retire per-PR guards at merge

**Status:** Proposed — awaiting SARCHI. No migration is performed by this ADR.
**Date:** 2026-08-05
**Deciders:** SARCHI (pending); measurement and draft by the operator seat
**Issue:** [#404](https://github.com/bstBizEra/bst-sa/issues/404)

---

## Context

A `test_no_unrelated_modifications` scope guard asserts that the current
branch's diff against `origin/main` is a subset of an enumerated `expected` set,
skipping unless the diff touches an `anchor` set. One is added per PR to stop
that PR touching files outside its deliverable.

They work. On the #402/#406 branch a guard fired **nine times** and caught a real
problem every time, including a `one_time_fix: true` script swept in by
`git add -A`. Nothing below argues they are useless.

### What they have become, measured 2026-08-05

| | |
| --- | --- |
| guards | **27** |
| total allowlist entries | **4,547** |
| distinct paths across all of them | **234** |
| redundant copies | **4,313 (94.9%)** |
| paths present in **all 27** guards | **93** |
| entries appearing in **exactly one** guard | **18 (0.4%)** |
| byte-identical guard pairs | **16** |
| largest allowlist | **209 of 298 tracked files — 70% of the tree** |

**Only 18 of 4,547 entries carry information specific to one guard.** The rest
is one list copied 27 times. A guard permitting 70% of the repo discriminates
across the remaining 30%, and the trend is monotonic: every cross-cutting change
adds its files to every intersecting allowlist, and nothing ever removes one.

### Why the growth is structural, not sloppiness

The rule at `AGENTS.md:61` requires updating **every** intersecting guard in one
pass before pushing. That rule is correct and was promoted after three
recurrences. But it means the cost of a cross-cutting change scales with the
number of installed guards, and the *result* of paying that cost is a wider
allowlist — so each cross-cutting change makes every future guard weaker. The
model does not survive cross-cutting changes, which is this issue's title.

Two adjacent facts, both verified:

- **16 byte-identical pairs are not redundant.** Identical `expected` sets with
  different `anchor` sets fire on different branches. Deleting one of a pair
  loses coverage. The duplication is in the *data*, not the *guards*.
- **A guard outlives its PR.** All 27 were written for a branch that has since
  merged. On `main` they can only ever fire on *future*, unrelated branches —
  which is exactly the complaint: `test_one_pane_rule`, anchored on
  `{AGENTS.md, memory.md}`, wakes on every `rrr` and every release.

### Already fixed, and deliberately not counted as a solution

The meta-test enforcing the anchor rule checked **18 of 27** guards, because it
parametrized over a hardcoded list from #352; four of the nine it could not see
anchored on their own file, and the meta-test itself anchored on nothing but
itself. Discovery replaced the list and the nine violations are frozen so the
count cannot grow (#435). That stops the bleeding. It does not address the
94.9%.

## Decision drivers

- **Do not weaken what works.** A guard catching a stray `git add -A` is the
  point; nine real catches is the evidence.
- **The Lean ladder's first question is whether it needs to exist at all** —
  asked of each *installed* guard, not of the mechanism.
- **HARD INVARIANTS are not traded.** Nothing here touches L0, signing, money
  correctness, or the human merge gate.
- **Reversibility.** A deleted guard is recoverable from git; a wrong deletion
  costs one revert.

## Options considered

1. **Leave it.** Zero risk today; the allowlists keep growing and the guards
   keep converging on "permit everything". Rejected: the trend is the defect.
2. **Anchor on diff shape** rather than an enumerated set — e.g. assert the diff
   touches ≤ N directories. Cheap, but it measures a proxy. A 300-line change to
   one file is not obviously safer than a 3-line change to three.
3. **Replace enumeration with a declared scope.** One guard, reading a
   per-branch scope declaration (a file, or the PR body). Correct in principle;
   introduces a new artifact that must be authored per branch — which is the
   cost the current model already fails at, relocated.
4. **Retire a guard when its PR merges.** ⇐ **proposed.** A scope guard is a
   *per-PR* artifact; treat it as one. The guard ships with its PR, does its
   job on that branch, and is removed by the `rrr` PR that closes the task.

## Decision

**Adopt option 4: a scope guard is deleted by the `rrr` PR for the task that
introduced it.**

- The guard is written with its PR and enforces scope on that branch, unchanged.
- The `rrr` PR for that task removes the guard function. `rrr` is already
  mandatory and already the place version bumps land, so this adds a step to an
  existing ceremony rather than a new one.
- Guards protecting a *standing* property rather than one PR's scope — the
  anchor meta-test, `test_keys_are_ignored`, the `self_description` set — are
  **not** scope guards under this ADR and are unaffected.
- The 27 existing guards are retired in **batches by originating task**, not in
  one sweep, each batch its own PR, so a wrong deletion is one revert.

### Explicitly deferred

Migration order, and whether any of the 27 protect a standing property that
should be re-expressed as a permanent test rather than deleted. That review is
per-guard and is the follow-on work, not this decision.

## Consequences

**Good.** The allowlist total trends to zero instead of upward. Cross-cutting
changes stop paying a cost proportional to installed guards. `AGENTS.md:61` — a
promoted rule — becomes cheap rather than onerous, and the anchor-uniqueness
rule (`AGENTS.md:62`) becomes easy to honour because a live guard's PR is live.

**Bad.** For the window between a PR merging and its `rrr` landing, the guard is
still installed. And `rrr` is where this now depends: skipping one leaves a
guard behind. `AGENTS.md` already forbids skipping `rrr`.

**Risk.** Deleting a guard that was silently protecting a standing property.
Mitigated by batching, by the per-guard review deferred above, and by the fact
that a scope guard's assertion is about a *diff against `origin/main`* — it
cannot express a standing property without also firing on unrelated branches,
which is the defect being removed.

**Not addressed.** Whether 27 guards ever caught anything on a branch other than
their own. That number would settle option 1 outright and is not cheaply
recoverable from history — squash-merge collapses the branch-local runs.

## Provenance

Measured on `/opt/bst-sa` at 2026-08-05 by AST-parsing every
`test_no_unrelated_modifications` allowlist; figures reproduced independently
before being written here. Related: #404, #343, #344, #352, #403, #435;
`AGENTS.md:61-62`.
