<!--
ADR convention (MADR-lite — Markdown Any Decision Records, trimmed).
File: docs/adr/NNNN-kebab-title.md, with NNNN a zero-padded sequential number.
Sections: Title · Status · Context · Decision · Consequences (plus any
decision-specific sections, e.g. trigger criteria). Status vocabulary:
Proposed / Accepted / Superseded by ADR-NNNN. This preamble is the
self-documenting format spec for ADR-0002+; the index lives in README.md.
-->

# ADR-0007: Platform — Stay on GitHub vs Migrate to Self-hosted Gitea

**Status:** Proposed  
**Date:** 2026-06-27  
**Deciders:** SARCHI  
**Context trigger:** GitHub Actions billing blocked on bstBizEra org (CI cannot run)

---

## Context

### The immediate problem

GitHub Actions billing is blocked on the `bstBizEra` org. CI cannot run,
blocking PR merges and the entire agent loop. Workarounds are in place:

- `gh api` file-upload route works for code pushes
- MCP GitHub tool (issue/PR operations) is unaffected
- `git push` HTTPS auth now works via credential broker
  (`/opt/bst-sa/scripts/shim/git-credential-broker`)

The billing block is a payment account issue, not a GitHub product limitation.
The billing account can be updated independently of any platform decision.

### Why this decision is needed

The billing outage creates pressure to evaluate whether self-hosted Gitea
would eliminate the dependency on paid GitHub Actions. This ADR documents the
trade-offs and makes an explicit platform commitment rather than drifting
toward either option by default.

---

## Decision

**Stay on GitHub.** Fix the billing account. Add one self-hosted GitHub
Actions runner as a CI fallback for billing-gap resilience.

---

## Options Considered

### Option A — Stay on GitHub (chosen)

Fix the billing block (update payment method or switch to a paid plan with
clear billing). Optionally add a self-hosted runner to decouple CI from
GitHub's billing-metered runners.

**Cost:**
- GitHub Free: public repos have unlimited Actions minutes; private repos get
  2,000 min/month free on Free tier, 3,000 min/month on Team ($4/user/mo).
- A single bstBizEra developer + 3 agent seats ≈ $16-20/month on Team tier,
  which restores unlimited-PR CI.
- Self-hosted runner: zero GitHub billing for Actions minutes when the runner
  handles the job; runner host cost is the existing dev machine (already
  paid).

**CI/CD compatibility:** Full. All existing `.github/workflows/ci.yml` steps
run unchanged on a self-hosted runner. GitHub Actions marketplace actions
(ruff, pytest, uv) all work. No migration of workflow YAML.

**Migration effort + risk:** Zero migration. The billing fix is an account
action, not a code change. Adding a self-hosted runner requires one shell
command on the host and one `runs-on: [self-hosted]` change (or a
matrix/label approach to fall back to self-hosted when hosted runners
are unavailable).

**DNS/domain impact:** None. All remote URLs, clone paths, and webhook
targets remain `github.com/bstBizEra/bst-sa`.

**Team workflow disruption:** None. `gh` CLI, MCP GitHub tool, credential
broker, and all existing agent scripts continue working.

**Fallback options:**
- If GitHub has another billing outage: self-hosted runner continues CI
  uninterrupted.
- If GitHub itself is unavailable: the self-hosted runner cannot reach the
  GitHub API to report job status, so CI is still blocked — but this is a
  p999 event, not a billing issue.

---

### Option B — Migrate to self-hosted Gitea

Replace GitHub with a self-hosted Gitea instance. Run Gitea Actions (GitHub
Actions-compatible runner) on the same host.

**Cost:**
- Gitea server: zero software cost (MIT licensed).
- Host: VPS or on-prem machine. A DigitalOcean droplet adequate for Gitea
  (2 vCPU, 2 GB RAM) costs ~$12/month. Storage for repos + runner cache:
  additional volume.
- Total infra cost: comparable to GitHub Team tier, but with operational
  overhead instead of managed service.
- Hidden cost: migration engineering time (½ day repo + 2–3 days scripts + 1–3 weeks MCP PR-ops gap, see below).

**CI/CD compatibility:** Gitea Actions uses the same YAML syntax as GitHub
Actions, but the compatibility is not 100%:
- Most `uses: actions/checkout@v4`-style actions work via the `act` runner.
- Some Actions marketplace actions fail silently on Gitea (API differences
  in GITHUB_TOKEN scope, environment variables).
- `gh` CLI does not work with Gitea's API (Gitea has its own `tea` CLI).
  Every `gh issue`, `gh pr`, `gh api` call in the codebase breaks.
- The MCP GitHub tool (`mcp__github__*`) is GitHub-API-specific. Official
  Gitea MCP support exists via `gitea/gitea-mcp` (gitea.com/gitea/gitea-mcp);
  a third-party server (`amonstack/gitea_mcp`, npm, Jun 2026) covers
  issues/labels/milestones/comments. However, neither server covers the
  operations SARCHI relies on: `push_files`, `create_pull_request`,
  `merge_pull_request`, `create_branch`, `get_file_contents`. This PR-ops
  gap is the real migration blocker — it would require extending
  `gitea/gitea-mcp` or a custom bridge until upstream coverage improves.
- The credential broker (`git-credential-broker`) is GitHub-auth-specific.
  Gitea uses PAT-based API tokens — no hourly JWT rotation, no GitHub App
  installation flow. Rewriting the broker for Gitea is simpler than GitHub
  Apps auth.

**Migration effort + risk:**

| Task | Estimate | Risk |
|------|----------|------|
| Mirror all repos, branches, PRs, issues, labels | **~½ day** | Low — Gitea’s built-in migration wizard pulls from GitHub directly (issues, PRs, labels, milestones, wiki); threads preserved |
| Rewrite credential broker for Gitea auth | 1–2 days | Low — Gitea PAT tokens are simpler than GitHub Apps (no hourly JWT rotation, no installation token flow) |
| Replace `gh` CLI calls (gh issue, gh pr, gh api) across all scripts | 2–3 days | High — many call sites; `tea` CLI has different flag conventions and JSON output shapes |
| Bridge MCP PR-ops gap (`push_files`, `create_pull_request`, `create_branch`, `get_file_contents`) | 1–3 weeks (**unknown**) | High — official `gitea/gitea-mcp` exists but lacks these ops; SARCHI’s file/PR workflow is blocked until bridged or patched upstream |
| Update CI workflow YAML for Gitea Actions quirks | 2–3 days | Low–Medium |
| Provision and harden the Gitea host (SSL, backups, monitoring) | 1–2 days | Medium — ops burden permanently added |
| **Total** | **~½ day (repo) + 2–3 days (scripts) + 1–3 weeks (MCP blocker, unknown)** | **High — gated on MCP PR-ops gap** |

Risk profile: the MCP PR-ops gap is the dominant unknown. The repo import
(½ day) and script rewrites (2–3 days) are bounded; the MCP gap is not.
Until `gitea/gitea-mcp` covers file and PR operations, SARCHI cannot
delegate agent file pushes or PR creation — the core agent loop is broken.

**Bot identity comparison:**

| Aspect | GitHub (current) | Gitea |
|--------|-----------------|-------|
| Auth mechanism | GitHub Apps — JWT mint + hourly installation token rotation | PAT-based API tokens — no rotation, no app registration |
| Token lifetime | 1 hour (installation token) | Configurable, no forced rotation |
| Credential broker complexity | High — JWT signing, app ID, installation ID, token cache | Low — static PAT, simple `Authorization: token <PAT>` header |
| Agent seat setup | Register app, grant installation per repo | Create PAT per agent user, store in env |

Gitea’s PAT model is **simpler** than GitHub Apps for agent seats: no hourly
rotation, no JWT minting, no installation ID lookup. The credential broker
rewrite is bounded at 1–2 days rather than being a risk multiplier.

**DNS/domain impact:** All remote URLs change from `github.com/bstBizEra/bst-sa`
to `gitea.<domain>/...`. Every local clone, every script with a hardcoded
remote URL, and every webhook registration must be updated. Without a
registered domain and valid TLS cert, the self-hosted Gitea cannot be reached
from CI runners or external tools.

**Team workflow disruption:** Severe. The `gh` CLI is the primary GitHub
interface for all agent seats. Replacing it with `tea` (Gitea CLI) means:
- Different flag conventions
- Different JSON output shapes (all `gh ... --json` parsers break)
- All AGENTS.md tooling references become stale
- MCP file/PR operations broken until the `gitea/gitea-mcp` PR-ops gap is bridged

**Fallback options from Gitea:** Migrating back from Gitea to GitHub is
harder than migrating to Gitea, because Gitea does not have a GitHub-export
format. A round-trip would require re-mirroring with additional tooling.

---

### Option C — GitHub + self-hosted runner only (hybrid, subcase of A)

Keep all GitHub services (API, PRs, issues, MCP) but run all CI on a
self-hosted runner, eliminating Actions billing entirely. This is the
fallback path described in Option A and is trivially reversible (remove the
`runs-on: [self-hosted]` label to return to GitHub-hosted runners).

This is structurally identical to Option A with the runner already deployed
rather than on-standby. Included in A's analysis.

---

## Consequences

### Positive (Option A)

- **Zero disruption.** All tooling, scripts, MCP integrations, and agent
  workflows continue unchanged.
- **CI unblocked in hours.** Billing fix + optional self-hosted runner
  registration is a one-afternoon task. CI is running again before any Gitea
  evaluation could even be scoped.
- **Self-hosted runner as durable insurance.** A single registered runner on
  the dev machine permanently decouples CI execution cost from GitHub's metered
  runners. Future billing gaps do not stop CI.
- **GitHub ecosystem retained.** Dependabot security alerts, GitHub Actions
  marketplace, MCP GitHub tool, `gh` CLI, credential broker — all intact.

### Negative / risks (Option A)

- **GitHub platform dependency continues.** If GitHub has a prolonged outage
  or changes pricing dramatically, the team is exposed. Mitigation: the
  self-hosted runner + local-mirror posture reduces this; a future Gitea
  evaluation is always open.
- **Billing requires active management.** The billing account must stay healthy.
  Add billing alerts to prevent future silent blocks.

### Why Option B is rejected

The immediate trigger (billing block) is fixable in hours at the account
level. Trading an unknown MCP gap window (1–3 weeks) plus permanent
operational overhead for a problem that resolves in one afternoon is
disproportionate. The decisive factors:

1. **MCP PR-ops gap blocks SARCHI’s core workflow.** Official (`gitea/gitea-mcp`)
   and third-party (`amonstack/gitea_mcp`) Gitea MCP servers exist but neither
   covers `push_files`, `create_pull_request`, `create_branch`, or
   `get_file_contents`. The gap duration is unknown (1–3 week estimate). Until
   it closes, SARCHI cannot delegate file pushes or PR creation — the agent
   loop is broken for its most critical operations.
2. **`gh` CLI replacement cost is real.** Every agent script uses `gh`; `tea`
   is not a drop-in replacement (different flag conventions, different JSON
   output shapes). 2–3 days of script rewrites plus ongoing drift.
3. **The billing problem is not a GitHub-structural problem.** It is an account
   administration failure. Migrating platforms to avoid a payment update is
   over-engineered.
4. **Gitea self-hosting adds permanent ops burden** (server maintenance, SSL
   renewal, backup, upgrade path) not offset by cost savings at the current
   team size.

Note: the repo migration itself (½ day via Gitea’s wizard) and the credential
broker rewrite (1–2 days, PAT tokens are simpler than GitHub Apps) are no
longer significant blockers. The MCP PR-ops gap is the sole decisive factor.

---

## Implementation — Option A

### Immediate (resolve billing block)

1. Update payment method on `bstBizEra` GitHub org billing settings.
2. Verify Actions minutes restored: trigger a manual workflow run.
3. Add billing email alert at 80% of monthly quota.

### Short-term (CI billing resilience)

Register a self-hosted runner on the dev host:

```bash
# On the dev machine (one-time):
mkdir actions-runner && cd actions-runner
curl -sL https://github.com/actions/runner/releases/download/vX.Y.Z/\
actions-runner-linux-x64-X.Y.Z.tar.gz | tar xz
./config.sh --url https://github.com/bstBizEra/bst-sa \
             --token <registration-token>
./run.sh &   # or install as a systemd service
```

Add a fallback label to the CI workflow:

```yaml
# .github/workflows/ci.yml
jobs:
  test:
    runs-on: ${{ vars.CI_RUNNER || 'ubuntu-latest' }}
```

Setting `CI_RUNNER=self-hosted` as an Actions variable activates the
self-hosted runner without a code change. Clearing it falls back to
GitHub-hosted runners.

---

## Out of Scope (ADR-0007)

- Gitea as a **standalone BST development platform** (bstGitea project — tracked separately; localhost-first then cloud, separate from bstAH)
- Multi-repo mirroring strategy
- GitHub → Gitea migration tooling
- Per-issue rate-limit budgeting for self-hosted runner jobs
