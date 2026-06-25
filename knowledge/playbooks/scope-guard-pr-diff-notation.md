# Playbook: Scope Guard PR Diff — Always Use 3-Dot Notation

**Knowledge ID:** SK-001  
**Status:** Approved  
**Owner:** SARCHI  
**Version:** 1.1  
**Last updated:** 2026-06-25

---

## Root Cause Summary

`test_no_unrelated_modifications` in `tests/test_contributors.py`, `tests/test_memory_index.py`, and `tests/test_banner_extension.py` used `git diff --name-only origin/main HEAD` (2-point diff). When a branch is behind `origin/main`, this diff includes ALL files that differ between the two branch tips — including files `main` gained after the branch was created. If any of those stale files are in the `expected` set, the skip check fails, and the PR's own new files are incorrectly flagged as "unexpected extras."

The bug existed in **three test files independently**. PR #327 fixed `test_contributors.py` and `test_memory_index.py`; `test_banner_extension.py` was discovered when PR #329 CI failed — fixed in the same PR #327 via a follow-up commit. **When adding a new scope guard test, always audit ALL existing tests for the same pattern.**

## Source of Truth Reference

- `tests/test_contributors.py` (PR #327 fix) — `origin/main...HEAD` (3-dot)
- `tests/test_memory_index.py` (PR #327 fix) — `origin/main...HEAD` (3-dot)
- `tests/test_banner_extension.py` (PR #327 fix, follow-up commit) — `origin/main...HEAD` (3-dot)
- Git documentation: 2-dot diff = tips differ; 3-dot diff = merge-base to HEAD

## Decision / Evidence Link

PR #327 (`fix/scope-guard-merge-base-diff`) — CI green after fix; REV Approved; merged.

---

## The Rule

> **Any git diff used as a PR scope guard must use 3-dot notation: `origin/main...HEAD`.**

Never use `origin/main HEAD` (2-point) in scope guard tests.

| Form                  | Meaning                          | Use in scope guard?                      |
|-----------------------|----------------------------------|------------------------------------------|
| `origin/main HEAD`    | Diff between two branch tips     | ❌ Wrong — includes stale main files     |
| `origin/main...HEAD`  | Diff from merge-base to HEAD     | ✅ Correct — exactly what the PR changed |

---

## Agent-Readable Instruction

When writing or reviewing a `test_no_unrelated_modifications`-style test:

```python
# CORRECT — 3-dot, merge-base diff:
result = subprocess.run(
    ["git", "diff", "--name-only", "origin/main...HEAD"],
    ...
)

# WRONG — 2-point, tip-to-tip diff:
result = subprocess.run(
    ["git", "diff", "--name-only", "origin/main", "HEAD"],
    ...
)
```

If you see the 2-point form anywhere in the test suite, flag it as a bug.

---

## Human Training Note

When a PR scope guard test fails with "unexpected files in diff" and those files look like they belong to `main` not your branch, the cause is almost always the 2-point diff. Switch to `origin/main...HEAD` and re-run.

---

## Fail-to-Skill Trigger

- Same bug found in `test_contributors.py` AND `test_memory_index.py` → "same mistake more than once"
- PR #327 CI failed twice — once for each file
- Resolution took multiple debug cycles

---

## Mapping Record

| Field | Value |
| --- | --- |
| Project | bstSA MAW OS |
| Stage | Stage 2 (CI/Test infrastructure) |
| Module | `tests/` scope guard |
| Related task | PR #327 |
| Related decision | — |
| Related evidence | PR #327 CI run `28147157000` (green after fix) |
| Agent | ENGIN (writes tests), SARCHI (reviews) |
| Skill | This file |
| Human Training | Review any scope-guard test before merging |
