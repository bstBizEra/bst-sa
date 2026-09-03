# Playbook: worktree freshness as a drive() precondition

> Distilled from the #137 self-driving demo (#188) + #192 Part 4, 2026-06-13.
> Operational complement to the canonical-repo verify (#192 Part 2). Companion to
> `fenced-pane-operations.md`.

## The failure this prevents

`drive(<issue>, dry_run=False)` dispatches a signed mission to a seat, and the
agent's **Step 0** verifies it by importing `bst_coffee.maw.verify_mission`. If
that seat's worktree (`agents/N`) is behind `origin/main`, the import resolves a
**stale** module — in the demo, `agents/2` was 47 commits behind, so the verify
step failed (or resolved a verifier that predated the envelope format) *before any
git op ran*. The loop then stalls on the first mission it dispatches.

#192 Part 2 hardens the verify to run against the canonical `/opt/bst-sa` checkout
(`uv run --project /opt/bst-sa …`), which is staleness-proof for the **verifier**.
This playbook covers the complementary precondition: the seat's **own worktree**
must also be current before it does any branch/commit work, or it will branch from
a stale base and re-fight already-merged conflicts.

## The idempotent pre-drive refresh

Run this (as the worktree owner) **before** `drive()` dispatches — it is safe to
run every time, whether or not the worktrees have drifted:

> **Operator-run, from the root repo — not a seat command.** `git -C` is denied by
> L0 (#430) and stays denied (#470); a fenced seat has no need for it, because its
> pane is launched in its own worktree. This loop refreshes all three from outside the
> fence. A raw operator terminal has no PreToolUse hook, so this runs there; run
> from a Claude Code session in this repo it **is** hooked, and is denied whenever
> `BST_L0_ENFORCE=1` **and** `BST_MANIFEST_PATH` is set — `_should_enforce`
> requires both, so the flag alone leaves the session audit-only.

<!-- context: operator -->
```bash
for N in 1 2 3; do
  git -C /opt/bst-sa/agents/$N fetch origin
  git -C /opt/bst-sa/agents/$N reset --hard origin/main
done
```

- **`fetch origin`** updates the remote-tracking refs without touching the work
  tree — cheap and always safe.
- **`reset --hard origin/main`** snaps the seat's branch to the exact tip the
  operator controls. It is **idempotent**: on an already-fresh worktree it is a
  no-op; on a drifted one it discards local scratch and realigns.

> ⚠️ `reset --hard` discards uncommitted changes in that worktree. That is the
> intent for a drive precondition — a seat starts each cycle from a clean,
> current base — but never run it over a worktree holding unpushed work you mean
> to keep. The MAW seats hold no durable local-only state (every artifact lands
> via a pushed branch + PR), so the hard reset is the correct, lossless default
> for them.

## Why a precondition, not a `drive()` step

`drive()` is the *pure-ish* supervised loop; refreshing N worktrees is a
multi-seat filesystem operation that lives in the operator's launch path, beside
the per-pane launch line in `fenced-pane-operations.md`. Keeping it out of
`drive()` preserves the loop's one-issue-at-a-time, dispatch-only contract — the
refresh is environmental setup, the same class as minting the GH token.

## §5 — read-only gh smoke-check: linked-PR resolution before `drive()` (#195)

`GitHubReader.fetch` resolves an issue's linked PR over `gh api graphql` (the
version-robust replacement for the CLI `--json closedByPullRequestsReferences`
field, which host `gh` 2.4.0 silently errored on — leaving the loop blind to the
PR and stalling at review dispatch, #195). That resolution depends on the host's
`gh`/token being able to run the GraphQL query at all. Confirm it **before**
`drive()`, with a read-only probe against a known-linked issue (substitute a real
`OWNER/REPO` and an issue whose closing PR exists):

```bash
gh api graphql \
  -f query='query($owner:String!,$repo:String!,$number:Int!){repository(owner:$owner,name:$repo){issue(number:$number){closedByPullRequestsReferences(first:1,includeClosedPrs:true){nodes{number}}}}}' \
  -f owner=BizEraERP -f repo=bst-sa -F number=188
```

Expect a non-empty `…issue.closedByPullRequestsReferences.nodes` (the linked PR
number). An error or empty `nodes` for a known-linked issue means the host can't
run the resolution — fix the `gh`/token **before** an autonomous run, or `drive()`
will fail-soft to `pr=None` and stall at review dispatch with no PR in sight. This
is a documented operator one-liner (not a committed script), matching the #192
Part 4 lighter-option call — no test/guard/retirement burden for a rarely-run
operator step.

## Acceptance tie-in (#192)

With the worktrees refreshed and the verify pinned to the canonical repo, a single
`drive(<issue>, dry_run=False)` run dispatches plan → build → review, each agent
verifying its signed mission, `build_state` detecting the plan/verdict markers
(#192 Part 3), and the loop halting only at the +1 and merge gates — closing #137.
