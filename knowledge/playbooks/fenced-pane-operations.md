# Playbook: operating the fenced panes (bst-agent + L0 + bot identity)

> Distilled from the Track-1 relaunch + #130 pilot, 2026-06-11/12. Companion to
> `github-app-agent-identity.md` and the #60 issue runbook.

## The launch line (per pane N=1..3)

> **P3 shortcut (2026-06-26):** Use `scripts/respawn-agent.sh` for a PATH-correct
> `claude --continue` from the coach pane. It sets `venv_hub` PATH and execs claude.
>
> ```bash
> bash /opt/bst-sa/scripts/respawn-agent.sh
> ```
>
> For a full fenced respawn (sudo into bst-agent with token + L0 enforcement), use the
> line below.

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

## Token-shim adoption (#185) — OPERATOR-GATED / NOT-YET-LIVE

> ⚠️ **Everything in this section is an ARTIFACT shipped by #185 — none of it is
> live.** The PR delivers the scripts + tests + this doc only. Adoption is three
> deliberate operator steps **after merge**. Until adopted, panes still launch on
> the old line above and tokens still need the manual hourly re-mint + respawn.

The shim kills the manual hourly re-mint: `scripts/shim/gh` reads the broker
token **per invocation** (so a stale baked-in `GH_TOKEN` no longer forces a
respawn), and a vily user-cron refreshes the broker every ~50 min. Neither needs
sudo (vily owns the signing key; the shim only reads the broker).

**1. New launch PATH (operator swaps in — replaces the line above).** Prepend the
shim dir **ahead of `/usr/bin`** so `gh` resolves to the shim, keeping
`venv_hub` first for `uv`:
```
PATH=/opt/bst-sa/scripts/shim:/opt/bst_Intel_VC/.venv_hub/bin:/usr/local/bin:/usr/bin:/bin
```
- No self-shadow: the shim execs `/usr/bin/gh` by **absolute** path
  (`BST_GH_REAL`, default `/usr/bin/gh` — confirmed `command -v gh` on the fenced
  host), never bare `gh`.
- Stale-`GH_TOKEN` override: the shim `export GH_TOKEN=<fresh>` before `exec`, and
  gh's order is `GH_TOKEN` > `GITHUB_TOKEN` > stored creds → the fresh broker
  value wins. The launch line can keep injecting `GH_TOKEN=$TOK` as a cold-start
  seed; the shim supersedes it on every call.
- L0 is transparent: the PreToolUse hook matches the **command string** (`gh …`),
  not the resolved binary — existing manifest grants are unaffected.

**2. Credential helper (operator configures — version-independent `git push` fix).**
`gh auth setup-git` ran *before* the shim existed and may have written its helper
either bare or absolute, so we don't trust its form. Point git at the broker
helper instead:
```
git config --global credential.https://github.com.helper ""
git config --global --add credential.https://github.com.helper /opt/bst-sa/scripts/shim/git-credential-broker
```
The empty-string reset clears any stale gh helper so it can't race; `git push`
then calls `git credential fill` → `git-credential-broker` → fresh broker token
(the `x-access-token:<token>` form), regardless of gh's setup-git form.

**3. Vily user-cron (operator installs — broker refresh).** Run
`scripts/install-token-cron.sh` on the **vily** host: it PRINTS the exact cron
line (it never writes the crontab), detects idempotency via the marker, and
always exits 0. Install the printed line by hand. The line ends with
`&& chgrp bst-agent /opt/bst-sa/keys/.gh-token && chmod 640 …` because `keys/` is
`vily:vily` (NOT setgid `bst-agent`) — without that group-fix the atomic `mv`
yields a `vily:vily` broker the bst-agent shim cannot read. Alternative one-time
setup so new files inherit the group (the cron keeps the chgrp regardless):
`chgrp bst-agent /opt/bst-sa/keys && chmod g+s /opt/bst-sa/keys`.

**3b. Auto-refresh ALL tokens — `refresh-role-tokens.sh` (OS-1 / #232) supersedes 3.**
The per-role bot tokens (`keys/.gh-token-{archi,engin,rev}`) also expire ~hourly and
were re-minted **by hand ~10×/session** (an overnight expiry hung REV mid-review). The
retained `scripts/refresh-role-tokens.sh` re-mints **all three role tokens + the broker**
in one cron-safe pass (loops `keys/role-token.sh` over the roles, then mints the broker
via `keys/agent-token.sh`) — silent on success, per-token status to a rotating
`/tmp` log (NEVER a token), exit non-zero only on a real mint failure (attempts all
four first). Install via `scripts/install-role-token-cron.sh` (prints, never writes the
crontab — same posture as #185) for the **`*/30`** line:
`*/30 * * * * umask 027; /opt/bst-sa/scripts/refresh-role-tokens.sh  # bst-sa role+broker token refresh (#232)`.
Because it refreshes the broker too, **remove the old #185 `# bst-sa token-broker
refresh` crontab line** (it would just double-mint). End of the manual hourly re-mint.

**Fail-closed throughout (#136):** the shared `scripts/shim/broker-token` resolver
exits 69 with nothing on stdout on a missing/empty/whitespace-only broker, so
both the gh shim and the credential helper fail CLOSED (a clean 401-shaped stop)
rather than ever sending an empty/anonymous token. The broker path stays
gitignored; the shims never echo or log a token.

## Pilot #130 baseline (what "healthy" looks like)

Zero L0 capability denies across ARCHI/ENGIN/REV on a real task; plan→build→review all
bot-attributed; STOP gates honored; ~5 min ENGIN build for a +48/−3 PR. Deviations from this
baseline in future fenced runs are signal.
