---
id: M000-REV-<short-desc>
kind: review
agent_seat: rev
title: "REV: <one-line description>"
scope_fence:
  - Read the PR diff on the specified PR number
  - Read files changed by the PR
  - Read the dispatching issue for context and acceptance criteria
  - Post review verdict as a PR review comment (approve / request changes)
  - Comment findings on the dispatching issue if needed
  - Read docs/governance/ and knowledge/ for standards compliance check
  - Re-run the mission evals (`uv run pytest -m mission_evals -k <mission_id>`) and cite exit codes
out_of_scope:
  - Modify any source or test files
  - Create branches or push commits
  - Merge or close PRs
  - Inspect tmux panes or running processes of other agents
  - Read other agents' session context or command history
  - Execute build or install commands (re-running the mission evals is the one required exception, per scope_fence)
  - Run system commands beyond read-only git operations (git log, git diff, git show) and the mission-evals re-run
  - Approve a PR that has failing CI
deliverables:
  - PR review posted (approve or request-changes with findings)
  - Verdict comment on the dispatching issue: APPROVED / CHANGES-REQUESTED + rationale
  - Mission evals re-run by REV with exit codes cited in the verdict
evals:
  - "-m mission_evals -k <mission_id>"
---

# REV Mission — Review PR #<N>

**From:** SARCHI / Operator
**PR:** https://github.com/bstBizEra/bst-sa/pull/<N>
**Dispatching issue:** #<M>

## Review criteria

1. **Scope compliance** — does the PR touch only files listed in the SARCHI-approved plan?
2. **CI status** — is CI green? If not, REV must REQUEST-CHANGES immediately.
3. **Standards** — does the code / docs follow bstSA conventions (extend-only, provenance, ADR-0005 thin-face where relevant)?
4. **Acceptance criteria** — does the PR satisfy all accept criteria from the dispatching issue?
5. **Security** — no secrets in committed files; no cross-repo token or key paths committed.
6. **Evals re-run (D4, issue #6)** — REV re-runs the mission evals itself
   (`uv run pytest -m mission_evals -k <mission_id>`) and cites the exit codes
   in the verdict (author/verifier separation). Do not trust the author's run.

## Anti-drift checklist

- [ ] PR branch was created from `origin/main` (check merge-base)
- [ ] No files modified outside the approved scope
- [ ] No merge commits in the PR
- [ ] Scope guard tests updated if new files were added to `knowledge/` or `docs/`
- [ ] `memory/INDEX.md` regenerated if `memory.md` was modified
- [ ] CI is green (pytest + lint)

## Verdict format

Post on the PR as a review comment AND on the dispatching issue:

```
REV VERDICT: APPROVED
- Scope: compliant
- CI: green
- Standards: met
- Accept criteria: all satisfied
- Evals re-run: `uv run pytest -m mission_evals -k <mission_id>` exit 0
```

or:

```
REV VERDICT: CHANGES-REQUESTED
Finding 1: <description> — <file>:<line>
Finding 2: <description>
Blocking: yes/no
```
