# Playbook: operator-privileged push for least-privilege role bots (OS-4)

> Formalizes the #224 pattern, 2026-06-14. Companion to
> `fenced-pane-operations.md` (the per-role tokens) and
> `self-driving-loop-operations.md` (the merge gate stays human, model B).

## The wall this clears

The role bots run least-privilege by design. `bst-sa-engin[bot]` (the engineer
seat) holds **issues + pull-requests + contents** only — it can branch, commit,
push ordinary files, and open PRs, but it **cannot** push a file that needs an App
permission it was never granted. The sharp edge is **`.github/workflows/*`**: GitHub
requires the **`workflows:write`** App permission to create or update a workflow
file, and the role bots don't have it. So a branch that adds or edits CI
(`#224` added `.github/workflows/release.yml`) builds fine, tests green, commits
clean — then the bot's `git push` is **rejected** at the remote:

```
! [remote rejected] <branch> -> <branch>
  (refusing to allow a GitHub App to create or update workflow `.github/workflows/...` without `workflows` permission)
```

This is not a bug to fix by widening the engineer bot — the restriction is the
point (a code-writing bot should not be able to rewrite the CI that gates it).

## The procedure — the operator pushes the bot's already-green commit

The bot does **all** the work (branch, build, commit, verify suite green) and stops
at the push. The **operator** then pushes that exact, unchanged commit using the
**broker token** — `bst-sa-agent` (App **4028945**), which carries
**`workflows:write` + `contents:write`** precisely for this hand-off:

<!-- context: operator -->
```bash
# 1. Mint a fresh broker token (stdout only — never written into keys/ or a log).
BROKER_TOK="$(keys/agent-token.sh)"

# 2. Push the bot's commit as the broker App — no token on the command line / in the URL.
git -c credential.helper='!f(){ echo username=x-access-token; echo "password=$BROKER_TOK"; };f' \
    push origin <sha>:refs/heads/<branch>

# 3. The operator opens the PR (the bot can't, having not pushed the branch itself).
gh pr create -R BizEraERP/bst-sa --base main --head <branch> --title "…" --body-file <body>
```

The commit SHA is the bot's — the operator adds **no** commit, so the diff under
review is exactly what the bot built and reported.

## Why this doesn't weaken the model

**The merge gate, not push rights, is the control.** Nothing reaches `main` without
the human +1 on the plan and the human merge of the PR — those two gates are the
entire authority surface (`self-driving-loop-operations.md` §3, the constitution).
A privileged *push* only lands a commit on a feature branch; it still faces the same
review and merge gate as any other branch. So delegating the mechanical push to the
broker for the narrow `workflows:write` case **changes who runs `git push`, not who
authorizes the merge** — the least-privilege posture of the role bots is preserved,
and the operator's broker is used only as a push courier, never to self-approve.

**Model B note.** The coach drives as the **`BizEraERP` delegate** (governance model
B); the operator-privileged push is one of the coach's delegate actions, the same
identity that posts the +1 and merges. There is no separate privileged identity to
audit — the broker is a token capability, the authority stays with the delegate at
the merge gate.

## When to reach for this

Only when a role bot's push is **rejected for a permission it lacks by design** —
in practice `.github/workflows/*` (`workflows:write`). For an ordinary file the bot
pushes itself; do **not** route normal pushes through the broker. If a push is
rejected for any other reason (stale ref, protected branch, real auth failure),
that is a different problem — diagnose it, don't paper over it with the broker.
