---
id: M000-ARCHI-<short-desc>
kind: plan
agent_seat: archi
title: "ARCHI: <one-line description>"
scope_fence:
  - Read codebase files relevant to the design question
  - Read docs/governance/ and knowledge/ for context
  - Post architecture plan as comment on the dispatching GitHub issue
  - Read existing ADRs and DEC-STAGE records
  - Consult memory.md and memory/INDEX.md for prior decisions
out_of_scope:
  - Modify any source files or test files
  - Open PRs or branches
  - Run build, test, or install commands
  - Read or write to other agents' panes or tmux sessions
  - Approve or merge PRs
  - Execute ENGIN or REV work
deliverables:
  - Architecture plan posted as comment on the dispatching issue
  - Plan includes: recommended approach, alternatives rejected, implementation scope, accept criteria
evals:
  - "tests/evals/test_<mission_id>_evals.py::test_<name>"
  - "-m mission_evals -k <mission_id>"
---

# ARCHI Mission — <Title>

**From:** SARCHI / Operator
**Dispatched via:** Issue #<N>
**Roadmap:** <phase ref>

## Problem

<Describe the gap or decision needed.>

## Mission

<What ARCHI must design and where to post the result.>

## Context

<Links to relevant ADRs, DEC-STAGE records, or rrr entries.>

## Acceptance evals

<!-- D4 (issue #6): the plan MUST define machine-checkable acceptance evals.
     Prose acceptance criteria do NOT satisfy this section. -->

- Eval home: `tests/evals/test_<mission_id>_evals.py`, marked `@pytest.mark.mission_evals`.
- Exact node-ids the plan defines (the +1 approves them):
  - `tests/evals/test_<mission_id>_evals.py::test_<name>`
- Canonical inner-loop termination command (ENGIN runs until green):
  `uv run pytest -m mission_evals -k <mission_id>` — then the full suite.

## Product review recipe

<!-- D5 (issue #6): one command that exercises the running product so the
     coach reviews the product, not only the diff. Surfaced in the
     await_merge interrupt description. -->

```
<one command that exercises the mission's product path, e.g. its CLI>
```

## Accept criteria

- [ ] Plan covers all stated sub-problems
- [ ] Recommended approach is justified
- [ ] Rejected alternatives are named
- [ ] Implementation scope is stated (which agent, how many lines, what files)
- [ ] Machine-checkable evals defined under `tests/evals/` with runnable command
- [ ] Plan posted as comment on the dispatching issue

## Constraint

Post plan as comment on the issue. SARCHI approves. Operator / ENGIN executes.
