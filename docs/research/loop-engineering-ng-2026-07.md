# Loop Engineering (Ng, 2026-06-30) → bstSA Loop Framework — SARCHI Decision Record (2026-07)

> **Tracked 2026-08-04 — origin record, not the operational record.** This file
> sat untracked for a month while `knowledge/playbooks/spec-delta-steering.md`
> cited it by path, so a tracked doc pointed at something no clone contained.
> It is committed to fix that, **not** because it is historical: **D4–D6 below
> are live and shipped** (`pyproject.toml`'s `mission_evals` marker, the mission
> schema's required `evals`, `tests/evals/`, the three role templates,
> `knowledge/playbooks/spec-delta-steering.md`, `docs/governance/feedback/`).
> This record says *why* that work was chosen; **what shipped** is recorded in
> `memory.md` (`rrr`), the issue trail and `CHANGELOG.md`. Extend-only, per its
> own status below. See `docs/governance/decisions/DEC-PROGRESS-LOG-001-freeze-legacy-progress-log.md`.

> **Provenance** — Source: operator research request 2026-07-08 ("Research to
> update bstSA Loop Framework"); primary source verified:
> Andrew Ng, *"Loop Engineering: Three Key Loops for Building Great Software"*,
> The Batch, 2026-06-30
> (<https://www.deeplearning.ai/the-batch/three-key-loops-for-building-great-software>),
> corroborated by ADTmag 2026-07-01 coverage and Ng's X thread. Timestamp:
> 2026-07-08. Agent: Claude (SARCHI, Senior ARCHI). Status: **DECIDED** —
> extend-only; append amendments below, never rewrite. Continues numbering
> from `maw-improvement-inspiration-2026-07.md` (D1–D3).

## The framework (verified against primary source)

Ng replaces one-shot prompting with three nested feedback loops, separated by
timescale and owner:

| Loop | Timescale | Owner | Content |
|---|---|---|---|
| 1. Agentic coding | minutes | AI agent | spec + optional evals in; agent writes, tests, iterates until green — "keep iterating until the code is bug-free" |
| 2. Developer feedback | tens of minutes–hours | human developer | review the *product*, steer via spec revision — features, UI, flow; not line-level debugging |
| 3. External feedback | days–weeks | users/testers/market | alpha/beta/A-B feedback "informs the developer vision → detailed product spec → coding agent" |

Key concepts: **evals as bridge** (build formal eval datasets "if the system
repeatedly runs into certain problems"); **context advantage** (humans know
users/environment better than the model — inject via specs, not code edits);
loop engineering is "an active area of invention."

## Mapping onto the current MAW loop

MAW already implements Ng's skeleton — the mapping is a fit-check, not a
rebuild:

```
Ng loop 1 (minutes)  ≈ ENGIN pane inner loop: build → pytest/CI → self-correct (fenced, L0, D1 sandbox)
Ng loop 2 (hours)    ≈ drive() human gates: plan +1, merge; REV lane; D2 typed interrupts are the instrument
Ng loop 3 (days)     ≈ WEAKEST TODAY: rrr promotes *process* lessons, but no formal channel from
                       product/operational feedback (e.g. bPro usage, operator experience) back into mission specs
```

Gaps Ng's framing exposes:

1. **Loop 1 lacks eval-first discipline.** Missions carry acceptance criteria
   as prose; the inner loop terminates on "CI green," not on
   mission-specific machine-checkable evals. Ng: give the agent spec + evals
   *up front* so long runs stay hands-off.
2. **Loop 2 feedback lands at the wrong altitude.** Human steering arrives as
   PR review comments (code-level). Ng: the human's context advantage should
   land as *spec revision* (issue/mission amendment), then re-drive — never
   hand-patching implementation.
3. **Loop 3 barely exists.** External/product feedback (bPro operators/users,
   production behavior) has no intake, no synthesis step, no path into
   mission specs. Ng: close this loop early ("five alpha testers beats
   infinite inner-loop refinement") and use AI to synthesize the feedback
   volume.

## DECISION — Adopt (missions to file)

### D4. Eval-first missions (Ng loop 1)

Every mission MUST ship machine-checkable acceptance evals at plan stage:
ARCHI's plan defines them, the +1 approves them, ENGIN's inner loop
terminates only when they pass (pytest markers, e.g. `-m mission_evals`,
alongside the full suite). A mission without executable evals is returned to
plan. Repeat failure patterns get promoted into a standing eval dataset
(Ng's "evals as bridge"), living under `tests/evals/`.

### D5. Spec-revision-only steering at human gates (Ng loop 2)

Human/coach steering is expressed ONLY as issue/mission spec amendments plus
re-drive — never direct code edits in fenced flow (already forbidden by the
fence; this makes it doctrine rather than side effect). Wire into D2: the
typed interrupt `edit` resolution carries a *spec delta*, not a patch. The
coach reviews the running product (not just the diff) before +1/merge —
review-the-product is the loop-2 activity that PR-diff review does not cover.

### D6. External feedback intake → synthesis → spec (Ng loop 3)

Create the missing outer loop: (a) a `feedback` label on Gitea issues as the
intake for operator/user/product observations (bPro operating experience
qualifies — see M-BPRO-1); (b) periodic SARCHI synthesis pass (AI-synthesized
clustering of feedback issues) producing spec changes; (c) each synthesis
emits/updates missions. Cadence: per phase close or ~weekly, whichever comes
first. rrr remains the *process* retro; D6 is the *product* retro — keep them
separate.

## Non-adoption notes

- No new runtime machinery needed: `drive()`, the pure controller, panes, and
  the board already give loops 1–2 their mechanics; D4–D6 are discipline +
  intake changes, mission-sized.
- Do not collapse loop 2 and 3 into one review lane: their timescales and
  evidence types differ (implementation review vs. market/usage evidence) —
  Ng's core claim is that mixing cadences destroys both loops.

## Secondary sources

- ADTmag, *Loop Engineering Emerges as Developers Put AI Coding Agents on Repeat* (2026-07-01)
- explainx.ai summary (2026); dsebastien.net *Loop Engineering Went Mainstream*
- Term popularized alongside mentions by Boris Cherny (Claude Code) and Peter Steinberger.
