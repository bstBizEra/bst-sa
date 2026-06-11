# Playbook: operating the fenced panes (bst-agent + L0 + bot identity)

> Distilled from the Track-1 relaunch + #130 pilot, 2026-06-11/12. Companion to
> `github-app-agent-identity.md` and the #60 issue runbook.

## The launch line (per pane N=1..3)

```bash
TOK=$(bash /opt/bst-sa/keys/agent-token.sh)   # run as vily — key material is vily-600
tmux respawn-pane -k -t ai-bst-sa:0.N \
  "sudo -u bst-agent env \
     PATH=/opt/bst_Intel_VC/.venv_hub/bin:/usr/local/bin:/usr/bin:/bin \
     GH_TOKEN=$TOK \
     BST_MANIFEST_PATH=/opt/bst-sa/keys/manifest-agentN.json \
     BST_OPERATOR_PUBKEY_PATH=/opt/bst-sa/keys/operator.pub.pem \
     BST_L0_ENFORCE=1 DISABLE_AUTOUPDATER=1 \
     bash -c 'cd /opt/bst-sa/agents/N && exec claude --dangerously-skip-permissions'"
```

> ⚠️ **`--dangerously-skip-permissions` is REQUIRED for fenced autonomy (issue #139 turn).**
> Claude Code's OWN permission prompts are a separate layer from L0 and require a human
> driver — without the flag, every `uv run pytest`-style command double-prompts and the
> fenced run stalls. **L0 is the real gate and still enforces in bypass mode** (the
> PreToolUse hook runs regardless of Claude Code's permission mode), so bypassing Claude
> Code's redundant prompts makes L0 the *sole* authority — which is the design intent.
> First launch per pane shows a one-time "accept bypass" confirmation (press Enter).

## Manifest-grant gaps (write missions/commands around these — all correctly DENIED)

- `uv lock` is **denied** (only `uv run *` granted) — skip the lockfile regen on version
  bumps; CI's `uv sync` reconciles `pyproject.toml`. (`uv run uv lock` is a viable in-grant
  workaround if a committed lock is needed.)
- bare `bash -n` / `bash script.sh` is **denied** (`bash` is not a granted prefix) — validate
  shell scripts via `python3 -c` or `uv run python`, or invoke through a granted path.
- `grep` is **denied** — use `git grep`.
- (Recap from #138) whole-string anchored matching rejects a leading `cd`; the double-slash
  `_is_ambiguous_target` guard trips on URLs — pass URL-bearing comment bodies via `--body-file`.

## Coach / operator git on the ROOT repo

The shared-`.git`-metadata setup (group `bst-agent`, for worktree commits) means a **vily/coach
git WRITE on the root repo fails** ("insufficient permission for adding an object to
.git/objects") unless vily's `bst-agent` group membership is active in the shell. Frozen shells
won't have it — prefix coach root-repo git ops with `sg bst-agent -c "git …"`, or re-login.

> ⚠️ **The `PATH=…venv_hub/bin…` prefix is NOT optional (issue #139).** The L0 hook
> (`scripts/bst-pre-tool-use.sh`) shells `exec uv run …`; if `uv` isn't on the hook's
> PATH it exits 127, which Claude Code treats as non-blocking → **the gate fails OPEN**.
> Omitting this prefix silently disables enforcement. (System symlink `/usr/local/bin/uv`
> is the cleaner fix but needs operator sudo.) The durable fix — hook fails CLOSED on a
> missing interpreter — is tracked in #139.

## Gate-behavior map (write missions to avoid these denials — from #138 build)

- The gate matches the **WHOLE bash command string, anchored at the start**. A leading
  `cd /path; …` is DENIED (the string starts with `cd`, which no manifest pattern grants).
  The worktree is already the cwd — start commands with a granted prefix (`git …`, `gh pr …`,
  `uv run …`, `python3 …`).
- Grant `uv run *` means a **bare `uv --version` is denied** — only `uv run …` forms pass.
  Use `uv run python --version`.
- `_is_ambiguous_target` rejects any command containing a **double-slash** (`//`). A URL like
  `claude.com/claude-code` in a `gh pr comment`/`issue comment` body trips a HALT_SOFT — pass
  URL-bearing bodies via `--body-file`, never inline.

## One-time provisioning already done (do NOT redo blindly)

1. **OS user**: `keys/provision-bst-agent.sh` (#60) — bst-agent owns `agents/1-3`, root tree stays operator's.
2. **Shared git metadata**: worktree commits write to the shared object store, so
   `chgrp -R bst-agent /opt/bst-sa/.git && chmod -R g+rwX + setgid dirs` was required.
   The working-tree fence is unaffected (root `src/` stays operator-only).
3. **bst-agent git config** (in its HOME=`agents/1`): `safe.directory` for the repo+worktrees,
   `user.name 'bst-sa-agent[bot]'`, `user.email '292820264+bst-sa-agent[bot]@users.noreply.github.com'`,
   and `gh auth setup-git` so pushes authenticate as the App.
4. **Claude auth**: one OAuth login as bst-agent covers all panes (shared HOME).

## Operating rules (the hard-won ones)

- **Tokens expire hourly.** Re-mint + respawn panes at mission start. bst-agent cannot mint
  its own (key is vily-600 — intentional); the coach/operator injects.
- **Agent-worktree git/gh only under the worktree's owner** (promoted rule): vily shells in
  `agents/N` die on dubious-ownership; coach ops run from the root repo.
- **tmux is uid-namespaced**: fenced seats (uid 997) cannot see or drive the vily (uid 1000)
  session — `maw.hey`-style cross-pane routing fails by design. Routing = human/coach
  `send-keys`, or GitHub-comment mailbox. Before declaring a sibling seat "down" from inside
  the fence, check `ps -ef | grep claude` (uid+socket trace), not `tmux ls`.
- **`uv` is not on bst-agent's PATH** (open operator decision): interim
  `PATH=/opt/bst_Intel_VC/.venv_hub/bin:$PATH` before `uv run pytest`.
- **Auto-update fails under the fence — correctly.** Agents must not rewrite their own binary.
  Operator updates via `sudo npm i -g @anthropic-ai/claude-code`; `DISABLE_AUTOUPDATER=1`
  silences the footer noise.
- **One driver per pane**: typing into a pane mid-mission steals the agent's input. Watch
  freely; route via the coach.
- **Long missions via `send-keys -l`** (literal flag) then a separate `Enter` — avoids key-name
  interpretation; the collapsed-paste display is normal.

## Pilot #130 baseline (what "healthy" looks like)

Zero L0 capability denies across ARCHI/ENGIN/REV on a real task; plan→build→review all
bot-attributed; STOP gates honored; ~5 min ENGIN build for a +48/−3 PR. Deviations from this
baseline in future fenced runs are signal.
