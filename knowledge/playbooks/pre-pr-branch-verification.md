# Playbook: Pre-PR Branch Verification Checklist

**Knowledge ID:** SK-002  
**Status:** Approved  
**Owner:** SARCHI  
**Version:** 1.0  
**Last updated:** 2026-06-25

---

## Root Cause Summary

During DEC-STAGE-004/005/006 PR creation, `gh pr create` failed with "No commits between main and branch." The fenced-bot commits existed only as local remote-tracking refs (fetched, never pushed to GitHub). GitHub had no record of the branches.

A second failure: rebasing `docs/governance/dec-stage-000` onto the `fix/scope-guard-merge-base-diff` branch (not yet merged to main) caused the scope guard to see the fix branch's own files in the diff — so the PR's docs files were still flagged as unexpected. The correct approach is to wait for the fix to land in `origin/main` before rebasing dependent PRs.

Both failures share the same root: acting on a branch without verifying GitHub's actual state first.

## Source of Truth Reference

Memory entry `rrr-sarchi-bstah-mvp1`: "Add to pre-PR checklist: verify `git ls-remote origin <branch>` returns a SHA before `gh pr create`."

## Decision / Evidence Link

Session 2026-06-25 — DEC-STAGE-004/005/006 PR creation sequence.

---

## Pre-PR Checklist (run before every `gh pr create`)

```bash
# 1. Confirm the branch exists on GitHub:
git ls-remote origin <branch-name>
# Expected: a SHA line. If empty → branch not pushed yet → push first.

# 2. Confirm your base branch is what you think it is:
git log --oneline origin/main..HEAD
# Expected: only your PR's commits, nothing extra.

# 3. Confirm no unintended files are in the diff:
git diff --name-only origin/main...HEAD
# Expected: only the files this PR intentionally changes.
```

Only run `gh pr create` after all three pass.

---

## Rebase Rule

> **Never rebase a dependent PR onto an intermediate fix branch. Wait for the fix to merge into `origin/main` first.**

### Why

If branch B depends on fix branch A (not yet in main):
- `origin/main...B` will include A's commits in the diff
- A's files may be in the scope guard `expected` set
- The guard will not skip → the dependent PR's own files are flagged as unexpected
- CI fails for the wrong reason

### Correct flow

```
Fix branch A (open PR)
  ↓ operator merges
origin/main gains fix
  ↓
git fetch origin
git checkout <dependent-branch>
git rebase origin/main   ← now the merge-base is the fixed main
git push --force-with-lease
```

---

## Agent-Readable Instruction

Before `gh pr create` on any branch, run:

```bash
git ls-remote origin <branch-name>   # must return a SHA
git diff --name-only origin/main...HEAD  # must show only intended files
```

Before rebasing a blocked PR after a dependency merges:

```bash
git fetch origin
git rebase origin/main   # NOT onto the intermediate branch
```

---

## Human Training Note

"My branch exists locally and I can see the commits" does not mean GitHub has the branch. Always `git ls-remote` before opening a PR. This is especially relevant for fenced-bot branches that were created in a worktree or fetched but never explicitly pushed.

---

## Fail-to-Skill Trigger

- `gh pr create` failed on three DEC-STAGE branches with the same "no commits" error
- Intermediate-branch rebase trap caused another CI failure on PR #314
- Both failures were avoidable with a 10-second pre-check

---

## Mapping Record

| Field | Value |
|-------|-------|
| Project | bstSA MAW OS |
| Stage | Any stage involving PRs |
| Module | Git / GitHub workflow |
| Related task | DEC-STAGE-004/005/006 PR creation; PR #314 rebase attempt |
| Related decision | — |
| Related evidence | Session log 2026-06-25 |
| Agent | ENGIN (creates PRs), SARCHI (supervises) |
| Skill | This file |
| Human Training | Run the 3-step checklist before every PR |
