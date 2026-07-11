# Multi-Repo Governance Playbook

**Source:** bstAH exercise (SARCHI Track-B, 2026-06-28)
**Status:** Accepted — promoted from bstAH EPIC #19 lessons

## When to apply

Whenever the bstSA MAW team (or SARCHI) touches a **sibling repo** (`bstAH`,
`bstBizEra/*`) or cross-project governance surfaces.

---

## Lesson 1 — Cross-repo authority boundary is hard

The L0 fence (`bst_coffee.l0.hook_gate`) soft-halts cross-repo git
(`ambiguous_target`) and denies `gh repo`/`gh auth`/`gh api`. This is correct
behaviour — the fence enforces per-repo authority.

**Rule:** Cross-repo GitHub ops (PRs, merges, issue management) must be done by
the coach/operator (`vily` over HTTPS), never routed to the fenced `ai-bst-sa`
panes.

---

## Lesson 2 — Verify the remote before any push

"Push blocked, needs SSH" is frequently a false premise. Check:

```bash
gh auth status                    # confirms HTTPS auth as bstBizEra
git ls-remote origin HEAD         # confirms remote exists and reachable
git log --oneline -5 origin/main  # confirms history shape
```

If histories are unrelated (two bootstraps), reconcile with
`git merge --allow-unrelated-histories` + a PR — never force-overwrite.

---

## Lesson 3 — CI must match the repo's actual scope

App-template CI pipelines (pytest / Jest / CodeQL) fail on a docs/config-only
foundation because there is nothing to test. Fix the CI first:

- Make test detectors require real `.py`/`.ts` files before running.
- Fix false-positive secret scanners on `.env.example` (not a real secret).
- Park premature workflows in `workflows-disabled/` until code lands.
- Add a `release.yml` trigger appropriate to the repo's current maturity
  (tag-gated is safest for pre-1.0 repos).

---

## Lesson 4 — Coordinate before concurrent agents push to the same branch

Two actors pushing to the same branch → push rejected. Resolution:

1. Pause one agent as soon as you detect concurrent pushes to the same branch.
2. Pull the other actor's merge and layer your changes on top of it.
3. Never force-push to reconcile; use a standard merge.

---

## Lesson 5 — Governance must be enforced, not asserted

Branch protection is unavailable on GitHub free-tier private repos. "No direct
push to main" is honor-based unless encoded:

- Ship a `CODEOWNERS` file routing governance paths to the owner.
- Add a `pr-governance.yml` that fails the PR if governance files are modified
  without the owner label or reviewer.
- Document the honor-based nature in the CODEOWNERS header; do not pretend
  enforcement exists.

---

## Lesson 6 — Agent context hygiene in a multi-repo session

An agent at ~100% context in a cross-repo session may wander into stale files
from the wrong repo. Mitigate:

- Start cross-repo sessions with a tight scope-pinned prompt naming the exact
  repo, branch, and deliverable.
- Avoid "continue from where we left off" prompts when the last session was in
  a different repo — provide an explicit handoff note.

---

## Lesson 7 — PR body auto-close is fragile via the GitHub MCP API

`mcp__github__create_pull_request` with `"Closes #N"` in the body does **not**
reliably trigger GitHub auto-close of the referenced issue. The `#` characters
may be escaped by the API.

**Rule:** After merging a PR that is supposed to close issues, always call
`mcp__github__update_issue(state: "closed")` explicitly for each issue. Do not
rely on PR body keywords when using the MCP tool.

---

## Lesson 8 — Decompose issues into plan / execute / test layers

Blocking dependencies narrow dramatically when issues are split by fidelity:

| Layer | AC style | Closeable when |
|-------|----------|----------------|
| Plan  | "Document the plan only — no code moved" | Plan is written, regardless of infra readiness |
| Execute | "Move/build the thing" | Infra and prereqs ready |
| Test  | "Test passes in CI" | CI enabled + code exists |

**Example (bstAH CI re-enablement):**
- #9 (plan): "List each parked workflow and its un-park trigger" → closed before billing fixed
- #10 (execute): "Move workflows into `workflows/`" → stays open until billing fixed
- #11 (test): "Smoke tests pass in CI" → stays open until testable code lands

---

## Multi-repo issue tracking pattern

When SARCHI runs a sibling-repo governance sweep:

1. Fetch all open issues: `mcp__github__list_issues(state: open)`
2. Triage each: close immediately if AC is already met; comment + close if plan-only AC; stage-gate remaining to correct milestone.
3. Update the EPIC / tracking issue body with current state (not just a comment — the body is the canonical snapshot).
4. Post a session summary to the bst-sa tracking issue (`#316` for bstAH).
5. Update `knowledge/playbooks/multi-repo-governance.md` with new lessons.
