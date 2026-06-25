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

## Accept criteria

- [ ] Plan covers all stated sub-problems
- [ ] Recommended approach is justified
- [ ] Rejected alternatives are named
- [ ] Implementation scope is stated (which agent, how many lines, what files)
- [ ] Plan posted as comment on the dispatching issue

## Constraint

Post plan as comment on the issue. SARCHI approves. Operator / ENGIN executes.
