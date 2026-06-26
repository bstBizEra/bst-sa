---
id: M000-ENGIN-<short-desc>
kind: build
agent_seat: engin
title: "ENGIN: <one-line description>"
scope_fence:
  - Read the SARCHI-approved plan on the dispatching issue
  - Create branch from origin/main
  - Write files specified in the plan
  - Run tests locally to verify CI passes
  - Open PR with CI-green commits
  - Push with --force-with-lease only
  - Comment build status on dispatching issue
out_of_scope:
  - Merge PRs or push directly to main
  - Modify files not listed in the approved plan
  - Refactor or clean up adjacent code not in scope
  - Operate on bstAH or any non-bst-sa repository
  - Read or inspect other agents' panes or tmux sessions
  - Make architectural decisions — if the plan is unclear, post a question on the issue
deliverables:
  - Branch created and PR opened
  - All files from the plan present and passing CI
  - PR linked to the dispatching issue
  - Build status comment posted on issue
---

# ENGIN Mission — <Title>

**From:** SARCHI (plan on issue #<N>)
**Dispatched via:** Issue #<N>
**Branch:** <branch-name>
**Target:** main

## Plan reference

See approved ARCHI plan at: https://github.com/bstBizEra/bst-sa/issues/<N>#issuecomment-<ID>

## Files to create / modify

1. `<path>` — <description>
2. `<path>` — <description>

## Acceptance criteria

- [ ] All specified files created
- [ ] Test file passes: `uv run pytest tests/<test_file>.py -v`
- [ ] All new files registered in 18 scope guard expected sets
- [ ] CI green on the PR
- [ ] No new Python dependencies (unless plan explicitly approves one)

## Scope fence

Create branch `<branch-name>` from `origin/main`. Commit files above. Open PR. Do NOT: push to main, merge PRs, modify existing tests beyond scope guard whitelist addition, operate on other repos.

## Out of scope

Any file outside the list above. No CLI changes. No runtime changes unless plan specifies.
