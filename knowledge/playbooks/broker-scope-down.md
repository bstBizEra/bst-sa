# Playbook: broker App scope-down to least privilege (OS-3)

> Distilled from #261's live `/app/installations` permission query, 2026-06-16.
> Companion to `operator-privileged-push.md` (OS-4 — the broker's one legitimate use)
> and the constitution's **rule #7 (least privilege)**.

## The wall this clears

The broker GitHub App **`bst-sa-agent`** (App ID **4028945** — public, fine to name)
is used for **exactly one thing**: `git push` as a privileged identity — landing
commits + release tags, and the OS-4 operator-push of `.github/workflows/*` when a
per-role bot lacks `workflows:write`. **Comments, reviews, and merges do NOT go through
this App** — they flow through the **coach's `gh` *user* auth (`bstBizEra`)** or the
per-role bots, never the broker.

So the broker needs only **git-push** permissions. But the installation currently
grants **15** (queried live via the App JWT against `/app/installations`):

```
actions:w · administration:w · agent_secrets:w · agent_tasks:w · agent_variables:w
artifact_metadata:w · attestations:w · checks:w · code_quality:w · contents:w
issues:w · metadata:r · pull_requests:w · security_events:w · workflows:w
```

The broker token is minted to disk at **`keys/.gh-token`** (mode `640 vily:bst-agent`,
the #136 lineage). A token at rest carries the **full** blast radius of its App's
grants, so the 12 unused permissions are standing risk for **zero** function. OS-3
cashes in the P6 least-privilege intent: shrink the App to what it actually does.

### Keep / drop (15 → 3)

| Permission | Decision | Why |
|---|---|---|
| `contents` | **KEEP — Read and write** | push commits + release tags (the broker's core job) |
| `workflows` | **KEEP — Read and write** | push `.github/workflows/*` (the OS-4 operator-push) |
| `metadata` | **KEEP — Read-only** | mandatory baseline for every App |
| `administration` · `agent_secrets` · `agent_tasks` · `agent_variables` · `actions` · `artifact_metadata` · `attestations` · `checks` · `code_quality` · `issues` · `pull_requests` · `security_events` | **DROP** (12) | never exercised by a git-push-only broker |

## The procedure — operator UI (no API exists to set App permissions)

A GitHub App's permissions can only be changed in the App's settings UI (there is no
REST/GraphQL endpoint to set them), so this is an **operator action**; this playbook is
the procedure, not the execution.

1. **Settings → Developer settings → GitHub Apps → `bst-sa-agent` → Permissions & events.**
2. Under **Repository permissions**, set:
   - **Contents = Read and write**
   - **Workflows = Read and write**
   - **Metadata = Read-only**
   - **everything else = No access** (drop the 12 above).
3. **Save changes.**

> **Reducing** an App's permissions applies to the existing installation **immediately —
> no re-approval needed.** (Only *adding* a permission requires the installer to
> re-approve; a scope-*down* never does.) So there is no window where the broker is
> broken or awaiting a human click.

## Verification

After the reduction, confirm the new scope and that nothing broke:

1. **Re-mint the broker token** so it reflects the reduced grant — `bash keys/agent-token.sh`
   (run as `vily`), or just wait for the OS-1 `*/30` refresh cron.
2. **Query the installation's granted permissions** (App JWT → `/app/installations`) and
   confirm `permissions == { contents: write, workflows: write, metadata: read }` — exactly
   the 3, nothing else.
3. **Confirm function is intact:** a broker `git push`/`fetch` still authenticates
   (`contents:write` kept), and an OS-4 push of a `.github/workflows/` file still succeeds
   (`workflows:write` kept).

> **No token value or key material belongs in this doc** (or in any commit/log) — only
> the public App ID (4028945) and the on-disk *path* `keys/.gh-token`. The token stays
> `640 vily:bst-agent`; never echo it to stdout or a log.

## Why this doesn't weaken the model

The 12 dropped permissions were **never exercised** — issues/PRs/comments/merges flow
through the coach's user auth or the per-role bots, not the broker, so removing them
costs **zero** function. And the authority surface is untouched: nothing reaches `main`
without the human **+1** on the plan and the human **merge** of the PR (the
`self-driving-loop-operations.md` §3 gates). Scoping the broker down only shrinks the
**at-rest-token blast radius** if `keys/.gh-token` is ever exposed — it changes what a
leaked token *could* do, not who authorizes a merge. Strictly safer, no trade-off.

## When to reach for this

When auditing a standing on-disk token or App grant (the lean-audit's blast-radius
lens, or a least-privilege review): list what the identity is *actually* used for, then
drop every permission not on that list. A privileged identity with permissions it never
exercises is pure standing risk — keep its grant equal to its job. **Out of scope here:**
the UI change itself (an operator action — no API); branch protection (a separate #230
item).
