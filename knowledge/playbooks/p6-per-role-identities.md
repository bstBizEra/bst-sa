# Playbook: P6 — per-role bot identities (`bst-sa-{archi,engin,rev}[bot]`)

> Operator runbook + design for #153 (P6, part of #137). Goal: **stage everything
> short of the browser App-creation**, so the operator's only remaining work is the
> ~30-min browser provisioning. Companion to `github-app-agent-identity.md` (the
> per-App creation steps + the 6 traps — referenced here, not re-explained),
> `fenced-pane-operations.md` (the launch line this updates), and
> `self-driving-loop-operations.md` (the loop these identities harden).
>
> **Why P6:** today all three seats share one `bst-sa-agent[bot]` identity AND a
> uniform L0 manifest — separation of powers is convention, not structure. The
> self-driving capstone hit a **forged-authority surface 3×** (a marker is
> self-asserted text — AGENTS.md "labels, not authorization"). P6 makes authorship
> structural at **both** layers: the GitHub App (outbound actions) and the L0
> manifest (local capabilities). Mirror the split at both, or it leaks at the
> weaker one.

> **How to read this file** — three clearly-marked tiers:
> - 🌐 **OPERATOR BROWSER STEPS** — the only manual, non-automatable work (~30 min).
> - 🛠️ **STAGED COMMANDS** — copy-paste-ready; the operator runs them *after* the
>   Apps exist. **Do NOT run them now** — re-minting a live manifest tightens a
>   running agent mid-flight.
> - 🧩 **POST-PROVISIONING CODE** — the payoff; a *follow-up issue/plan*, not built
>   here.

---

## 1. 🌐 The 3 Apps — exact permissions + browser creation (OPERATOR BROWSER STEPS)

Three least-privilege GitHub Apps, mirroring the L0 capability split (#153). Set
**exactly** these repository permissions — every other permission stays **No access**.

| App | Issues | Pull requests | Contents | Workflows | Rationale |
|-----|--------|---------------|----------|-----------|-----------|
| `bst-sa-archi` | **Read & write** | Read | — (No access) | Read | posts plans/comments; **never writes code, never reviews** |
| `bst-sa-engin` | Read & write | **Read & write** | **Read & write** | Read | the **only** code-writer; opens PRs; **cannot approve a review** |
| `bst-sa-rev` | Read & write | **Read & write** (incl. approve) | Read | Read | reviews + **real `--approve`**; **cannot push** |

Structural separation: **ENGIN cannot review-approve; REV cannot push.** PR
"Read & write" is what GitHub requires to submit a review event (including
approve) — REV's Contents stays **Read**, so the approve right carries no push.

**Per App (×3), follow `github-app-agent-identity.md` "Do One" verbatim** — all 6
traps apply unchanged; do not re-derive them. Per role:

1. **Create** (browser, plain form): name `bst-sa-<role>`, homepage = repo URL,
   **Webhook → Active unchecked** (trap 1), permissions per the table above,
   install target = this account only.
2. **Key**: Generate private key → `keys/bst-sa-<role>.private-key.pem` (chmod 600);
   **verify the fingerprint** (playbook step 2); delete the Downloads copy.
3. **Record** App ID (owner-page-only, trap 3/4) → `keys/bst-sa-<role>.app-id` (600).
4. **Install** on the repo AND confirm repository access is **non-empty** (trap 5/6:
   `GH_TOKEN=<inst-token> gh api /installation/repositories` lists the repo).
5. **Verify attribution**: a comment with that token shows author `bst-sa-<role>[bot]`.

> ⚠️ Trap 6 ("No access" silently kept) bites hardest on the *scoped* Apps here —
> a zero-permission App masquerades as trap 5. Diagnose with the JWT: `GET /app`
> (app perms) vs `GET /app/installations` (installation perms); set perms → Save →
> **installer ACCEPTS the update** → grant repo → Save.

> 💰 Three Apps on one private repo is within free-tier; per-App rate limits are
> fine at this volume (#153 caveat). Token management becomes 3× — the broker (§3)
> handles it.

---

## 2. 🛠️ Per-role L0 manifest scoping (STAGED — separation at the L0 layer)

Today `keys/manifest-agent{1,2,3}.json` are **uniform** (all grant the same
`bash_exec` caps). P6 makes them **per-role**, mirroring the App split locally so a
compromised/confused seat can't exceed its role even before GitHub sees the action.

**The per-role `capabilities.bash_exec` prefix sets** (granted command prefixes;
everything not listed is DENIED by the fail-closed L0 hook):

| Capability | ARCHI (agent1) | ENGIN (agent2) | REV (agent3) |
|------------|:--:|:--:|:--:|
| `git fetch` / `checkout` / `switch` / `status` / `diff` / `log` / `grep` / `rev-parse` / `remote` | ✅ | ✅ | ✅ |
| `git add` / `commit` / `branch` | ✅ (local) | ✅ | ✅ (local) |
| **`git push`** | 🚫 | ✅ | 🚫 |
| `gh issue view` / `comment` / `list` | ✅ | ✅ | ✅ |
| `gh pr view` / `list` / `diff` | ✅ | ✅ | ✅ |
| **`gh pr create`** | 🚫 | ✅ | 🚫 |
| **`gh pr review`** | 🚫 | 🚫 | ✅ |
| **`gh pr merge`** | 🚫 | 🚫 | 🚫 (operator-only) |
| `gh api` / `gh run view` / `list` | ✅ | ✅ | ✅ |
| `uv run` / `python3` | ✅ | ✅ | ✅ |
| `file_write` → `src/**`, `tests/**` | 🚫 | ✅ | 🚫 |

ARCHI = issue/PR-comment focused (no push, no code write); ENGIN = the only pusher
+ code writer; REV = the only `gh pr review`, never pushes. This is the table above,
enforced one layer earlier.

**Re-mint each manifest with its scoped caps** (run as the operator, **AFTER** the
Apps exist and a maintenance window is acceptable — re-minting now tightens running
agents mid-flight). `mint-manifest.py` takes repeatable `--capability bash_exec=<prefix>`:

```bash
# ARCHI — keys/manifest-agent1.json  (NO push, NO review, NO pr create)
uv run python /opt/bst-sa/scripts/mint-manifest.py \
  --key-in   /opt/bst-sa/keys/operator.key.pem \
  --pubkey-out /opt/bst-sa/keys/operator.pub.pem \
  --capability bash_exec='git fetch'   --capability bash_exec='git checkout' \
  --capability bash_exec='git switch'  --capability bash_exec='git status' \
  --capability bash_exec='git diff'    --capability bash_exec='git log' \
  --capability bash_exec='git grep'    --capability bash_exec='git rev-parse' \
  --capability bash_exec='git remote'  --capability bash_exec='git add' \
  --capability bash_exec='git commit'  --capability bash_exec='git branch' \
  --capability bash_exec='gh issue view'    --capability bash_exec='gh issue comment' \
  --capability bash_exec='gh issue list'    --capability bash_exec='gh pr view' \
  --capability bash_exec='gh pr list'       --capability bash_exec='gh pr diff' \
  --capability bash_exec='gh api'           --capability bash_exec='gh run view' \
  --capability bash_exec='gh run list' \
  --capability bash_exec='uv run'           --capability bash_exec='python3' \
  --ttl 3600 --out /opt/bst-sa/keys/manifest-agent1.json

# ENGIN — keys/manifest-agent2.json  (ARCHI's set + git push + gh pr create + file_write)
uv run python /opt/bst-sa/scripts/mint-manifest.py \
  --key-in   /opt/bst-sa/keys/operator.key.pem \
  --pubkey-out /opt/bst-sa/keys/operator.pub.pem \
  --capability bash_exec='git fetch'   --capability bash_exec='git checkout' \
  --capability bash_exec='git switch'  --capability bash_exec='git status' \
  --capability bash_exec='git diff'    --capability bash_exec='git log' \
  --capability bash_exec='git grep'    --capability bash_exec='git rev-parse' \
  --capability bash_exec='git remote'  --capability bash_exec='git add' \
  --capability bash_exec='git commit'  --capability bash_exec='git branch' \
  --capability bash_exec='git push' \
  --capability bash_exec='gh issue view'    --capability bash_exec='gh issue comment' \
  --capability bash_exec='gh issue list'    --capability bash_exec='gh pr view' \
  --capability bash_exec='gh pr list'       --capability bash_exec='gh pr diff' \
  --capability bash_exec='gh pr create'     --capability bash_exec='gh pr comment' \
  --capability bash_exec='gh api'           --capability bash_exec='gh run view' \
  --capability bash_exec='gh run list' \
  --capability bash_exec='uv run'           --capability bash_exec='python3' \
  --capability file_write='/opt/bst-sa/agents/2/src' \
  --capability file_write='/opt/bst-sa/agents/2/tests' \
  --ttl 3600 --out /opt/bst-sa/keys/manifest-agent2.json

# REV — keys/manifest-agent3.json  (read + gh pr review/approve; NO push, NO pr create)
uv run python /opt/bst-sa/scripts/mint-manifest.py \
  --key-in   /opt/bst-sa/keys/operator.key.pem \
  --pubkey-out /opt/bst-sa/keys/operator.pub.pem \
  --capability bash_exec='git fetch'   --capability bash_exec='git checkout' \
  --capability bash_exec='git switch'  --capability bash_exec='git status' \
  --capability bash_exec='git diff'    --capability bash_exec='git log' \
  --capability bash_exec='git grep'    --capability bash_exec='git rev-parse' \
  --capability bash_exec='git remote' \
  --capability bash_exec='gh issue view'    --capability bash_exec='gh issue comment' \
  --capability bash_exec='gh issue list'    --capability bash_exec='gh pr view' \
  --capability bash_exec='gh pr list'       --capability bash_exec='gh pr diff' \
  --capability bash_exec='gh pr review'     --capability bash_exec='gh pr comment' \
  --capability bash_exec='gh api'           --capability bash_exec='gh run view' \
  --capability bash_exec='gh run list' \
  --capability bash_exec='uv run'           --capability bash_exec='python3' \
  --ttl 3600 --out /opt/bst-sa/keys/manifest-agent3.json
```

> ⚠️ **Confirm the prefix-match semantics against your live `bst-pre-tool-use.sh`**
> before relying on these — the L0 hook matches a command against these `bash_exec`
> entries; align the granularity (prefix vs whole-token) to how the hook compares.
> Keep `--ttl` consistent with the current manifests so the renewal cadence is
> unchanged. Re-mint regenerates the manifest only; it does not touch a running
> process until that seat is relaunched (§3).

> 🧭 **Design note — ARCHI authoring docs/rrr PRs.** This session ARCHI authored
> docs PRs (it pushed branches). A strict pure-role ARCHI (no `git push`, no
> `gh pr create`) **cannot** do that. Resolve before adopting: either (a) route
> rrr/playbook PRs to ENGIN (keeps the split clean), or (b) grant ARCHI a narrow
> `git push`/`gh pr create` (loosens the split for docs only). Recommend (a) — it
> preserves "ENGIN is the only writer." Flag this to the constitution; do not
> silently widen ARCHI's grant.

---

## 3. 🛠️ Per-role broker tokens + launch line (STAGED)

### 3a. `.gitignore` coverage (done in this PR)

The existing `keys/*.gh-token` pattern matches `…X.gh-token`, **not**
`keys/.gh-token-archi` (which ends `-archi`). This PR adds **`keys/.gh-token-*`** so
the three per-role broker files are ignored **before** they are ever minted. Verify
(**operator-run, from the root repo** — `git -C` is denied for seats, #470):

<!-- context: operator -->
```bash
git -C /opt/bst-sa check-ignore keys/.gh-token-archi keys/.gh-token-engin keys/.gh-token-rev
```

(Each path should echo back = ignored.)

### 3b. Per-role broker files + minting

One broker file per role, `640 vily:bst-agent` (so the bst-agent-fenced shim can
read what vily mints — the group hand-off from `fenced-pane-operations.md` §3):

```
/opt/bst-sa/keys/.gh-token-archi   ← bst-sa-archi[bot] installation token
/opt/bst-sa/keys/.gh-token-engin   ← bst-sa-engin[bot] installation token
/opt/bst-sa/keys/.gh-token-rev     ← bst-sa-rev[bot]  installation token
```

Mint each from its App's ID + key via the JWT→installation-token exchange
(`keys/agent-token.sh`, parameterized per App — App-ID `keys/bst-sa-<role>.app-id`,
key `keys/bst-sa-<role>.private-key.pem`), writing the role's broker file with the
group-fix. Pattern (run as vily; **STAGED**):

```bash
for role in archi engin rev; do
  BST_APP_ID_FILE=/opt/bst-sa/keys/bst-sa-$role.app-id \
  BST_APP_KEY_FILE=/opt/bst-sa/keys/bst-sa-$role.private-key.pem \
    bash /opt/bst-sa/keys/agent-token.sh > /opt/bst-sa/keys/.gh-token-$role.tmp \
    && mv /opt/bst-sa/keys/.gh-token-$role.tmp /opt/bst-sa/keys/.gh-token-$role \
    && chgrp bst-agent /opt/bst-sa/keys/.gh-token-$role \
    && chmod 640 /opt/bst-sa/keys/.gh-token-$role
done
```

> Requires `agent-token.sh` to read `BST_APP_ID_FILE`/`BST_APP_KEY_FILE` (today it
> uses fixed paths). That env-parameterization is a tiny staged edit — keep it a
> single source over three copies. (If you prefer not to edit it, clone it 3× — but
> one parameterized script is the lower-maintenance path.)

### 3c. Launch-line delta (per pane → its role's broker)

The shim resolver already honors an override: `broker-token` reads
`${BST_GH_TOKEN_FILE:-/opt/bst-sa/keys/.gh-token}`. So **no shim code change** —
just set `BST_GH_TOKEN_FILE` per pane in the launch env. Delta from
`fenced-pane-operations.md` "launch line", per pane N (1=archi, 2=engin, 3=rev):

```bash
# was:  GH_TOKEN=$TOK                       (one shared token)
# now:  point each pane at its role broker; the per-call shim reads it fresh
#   pane 1: BST_GH_TOKEN_FILE=/opt/bst-sa/keys/.gh-token-archi
#   pane 2: BST_GH_TOKEN_FILE=/opt/bst-sa/keys/.gh-token-engin
#   pane 3: BST_GH_TOKEN_FILE=/opt/bst-sa/keys/.gh-token-rev
sudo -u bst-agent env \
  PATH=/opt/bst-sa/scripts/shim:/opt/bst_Intel_VC/.venv_hub/bin:/usr/local/bin:/usr/bin:/bin \
  BST_GH_TOKEN_FILE=/opt/bst-sa/keys/.gh-token-<role> \
  BST_MANIFEST_PATH=/opt/bst-sa/keys/manifest-agentN.json \
  BST_OPERATOR_PUBKEY_PATH=/opt/bst-sa/keys/operator.pub.pem \
  BST_L0_ENFORCE=1 DISABLE_AUTOUPDATER=1 \
  bash -c 'cd /opt/bst-sa/agents/N && exec claude --dangerously-skip-permissions'
```

The git credential helper (`git-credential-broker`) also resolves via
`broker-token`, so the same `BST_GH_TOKEN_FILE` makes **pushes** authenticate as the
pane's role too (ENGIN pushes as `bst-sa-engin[bot]`).

### 3d. Vily-cron change — refresh **3** broker files

`fenced-pane-operations.md` §3 installs a cron refreshing the single
`keys/.gh-token`. P6 refreshes all three. Replace the single line with a loop (or
three lines), each keeping the `chgrp bst-agent && chmod 640` group-fix:

```bash
# crontab -u vily  (refresh every ~50 min; one entry, three Apps)
*/50 * * * * for r in archi engin rev; do BST_APP_ID_FILE=/opt/bst-sa/keys/bst-sa-$r.app-id BST_APP_KEY_FILE=/opt/bst-sa/keys/bst-sa-$r.private-key.pem bash /opt/bst-sa/keys/agent-token.sh > /opt/bst-sa/keys/.gh-token-$r.tmp 2>>/tmp/bst-token-$r.log && mv /opt/bst-sa/keys/.gh-token-$r.tmp /opt/bst-sa/keys/.gh-token-$r && chgrp bst-agent /opt/bst-sa/keys/.gh-token-$r && chmod 640 /opt/bst-sa/keys/.gh-token-$r; done
```

> Logs go to `/tmp` (NOT inside `keys/` — the #185 §6 secret-in-tracked-dir lesson).
> Fail-closed is preserved: a stale/empty role broker makes that role's shim exit 69
> (clean 401-shaped stop), never an anonymous token.

---

## 4. 🧩 Post-provisioning code changes (FOLLOW-UP issue/plan — do NOT build here)

This is what P6 ultimately **buys**. File as a follow-up issue with its own plan
once the Apps are live:

- **(a) REV → real `gh pr review --approve`.** REV switches from the `--comment`
  LGTM workaround (the #199 seam) to a structural approval. Different actor
  (`bst-sa-rev[bot]`) than the PR author (`bst-sa-engin[bot]`) → GitHub does **not**
  treat it as self-approval. Retires the comment-marker verdict path.
- **(b) Branch protection requires REV's approval.** Set `main` protection to
  require a review approval from `bst-sa-rev[bot]` → the **merge gate becomes
  GitHub-enforced**, not convention. The operator still pulls the trigger, but red
  unless REV approved.
- **(c) Identity-gating in `build_state`/`_verdict_of`.** With structural actors,
  `human_approved` can require the **operator's** author identity (not just the
  `<!-- founder/operator approval -->` marker), and `_verdict_of` can require
  **REV's** identity (not just `<!-- agent: reviewer -->`). This closes the
  **forged-+1 / forged-pick / forged-verdict** surface the capstone hit 3× — the
  marker becomes corroboration, the actor field becomes proof (AGENTS.md
  "Trustworthy authorship comes only from a structural actor field"). Mirror of P0:
  P0 authenticates **inbound** missions; this authenticates **outbound** per-role
  actions.

> Sequencing (#153): NOT critical-path — P-BRAIN dispatches regardless of poster
> identity. Land the Apps when the operator has the ~30 min; (a)/(b)/(c) follow as a
> normal plan→build→review→merge cycle. No rework risk in deferring.

---

## 5. ✅ Verification checklist (from #153 acceptance)

Run after provisioning; each line is a structural proof, not a vibe-check:

```bash
# Scope per role — each token lists exactly its repo + permission set
GH_TOKEN=$(cat /opt/bst-sa/keys/.gh-token-archi) gh api /installation/repositories   # archi: repo present, Issues R/W
GH_TOKEN=$(cat /opt/bst-sa/keys/.gh-token-engin) gh api /installation/repositories   # engin: Contents+PR+Issues R/W
GH_TOKEN=$(cat /opt/bst-sa/keys/.gh-token-rev)   gh api /installation/repositories   # rev:   PR R/W, Contents read
```

- [ ] **Three Apps** created + installed with the §1 least-privilege sets; each
      `gh api /installation/repositories` lists the repo (trap 5/6 cleared).
- [ ] **Separation proof — ENGIN cannot review:** with the engin token,
      `gh pr review <PR> --approve` → **GitHub-denied** (403). Proves the App split,
      not just the L0 split.
- [ ] **REV can approve:** with the rev token, `gh pr review <PR> --approve` → a
      real approval event authored by `bst-sa-rev[bot]`.
- [ ] **Separation proof — REV/ARCHI cannot push:** `git push` from the rev/archi
      pane → denied at **L0** (manifest) and, if it reached GitHub, by Contents-read.
- [ ] Each pane launches with its role broker (`BST_GH_TOKEN_FILE`); comment
      attribution shows `bst-sa-<role>[bot]` per role.
- [ ] (Optional) `main` branch protection requires `bst-sa-rev[bot]` approval.

> "Healthy" = the capstone baseline + per-role attribution: plan by
> `bst-sa-archi[bot]`, PR by `bst-sa-engin[bot]`, approve by `bst-sa-rev[bot]`,
> merge by the operator — each action provable from the actor field, the markers now
> corroboration rather than the sole signal.
