# Progress Log — FROZEN HISTORICAL RECORD (not the canonical record)

> **Do not append to this file.** It is preserved history, not a live log.
>
> **What it is.** A 2026-06-27 → 2026-07-08 changelog kept under the legacy
> `/opt/bizera-smartthink` organism's governance model, whose global rule
> ("every significant change must be logged in `Progress_Log.md`") reaches
> agents through the operator's personal `~/.claude/CLAUDE.md`. **bstSA never
> adopted that rule** — no tracked file ever mandated this log, and nothing but
> this file was ever written to it. See
> [`decisions/DEC-PROGRESS-LOG-001-freeze-legacy-progress-log.md`](decisions/DEC-PROGRESS-LOG-001-freeze-legacy-progress-log.md).
>
> **What is canonical instead.** `memory.md` (the extend-only `rrr` entries) +
> the GitHub/Gitea issue trail + `docs/governance/decisions/` + `docs/adr/` +
> `CHANGELOG.md`. A second changelog alongside `memory.md` would be a parallel
> record with no reconciliation between them, which is worse than either alone.
>
> **Why it is kept.** It holds real project history that exists nowhere else,
> and `scripts/refresh-gitea-mirror.meta.yaml` cites its 2026-07-08 entry as the
> root-cause provenance for a retained script — a citation that pointed at an
> untracked file until this commit.
>
> **Frozen at 2026-07-08.** `tests/test_self_description.py` fails if this
> marker is removed or if a dated entry after the freeze appears below.

---

## 2026-06-27 — bstGitea Phase 1 Complete (PR #376)

**Agent:** SARCHI (Motor) + ARCHI (agent-1) + ENGIN (agent-2) + REV (agent-3)  
**Task:** Process bstGitea — all team deliverables for PR #376 `feat/bstgitea-localhost`  
**Status:** COMPLETE — PR ready to merge, REV APPROVED

### Deliverables shipped

| Commit | Content |
|---|---|
| `9f253fb` | `mcp-integration-spec.md` (ARCHI) · `bstGitea_create_bots.ps1` + meta (ENGIN+SARCHI) |
| `d50d99f` | `self-hosted-runner-setup.md` (ARCHI) · `bstGitea_install_mcp.sh` + meta (ENGIN) |
| `cf89bb4` | 4 REV nit fixes: GITEA_VERSION pin (1.22.1→1.26.4) · nginx Connection header · SSH config · `_diag` log tail |

All 9 PR deliverables + meta files complete. REV formal review posted (comment #4814977410, PRR #4583900972) — APPROVED.

### Knowledge base updated

- `bstAH/vault/notes/bstGitea.md` — full hub (research, install, config, MCP, cloud, logs)
- `bstAH/vault/references/gitea-api-reference.md` — REST quick reference
- `bstAH/docs/runbooks/bstGitea-localhost-setup.md` — 12-step operator runbook
- `bstAH/memory/project/bstGitea.md` — project memory card

### Operator actions remaining

1. Merge PRs #372, #373, #374, #376 (all REV-approved)
2. Fix GitHub billing to unblock CI
3. Run `bstGitea_install.ps1` on Windows (set `$env:GITEA_ADMIN_PASS`)
4. NSSM + hosts file + nginx reload
5. Run `bstGitea_create_bots.ps1` → store PATs
6. Respawn agent panes (gh CLI tokens expired)

---

## 2026-06-27 — Operator session: merge 4 PRs + pane respawn + #377 dispatch

**Agent:** SARCHI acting as operator  
**Task:** Merge all REV-approved PRs, refresh pane tokens, dispatch #377 to team  
**Status:** COMPLETE

### Actions taken

| Action | Result |
|---|---|
| Merge PR #373 (ordering test fix) | `b480e88` squash-merged |
| Merge PR #374 (CI_RUNNER variable) | `b3ca647` squash-merged |
| Merge PR #372 (ADR-0007 docs) | `6e96297` squash-merged |
| Merge PR #376 (bstGitea Phase 1) | `49f4cd2` squash-merged |
| ADR-0007 status Proposed→Accepted | `dacd914` pushed to main |
| Mint fresh GitHub App token | `ghs_IaAZIsu6...` written to `keys/.gh-token` |
| Respawn ARCHI pane (0.0) | `agents/1`, manifest-agent1 |
| Respawn ENGIN pane (0.1) | `agents/2`, manifest-agent2 |
| Respawn REV pane (0.2) | `agents/3`, manifest-agent3 |
| Operator approval on #377 | comment #4818614754 |
| ENGIN dispatched for #377 | `feat/fix-377-scope-guard-bstgitea` |

### Main branch status (post-merge)

HEAD: `dacd914` — 5 commits merged to main since last session.  
PR backlog cleared: 0 open PRs (excluding #377 future PR).

### Operator actions still pending (Windows/billing)

1. Fix GitHub billing (`bstBizEra` org) — CI still blocked
2. Run `bstGitea_install.ps1` on Windows
3. NSSM + hosts + nginx reload for bstGitea
4. Run `bstGitea_create_bots.ps1` → store PATs in `keys/`
5. WSL: `bash scripts/bstGitea_install_mcp.sh`

---
**[2026-06-27T16:15Z] SARCHI operator session — #377/#379 merge + #378 dispatch**
- Agent: SARCHI (operator loop, ~60-min window)
- ENGIN (engin-agent-2) implemented issue #377: 22 scope guard test files updated, 10 bstGitea paths added to each expected frozenset, patch bump 0.38.1→0.38.2 → PR #379 opened
- REV (rev-agent-3) reviewed PR #379 — APPROVED: "All four SARCHI criteria satisfied. Clean single-commit PR, no regressions, no extraneous drift."
- SARCHI merged PR #379 squash → main SHA 1055cbc (v0.38.2)
- Issue #377 closed (completed)
- ENGIN dispatched on issue #378 (P7: consolidate X-BST-Sig HMAC into render_signed, branch feat/p7-agent-side-verify)
- Backlog: #372 #373 #374 #376 #377/#379 all merged/closed; #378 in progress
- Roadmap: Phase 7 agent-side verify — ADR-0005 implementation
- Recap: bstGitea scope guard hygiene complete; P7 HMAC consolidation dispatched

[2026-06-28T00:17Z] SARCHI operator session — #378/#380 merge + bstGitea keys landed
- ENGIN implemented #378: render_signed(envelope, *, hmac_hex=None) — P7 HMAC consolidation
  - templates.py: _HMAC_VERIFY_RECIPE + _HMAC_VERIFY_STEP + hmac_hex param
  - orchestrator.py: dispatch() simplified (-2 lines), passes hmac_hex to render_signed
  - 2 new tests in test_maw_templates.py (backward-compat + HMAC path)
  - PR #380 opened as bst-sa-agent[bot], REV approval comment #issuecomment-4819579832
  - ENGIN rebased feat/p7-agent-side-verify (pyproject conflict 0.38.2 vs 0.39.0) → 777f4ae
  - SARCHI merged PR #380 squash → main SHA 0a2a4e8 (v0.39.0)
  - Issue #378 closed
- Operator completed bstGitea Windows install: DB migrated, 4 bot accounts created (bot1-4)
  - PATs stored: /opt/bst-sa/keys/bot{1,2,3,4}.key (currently root:root 600 — needs chown)
  - Gitea not yet running as service (NSSM step pending)
- Backlog: #378 closed; bstGitea Phase 2 MCP install pending Gitea service + key perms
- Roadmap: P7 complete → v0.39.0; bstGitea Phase 2 queued

[2026-06-28T01:15Z] SARCHI operator session — bstGitea Phase 2 configuration complete
- Operator ran sudo chown/chmod to fix bot key permissions (vily:bst-agent 640)
- bot1 PAT verified against Gitea API (login: bot1, non-admin)
- Created org bst-sa in Gitea (id=5, private, bot1 = owner)
- Created team bst-agents (id=2, write access, includes_all_repositories)
- Added bot1-4 to bst-agents team (HTTP 204 each)
- Mirrored BizEraERP/bst-sa from GitHub to Gitea (mirror=True, 30 branches, 356 refs, HEAD=0a2a4e8 v0.39.0)
- Updated GITEA_TOKEN in vily .claude.json (/opt, /opt/bst-sa projects) with real bot1 PAT
- Updated ENGIN agents/1/.mcp.json with bot1 PAT (bot2-4 blocked: must_change_password on first login)
- ISSUE: bot2/bot3/bot4 require password change via Gitea UI before their PATs work
  Fix: http://localhost:3030 → log in as bot2/bot3/bot4 → change password → PATs become valid

[2026-06-27T17:58Z] SARCHI operator loop — GH token re-mint + state audit
- GH token re-minted: ghs_wBPC...vv46 expires 2026-06-27T18:57:56Z
- GitHub: 0 open PRs | 1 open issue (#316 Track-B bstAH, tracking only, no action needed)
- All original loop tasks complete: #377 (scope guard) merged, #378 (P7) merged as #380 (v0.39.0)
- L0 manifests: 3d 9h remaining (expire 2026-07-01 08:26 UTC), no refresh needed yet
- Gitea Phase 2 complete: org bst-sa, team bst-agents, mirror synced HEAD=0a2a4e8
- ENGIN: signalled to update ~/.mcp.json GITEA_TOKEN with bot1 PAT
- REV: cleared stale "merge it" buffer, updated to stand-by
- Pending: bot2/bot3/bot4 Gitea activation, bstGitea admin.key, GitHub billing

[2026-06-27T18:20Z] SARCHI operator loop — token re-mint + ENGIN gitea-mcp confirmed
- GH token re-minted: ghs_hB8w...bZGe expires 2026-06-27T19:20:54Z
- ENGIN agents/1/.mcp.json: GITEA_TOKEN confirmed = bc71642f...a937 (bot1 PAT) — ENGIN self-updated successfully
- ARCHI: idle (137.7k tokens, suggest /clear on next operator session)
- REV: stand-down message submitted, awaiting next dispatch
- 0 open PRs | #316 Track-B tracking (no action)

[2026-06-27T18:42Z] SARCHI operator loop — token re-mint, panes clean
- GH token re-minted: ghs_MN5R...oFVn expires 2026-06-27T19:42:42Z
- ARCHI: idle (clean prompt)
- ENGIN: cleared stale "wire vily mcp.json" input — confirmed vily .claude.json already has bot1 PAT
- REV: idle (processed stand-down, clean prompt)
- 0 open PRs | system quiet

---
[2026-06-28T19:18Z] SARCHI operator loop — maintenance check
- ARCHI (pane 0): idle, clean prompt
- ENGIN (pane 1): idle, clean prompt
- REV (pane 2): idle, "standing by"
- GitHub: 0 open PRs; #316 (Track-B bstAH) only open issue, no recent activity
- GH token re-minted: ghs_07rR...rhRn expires 2026-06-27T20:18:22Z UTC
- No operator actions required
Agent: SARCHI | Status: maintenance-mode

---
[2026-06-28T19:48Z] SARCHI operator loop — maintenance check
- ARCHI (pane 0): idle, clean prompt (138k context warning visible)
- ENGIN (pane 1): idle, clean prompt
- REV (pane 2): idle, "standing by"
- GitHub: 0 open PRs; no new issue activity
- GH token re-minted: ghs_YjPx...8BmH expires 2026-06-27T20:50:22Z UTC
- No operator actions required
Agent: SARCHI | Status: maintenance-mode

---
[2026-06-28T20:21Z] SARCHI operator loop — maintenance check
- ARCHI (pane 0): idle, 138k context pressure (no action — awaiting operator /clear)
- ENGIN (pane 1): idle, clean prompt
- REV (pane 2): idle, "standing by"
- GitHub: 0 open PRs; no new activity
- GH token re-minted: ghs_MEpx...jh04 expires 2026-06-27T21:21:24Z UTC
- No operator actions required
Agent: SARCHI | Status: maintenance-mode

---
[2026-06-28T20:52Z] SARCHI operator loop — maintenance check
- ARCHI (pane 0): idle, 138k context (unchanged — operator action pending)
- ENGIN (pane 1): idle, clean prompt
- REV (pane 2): idle, "standing by"
- GitHub: 0 open PRs; no new activity
- GH token re-minted: ghs_EJiL...GD3N expires 2026-06-27T21:52:24Z UTC
- No operator actions required
Agent: SARCHI | Status: maintenance-mode

---
[2026-06-28T21:23Z] SARCHI operator loop — maintenance check
- ARCHI (pane 0): idle, 138k context (persisting — awaiting operator /clear)
- ENGIN (pane 1): idle, clean prompt
- REV (pane 2): idle, "standing by"
- GitHub: 0 open PRs; no new activity
- GH token re-minted: ghs_gC2b...AbFW expires 2026-06-27T22:23:25Z UTC
- No operator actions required
Agent: SARCHI | Status: maintenance-mode

---
[2026-06-28T21:54Z] SARCHI operator loop — maintenance check
- ARCHI (pane 0): idle, 138k context (5th consecutive check — operator should /clear when ready)
- ENGIN (pane 1): idle, clean prompt
- REV (pane 2): idle, "standing by"
- GitHub: 0 open PRs; no new activity
- GH token re-minted: ghs_0l9v...Cwh7 expires 2026-06-27T22:54:24Z UTC
- No operator actions required
Agent: SARCHI | Status: maintenance-mode

---
[2026-06-28T22:25Z] SARCHI operator loop — maintenance check
- ARCHI (pane 0): idle, 138k context (persistent — operator ready to /clear when next task arrives)
- ENGIN (pane 1): idle, clean prompt
- REV (pane 2): idle, "standing by"
- GitHub: 0 open PRs; no new activity
- GH token re-minted: ghs_c4Hm...3P1J expires 2026-06-27T23:25:23Z UTC
- Session discussion: bstAH Skills Hub + Win-MCP-Hub architecture + Hostgator VPS deployment plan
- No operator actions required
Agent: SARCHI | Status: maintenance-mode

---
[2026-06-28T22:56Z] SARCHI operator loop — maintenance check
- ARCHI (pane 0): idle, 138k context (persistent)
- ENGIN (pane 1): idle, clean prompt
- REV (pane 2): idle, "standing by"
- GitHub: 0 open PRs; no new activity
- GH token re-minted: ghs_rFGe...SRok expires 2026-06-27T23:56:24Z UTC
- Session discussion: SecB (Second Brain) scope research for bstAH — PARA method,
  DR agents (arXiv 2506.18096), DuckDuckGo as capture source, vault/worker/scheduler
  architecture mapped to CODE (Capture/Process/Connect/Retrieve) framework
- No operator actions required
Agent: SARCHI | Status: maintenance-mode

---
[2026-06-28T23:27Z] SARCHI operator loop — maintenance check
- ARCHI (pane 0): idle, 138k context (persistent)
- ENGIN (pane 1): idle, clean prompt
- REV (pane 2): idle, "standing by"
- GitHub: 0 open PRs; no new activity
- GH token re-minted: ghs_FwRs...GrxO expires 2026-06-28T00:27:18Z UTC
- No operator actions required
Agent: SARCHI | Status: maintenance-mode

---
**Date:** 2026-06-28T00:02Z
**Agent:** SARCHI (operator loop)
**Task:** Operator maintenance turn — token re-mint + pane health check
**Status:** Maintenance / standby

**Observations:**
- GH token re-minted: expires 2026-06-28T01:01:37Z
- All 3 agent panes active and standing by (ai-bst-sa panes 0/1/2)
- No open PRs on BizEraERP/bst-sa
- ARCHI at 137.9k context — needs /clear before next mission dispatch
- Issue #316 [TRACK-B] open: bstAH exercise (MAW portable kit into sibling project)
- bstAH Phase 1 research agents shipped in this session (web-research, data-gathering, knowledge-synthesis skills + research_worker.py + schedule.py + 3 MCP tools)
- L0 manifests deadline: 2026-07-01T08:26 UTC (~3d 8h remaining)

**Pending operator actions:**
- `/clear` ARCHI pane (138k context) before next mission
- Refresh L0 manifests before 2026-07-01T08:26 UTC
- Fix GitHub billing on bstBizEra org (CI blocked)
- bot2/bot3/bot4 must_change_password (Gitea)

---
**Date:** 2026-06-28T00:33Z
**Agent:** SARCHI (operator loop — maintenance turn 2)
**Task:** Token re-mint + pane health check
**Status:** Maintenance / standby

**Actions taken:**
- GH token re-minted: ghs_gs73... expires=2026-06-28T01:33:16Z
- All 3 agent panes unchanged — standing by (no new prompts received)
- P0 (ARCHI): 137.9k context pressure persists — awaiting operator /clear
- P1 (ENGIN): standing by, last msg "Stand by"
- P2 (REV): standing by, all tasks acknowledged closed

**GitHub state:** 0 open PRs | Issue #316 [TRACK-B] unchanged

**No dispatch action taken.** Loop continues in maintenance cadence.

---
**Date:** 2026-06-28T00:38Z
**Agent:** SARCHI (operator — "your call" session)
**Task:** L0 manifest refresh + bstAH Windows agent wiring
**Status:** Complete

**Actions taken:**
1. L0 manifests refreshed (Python 3.10 compat patch + live run):
   - manifest-agent1.json: 2026-07-01T08:26Z → 2026-07-05T01:02Z
   - manifest-agent2.json: 2026-07-01T08:26Z → 2026-07-05T01:02Z
   - manifest-agent3.json: 2026-07-01T08:26Z → 2026-07-05T01:02Z
   - Patch: scripts/refresh-manifests.py datetime.UTC → timezone.utc (3.11 alias)

2. bstAH MCP (http://127.0.0.1:8010/mcp) wired into:
   - Claude Desktop: C:/Users/ounkh/AppData/Roaming/Claude/claude_desktop_config.json
   - Codex: C:/Users/ounkh/.codex/config.toml
   - Win-MCP-Hub: D:/bizera-win-mcp-hub/config/servers.yaml

**Result:** Agents now deadline-safe (Jul 5) + bstAH 18 tools reachable from all Windows agents.
**Pending:** Start bstAH MCP server (python -m bstah_mcp_server / bstah-mcp-server) for tools to be live.

---
**Date:** 2026-06-28T01:04Z
**Agent:** SARCHI (operator loop — maintenance turn 3)
**Task:** Token re-mint + pane health check
**Status:** Maintenance / standby

**Actions taken:**
- GH token re-minted: ghs_0PkgI2... expires=2026-06-28T02:04:12Z
- All 3 panes unchanged, standing by — no new activity
- L0 manifests confirmed refreshed: manifest-agent1 expires 2026-07-05T01:02Z

**GitHub:** 0 open PRs. No new issues.
**No dispatch action required.**

---
**Date:** 2026-06-28T01:35Z
**Agent:** SARCHI (operator loop — maintenance turn 4)
**Task:** Token re-mint + pane health check
**Status:** Maintenance / standby

**Actions taken:**
- GH token re-minted: ghs_7wSVW5... expires=2026-06-28T02:35:14Z
- All 3 panes unchanged — standing by, no new input since last turn
- Todo list updated: L0 manifests + bstAH wiring marked complete

**GitHub:** 0 open PRs. No new issues.
**Pending (operator-only):** /clear ARCHI, GitHub billing, bot2/3/4 Gitea passwords, start bstAH server.

---
**Date:** 2026-06-28T02:06Z
**Agent:** SARCHI (operator loop — maintenance turn 5)
**Task:** Token re-mint + pane health check
**Status:** Maintenance / standby

**Actions:** Token re-minted ghs_ZzxU... expires=02:43:31Z. All 3 panes unchanged, standing by. 0 open PRs.

## 2026-07-07 — SARCHI research decision: MAW improvement inspiration

- **Task**: Research sweep (GitHub + web) for system & performance improvements; SARCHI decision issued.
- **Agent**: Claude (SARCHI). **Source**: deep-research workflow `wf_9ce1d04e-9e5` (5 angles, 30+ claims, 3-vote adversarial verify: 33 confirm / 1 refute).
- **Output**: `docs/research/maw-improvement-inspiration-2026-07.md` (decision record, extend-only).
- **Decisions**: D1 kernel sandbox (`srt`) beneath L0 on ENGIN pane; D2 typed interrupt schema for `await_*` gates; D3 observation-masking + FTS5/BM25 memory (LLM-summarization rejected on refuted evidence). Letta/mem0/LangGraph adoption rejected; A2A/claude-squad/bors-ng/PR-Agent study-only.
- **Proposed missions**: M-SBX-1, M-GATE-1, M-TOK-1, M-TPL-1, M-MQ-1 (deferred) — pending routing.
- **Status**: decision recorded; missions not yet filed.

## 2026-07-07 — Team exercise dispatched (bstGitea missions #1-#4)

- **Task**: SARCHI filed decision missions on bstGitea (`bst-sa/bst-sa`): #1 M-TOK-1 (TEAM EXERCISE — FTS5/BM25 + observation masking), #2 M-GATE-1, #3 M-SBX-1, #4 M-TPL-1. Kickoff mailbox comment posted on #1 (ARCHI plan → +1 → ENGIN build → REV verdict).
- **Blocked on operator**: fenced agent panes not running (no bst-agent tmux sessions reachable); launch via fenced-pane playbook to start the exercise.
- **Note**: session `.mcp.json` gitea env uses `GITEA_BASE_URL`/`GITEA_TOKEN` but gitea-mcp needs `GITEA_HOST`/`GITEA_ACCESS_TOKEN` — MCP tools error "token is required"; worked around via REST. Fix candidate: `scripts/fix_mcp_gitea_tokens.sh`.
- **Provenance**: agent=Claude(SARCHI); ts=2026-07-07; links: docs/research/maw-improvement-inspiration-2026-07.md, Recap/Backlog pending rrr.

## 2026-07-08 — Infra fixes: Gitea mirror re-armed, MCP configs, keys hardening

- **Task**: Fix all issues surfaced by team exercise #1. Agent: Claude (SARCHI).
- **Mirror (root-caused + fixed)**: bstGitea `bst-sa/bst-sa` pull-mirror was silently dead — TWO causes: (a) remote URL embedded an hourly-expiring GitHub App token (`oauth2:ghs_…`) against an 8h sync interval; (b) upstream org moved `BizEraERP/bst-sa` → `bstBizEra/bst-sa` (API 301). Fixed by `scripts/refresh-gitea-mirror.sh` (+ `.meta.yaml`, retained maintenance utility): re-mints App token, rewrites server-side remote URL, triggers sync, verifies main == GitHub head (fail-loud). Verified: mirror main advanced `0a2a4e8` → `3678409`. Hourly re-arm cron installed for vily (`17 * * * *`). The 2 mirror-only test failures ENGIN found (#381 contributors fix, stale INDEX) are resolved by the sync.
- **MCP configs**: root `.mcp.json` gitea env fixed (`GITEA_HOST` + `GITEA_ACCESS_TOKEN_FILE` — binary ignores the old `GITEA_BASE_URL`/`GITEA_TOKEN` names); inline token removed from the tracked file (never committed — verified). All 3 seat `.mcp.json` now include the gitea server with per-role token files (`gitea-pat-archi/engin/rev`, rechmodded 640 vily:bst-agent per broker pattern). Takes effect at next pane respawn.
- **gitea-mcp relocation (operator request)**: binary moved out of `/opt/bst_Intel_VC/.venv_hub/bin` → `/mnt/c/laragon/www/bstAH/tools/wsl-bin/gitea-mcp` (runs from 9p mount, v1.3.0 verified); `tools/wsl-bin/` gitignored in bstAH (uncommitted).
- **Keys hardening**: `/opt/bst-sa/keys` was 777 (world-writable — manifest replace/delete exposure); tightened to 750 vily:bst-agent; group read verified for manifests + PATs.
- **Provenance**: agent=Claude(SARCHI); ts=2026-07-08; links: issue #1 (bstGitea), PR #384 (GitHub), scripts/refresh-gitea-mirror.meta.yaml.

## 2026-07-08 — TEAM EXERCISE COMPLETE: M-TOK-1 merged (PR #384 → main d7a18a8)

- **Task**: First SARCHI-led fenced team exercise closed full-loop. ARCHI plan → SARCHI +1 → ENGIN build → REV Approved ✓ → human merge (bstBizEra, squash, branch deleted). Feature shipped: FTS5/BM25 `MemoryStore.search()` + pure `mask_observations()` (decision D3), v0.40.0.
- **Evidence**: REV independently re-ran tests (35/35 memory surface exit 0); only full-suite failures were pre-existing merge-base artifacts, already green on main. Mirror re-synced post-merge (`d7a18a8`). Gitea issue #1 closed.
- **Open missions**: #2 M-GATE-1, #3 M-SBX-1, #4 M-TPL-1 (filed, not started). rrr docs PR pending.
- **Provenance**: agent=Claude(SARCHI); ts=2026-07-08; links: bstGitea issue #1, GitHub PR #384, docs/research/maw-improvement-inspiration-2026-07.md.
