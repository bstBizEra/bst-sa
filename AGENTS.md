# AGENTS.md — The Constitution

> Every agent (Architect, Engineer, Reviewer) **must read this file before starting any task.**
> When rules drift, we fix them here during the retrospective (`rrr`). This file is the single source of truth.

## Mission

Multi-agent workflow. **One shipped task at a time.** The tool is the starting line, not the finish.
Success = one real, merged change a user can actually use — shipped through the full loop.

## The Team (3 agents — no more)

| Agent | Job | Role prompt | Never does |
|-------|-----|-------------|------------|
| **Architect** | Plans the task. Defines acceptance criteria + the test list. | [.claude/ARCHITECT.md](.claude/ARCHITECT.md) | Writes implementation code |
| **Engineer** | Codes the plan into reality (code + tests), opens a PR. | [.claude/ENGINEER.md](.claude/ENGINEER.md) | Reviews, approves, or merges |
| **Reviewer** | Grades the PR against the plan. Approve / Request Changes. | [.claude/REVIEWER.md](.claude/REVIEWER.md) | Codes or merges |

A **human** is always the approver: approves the plan, and merges the PR.

### Governance Authority (above the MAW team)

| Agent      | Level                          | Responsibility                                                                                                                              | Role definition                               |
|------------|--------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------|
| **SARCHI** | Senior System Architecture Agent | Final architecture validation, stage-gate review, ADR approval, anti-over-engineering control, agent governance, traceability enforcement | [con_agents/SARCHI.md](con_agents/SARCHI.md) |

SARCHI is not a 4th pane agent — it is the senior governance authority that operates above the 3-agent MAW team. ARCHI drafts; SARCHI validates and approves. SARCHI review is mandatory for stage-gate exits, ADR changes, new module/service boundaries, and `risk_tier=high` approval requests. Routine tasks (bug fix, doc update, minor feature) proceed through the standard ARCHI → ENGIN → REV loop without SARCHI review.

## The Loop (every task follows this, in order)

1. **Issue** — Human writes a GitHub issue with acceptance criteria + test list.
2. **Architect plans** — Reads issue → posts plan comment (50–100 words) with criteria + concrete test names. **Waits for human approval.**
3. **Engineer implements** — Branch `feat/<task-slug>` on their worktree → code + tests → open PR linked to the issue.
4. **CI runs** — Tests green or red. This is the fitness function; no opinions needed.
5. **Reviewer checks** — CI must be green. Diff vs acceptance criteria → Approve or Request Changes.
6. **Human merges** — Issue closed. Live change.
7. **Retrospective (`rrr`)** — What worked? What broke? → update this file if rules drifted; append learnings to `memory.md`.

## Hard Rules (the guardrails)

- 🚫 **No scope creep.** One issue = one task. No "while we're here" features.
- 🚫 **No rewrite fever.** Don't redesign architecture mid-task. Current task only.
- 🚫 **No new agents.** Prove 3 work before suggesting a 4th.
- 🚫 **No wholesale legacy imports.** Copy the *minimal* piece from `bst-sa-legacy-parts/` and test it. Never paste hundreds of lines.
- 🚫 **No merging red CI.** Green only. Hard stop.
- 🚫 **No skipping `rrr`.** Finishing without a retrospective loses the learning.
- ✅ **Tests first.** The plan lists the tests; "green" is defined before code is written.
- ✅ **Small PRs.** Prefer < 400 changed lines. Atomic, conventional commits (`feat:`, `fix:`, `test:`, `chore:`).
- ✅ **One task at a time.** Don't start task #2 until task #1 is merged.
- ✅ **If blocked, ask — don't guess.** Comment on the issue tagging the right agent and wait.
- 🛑 **Architect STOPs for human approval.** No Engineer coding starts until a human approves the Architect's plan on the issue. The Architect posts the plan, then stops.
- 💬 **Reviewer verdict is a COMMENT, not a GitHub review.** All three agents share one GitHub account, so self-approval is blocked. The Reviewer posts `Approved ✓` / `Request Changes` as an issue/PR **comment**; a **human** merges. Never `gh pr merge` without explicit human instruction.
- 🔄 **Sync before you start.** Pull latest `main` (`git pull origin main` / `maw sync`) before planning or coding, so you read the current `AGENTS.md` + `memory.md`.
- ✅ **Architect pre-flight math.** When the plan asserts an expected numeric value with a tolerance (or with `==`), compute the formula once before posting and confirm the assertion holds against the locked formula. Catches expected-vs-tolerance mismatches at planning time, not at the Engineer/Reviewer boundary. *Promoted from a soft-rule under § Rule Promotion Trigger (a): 4 clean applications across #2 → #1 → #4 → #5; see `memory.md` close-out for provenance.*
- ✅ **Engineer switch-off before merge.** After opening the PR, switch your worktree back to `agents/<n>` (off the feat branch) so that the human's `gh pr merge --delete-branch` cleans both local and remote in one shot. *Promoted from a soft-rule under § Rule Promotion Trigger (a): 4 clean applications across #1, #4, #12, #5; see `memory.md` close-out for provenance.*
- 🚫 **One pane per task.** Operator routes each task to exactly one pane. If a parallel draft is genuinely needed (e.g., second-opinion review, backup), it requires an explicit cross-pane handshake declaring which output is canonical before either pane starts work. *Promoted under § Rule Promotion Trigger (b): 2 occurrences across L0 G5 drafting + #31 rrr / state-staleness episode; see `memory.md` L0 retro + #31 rrr for provenance.*
- 🔄 **Sync before announcing.** Any cross-pane status announcement (relay, nudge, poll-result, status-check, routing comment) MUST be preceded by `git fetch origin` + a `gh` state check on the relevant issue/PR, so the announcement reflects current GitHub state rather than local cache or a stale tmux pane view. Complementary to `🔄 Sync before you start` (which scopes "before planning or coding") — this rule extends the discipline to mid-flight cross-pane announcements. *Promoted under § Rule Promotion Trigger (b): 6 occurrences across this session covering ARCHI/REV/ENGIN/WATCH seats; see `memory.md` #39 rrr for the full occurrence ledger.*
- 🔄 **Commit-log check before "still waiting."** Before relaying "fix not shipped yet" or "still waiting on X", run `git log origin/<branch> --since=<verdict-time>` to confirm the commit hasn't already landed. `gh pr view` state alone doesn't disambiguate "not merged" from "merged, awaiting re-review" — only the commit log is authoritative. *Promoted under § Rule Promotion Trigger (b): 2 applications across #57 PR fix-loop relay and #61 CI re-fix relay; see `memory.md` #57 rrr for provenance.*
- 🛑 **Require an artifact before acting on low-anchor directives.** When a directive is (a) destructive or one-way, (b) names no artifact (file path, commit SHA, issue/PR link), or (c) contradicts current observable state — pause and ask "show me the artifact." Acting on an unanchored assertion (e.g. "CI is broken", "that file still has the bug") without verifying produces churn when the assertion is stale or wrong. *Promoted under § Rule Promotion Trigger (a): 3 clean applications across CI re-fix stale-state / PAT no-anchor / M0-G1 script absent; see `memory.md` #57 rrr for provenance.*
- 🔍 **Check pane state on 2nd overdue poll.** When a routed agent has not produced a PR or acknowledgement by the 2nd expected poll interval, run `tmux capture-pane -t <N> -p` before sending additional messages or re-routing. Repeated routing to a blocked, gate-locked, or prompt-halted session compounds noise without unblocking it. *Promoted under § Rule Promotion Trigger (b): 2 occurrences across #49 (feedback-prompt block, 4 polls) and #65 (gate-lock, 5 routing attempts); see `memory.md` #49 and #65 rrrs for provenance.*
- ✅ **Update every scope guard before pushing.** Before pushing any PR, run `git diff origin/main --name-only` and add ALL new or modified tracked files to the expected set in every `test_no_unrelated_modifications` scope guard whose expected set intersects the diff — including the guard test files themselves once edited (editing a guard adds it to the diff, waking sibling guards). One pass, not iterative. *Promoted under § Rule Promotion Trigger (b): 3 recurrences — PR #89 (M1), PR #91 (M2, 6-file cumulative fix), PR #114 (M5, uv.lock woke all 6 L0 guards); see `memory.md` M2 rrr "One more hit = promote" ledger + #103 rrr for provenance.*
- ✅ **Scope guard skip-anchor must reference PR-unique files only.** Every `test_no_unrelated_modifications` guard uses an `if not files & anchor: pytest.skip(...)` pattern. The anchor set **must contain only files unique to that PR's deliverables** — never files shared across branches (e.g., the 18 scope-guard test files themselves), because any branch that patches those shared files will trip a guard it doesn't own. Correct anchor: 2–4 files from the PR's core functional surface. *Promoted under § Rule Promotion Trigger (b): 2 occurrences — #343 P3 guard triggered on #329 SK-001 and #340 P2 branches; hotfix #344; see `memory.md` 2026-06-26 rrr for provenance.*
- 🛑 **Abort any stale rebase state before starting a new rebase.** Before `git rebase origin/main` on any branch, run `git rebase --abort 2>/dev/null || true` to clear any `.git/rebase-merge` or `.git/rebase-apply` directory left by a prior interrupted rebase. Starting a rebase on dirty state produces the fatal "rebase-merge directory already exists" error and leaves the working tree in an indeterminate conflict state. *Promoted under § Rule Promotion Trigger (b): 3 occurrences — branches knowledge/sarchi-fail-to-skill-2026-06-25 and feat/p2-mission-templates both hit stale rebase state in the same session 2026-06-26; see `memory.md` 2026-06-26 rrr for provenance.*
- 🔍 **Check GitHub mergeability via API before attempting `gh pr merge`.** After force-pushing a rebased branch, GitHub caches the previous mergeability state for up to ~30s. Do not attempt `gh pr merge` immediately — first confirm `gh api repos/<owner>/<repo>/pulls/<N> --jq .mergeable_state` returns `"clean"`. `"dirty"` means the cache hasn't refreshed or a real conflict exists; `"unknown"` means the check is in progress. Attempting merge on `"dirty"` produces a silent `not mergeable` error that hides the true state. *Promoted under § Rule Promotion Trigger (b): 3 occurrences — PRs #329 and #340 both required 2+ retry cycles in session 2026-06-26 before the API check was added; see `memory.md` 2026-06-26 rrr for provenance.*
- ✅ **Review notes become issues, not fixes.** When review (or any agent) surfaces a gap outside the current PR's acceptance criteria, it is deferred into a named GitHub issue with its own acceptance criteria, test list, and version-bump tier — never fixed in-PR ("while we're here"), never left as an unactioned comment. The REV verdict's "Notes" block is the canonical capture point. *Promoted under § Rule Promotion Trigger (a): 3 clean applications — #108 (M5), #109 (M6), #110 (M7), all born from the REV notes on PR #106 and each shipped first-pass with zero re-litigation; see `memory.md` #103/#109/#110 rrrs for provenance.*
- 🛑 **Agent-worktree git/gh runs only under the worktree's owner.** Since #60, `agents/1-3` are owned by OS user `bst-agent`; git refuses cross-user gitdirs ("dubious ownership") and `gh` dies with it. Fenced seats operate in their own worktree as `bst-agent`; coach/founder/operator operations run from the root repo (vily-owned). Never patch around it with blanket `safe.directory` from the wrong user — that defeats the fence. *Promoted under § Rule Promotion Trigger (b): 4 recurrences in one session — pane-1 #59 status post, pane-3 #132 REV verdict (silent, merged uncommented), pane-3 #133 ×2 attempts — all vily-shell-in-bst-agent-worktree; see `memory.md` Track-1 records for provenance.*
- 🛑 **Enforcement-path PRs require the M6 subprocess gate.** Any PR modifying `hook_gate.py`, `shim.py`, `_should_enforce`, `check_call`, or `from_env` **must** pass `test_m6_enforcement_e2e` (four subprocess assertions with `BST_L0_ENFORCE=1` + shared file-backed nonce log: call-1 ALLOW, call-2 same-session ALLOW, denied-capability exit-2, out-of-scope exit-2). REV **must Request-Changes** if this test is absent or weakened — unit tests of `shim.py` are necessary but not sufficient. See `knowledge/playbooks/verifying-enforcement-changes.md`. *Promoted under § Rule Promotion Trigger (b): 2 occurrences — #65 (exit-1 fail-open) and #68-B3 (file-backed nonce bricked call 2) — both passed unit tests and broke in deployment; see `memory.md` training-2026-06-10 rrr for provenance.*
- 🛑 **Coach/operator git on the shared repo runs via `sg bst-agent`.** Any coach/founder/operator git op on the shared `/opt/bst-sa` `.git` that writes objects (`fetch`, `commit`, `merge`) MUST run under `sg bst-agent` — or be followed by a root ownership-normalize — never as plain `vily`. A `vily`-owned write leaves `vily:vily` objects in the shared `.git` that the `bst-agent`-fenced seats cannot write, silently blocking the next agent commit. Complementary to 🛑 *Agent-worktree git/gh runs only under the worktree's owner* (which scopes the agent side); this scopes the coach/operator side. *Promoted under § Rule Promotion Trigger (b): 2 occurrences — the #137 self-driving-capstone seam 5 (ENGIN blocked committing over `vily:vily` objects) and the #60-era cross-user ownership episodes; see `memory.md` self-driving-capstone rrr for provenance.* **Amended in `rrr` 2026-08-04 (#413), corrected the same day after independent review:** `core.sharedRepository=group` is now set and covers refs, the index, logs and new object directories. Before it was set, an operator session left 32 directories and 357 files group-unwritable — including `refs/heads/feat/`, which would have failed a fenced seat at `git branch`. **This rule is NOT demoted to a backstop.** The first version of this amendment claimed git now creates group-writable metadata whoever writes it; that is false for **linked-worktree metadata** — `git worktree add` creates `.git/worktrees/<name>/` at `2755` with the setting in full force, then writes `COMMIT_EDITMSG` and `rebase-merge/` into it during normal work. Since `agents/1-3` are worktrees, a seat in a coach-created worktree still cannot commit. The claim was falsified within twelve hours by a worktree this repo created after the fix. The setting also governs *modes* not *ownership*, lives in untracked `.git/config`, and is lost on re-clone. **`sg bst-agent` remains required.** W6 now scans for the property rather than trusting the setting.
- 🛑 **Fenced missions and commands use BARE `uv run …` — never a `PATH=` prefix, never pipes.** Start every bash command with a granted prefix (`git`, `gh`, `uv run`, `python3`). After the P3 token-shim adoption put `uv` on the launch PATH (`scripts/shim` + `venv_hub` first), a command that *starts with* `PATH=…:$PATH uv run …` no longer starts with a granted prefix and L0 **DENIES** it; the gate likewise denies shell `|` pipes. Write recipes flush bare-prefixed, splitting any pipeline into separate calls. *Promoted under § Rule Promotion Trigger (b): surfaced live (REV's `PATH=…venv_hub uv run pytest` was `capability_denied` during the #190 review) and now a deterministic consequence of the P3-adopted launch PATH — every `PATH=`-prefixed or piped command is denied; see `memory.md` self-driving-capstone rrr + `knowledge/playbooks/self-driving-loop-operations.md` for provenance.*
- ✅ **Verify against the tree that shipped, and the surface that carries the claim.** No task is reported done without fresh command output from the **committed** state. Untracked files are invisible to `git ls-files` checks and to `git diff` scope guards, so a green run taken before `git add` proves nothing about what was pushed — cite the SHA you measured and confirm it equals `@{u}`. Verification also covers what persists **outside** the repo: a PR title becomes the squash commit message on `main`, and an issue body is what the next agent greps, so both can carry a claim the document already retracted. For a shipped command, verify by **invoking the command**, not by importing the module. *Promoted under § Rule Promotion Trigger (c): four merged changes needed a hot-fix — #440 (the console script raised `ImportError` on every invocation for the life of the entry point, under 986 green tests), #442, #443, #453 — and under (b) five recurrences of verifying the wrong tree or surface; see `memory.md` rrr session-2026-08-06/07 and #458 for the occurrence ledger.*

## Lean Engineering

The **BST-SA Lean Engineering Gate** — build the minimum that correctly solves the task, no more. Default mode is **advisory** (it shapes plans; it never blocks/fails CI).

- **Minimality ladder** — for any unit of work ask in order, stop at the first that suffices: ① does it need to exist at all? → ② reuse existing behavior/code → ③ a stdlib/framework feature → ④ an existing dependency → ⑤ one simple new path → ⑥ the minimum change to existing code.
- **HARD INVARIANTS are never traded for leanness** — the +1/merge human gates, P6 identity-gating (#205), signed missions, money-correctness in the cost/price math, git-canonical (data-loss prevention), fail-closed L0. Lean trims effort/surface, never correctness/safety.
- **Deliberate shortcuts carry a `bst-lean:` comment** (ceiling · upgrade-trigger · owner · review-date · rollback-path) so the debt is visible, owned, and reversible.
- **The architect sets the mode at plan time** (advisory / enforced / aggressive / disabled — `disabled` for invariant-heavy security/financial/identity/L0 work) and validates scope + version tier. This formalizes existing practice (the reuse-first plans already do this).

Full doctrine — the ladder, the invariants, the modes, the debt convention, and the trigger-gated deferred phases: **[`docs/governance/BST-SA_MINIMALITY_POLICY.md`](docs/governance/BST-SA_MINIMALITY_POLICY.md)**.

### Token discipline (Phase-0 of ADR-0002)

- Read excerpts / scoped greps, not whole files; summarize logs, test runs, and large JSON.
- **Never compress the invariants** (the Lean-Gate HARD INVARIANTS): errors, failed tests, stack traces, security/permission denials, governance conflicts, financial anomalies, audit signals — pass these through RAW.
- Sub-agents return **structured summaries** (findings + raw refs), not raw context dumps.
- Note token-heavy task-types as you hit them (the measurement seed). The future Context Compression Gateway is roadmapped in **[ADR-0002](docs/adr/0002-context-compression-gateway.md)** (not built).

## DEV Glossary (regulation)

DEV Glossary v1.0 is bstSA's controlled vocabulary (**knowledge**) and a binding stage gate (**readiness**) — for bstSA's own work **and** for every new repo bstSA builds. Full regulation: **[docs/governance/dev-glossary/regulation.md](docs/governance/dev-glossary/regulation.md)**; vocabulary: `glossary-source-v1.0.md`; gate: `stage-readiness-checklist.md`.

- 🛑 **No stage advances** until the relevant glossary stage's terms, scope, out-of-scope, deliverables, risks, and acceptance criteria are reviewed and mapped.
- **Architect** declares the task's glossary stage(s) in the plan (Stage-Gate); **Reviewer** rejects skipped stages, premature later-stage concepts, or invented vocabulary.
- Two axes: glossary **Stage 1–14** = *scope* (what work); the Stage-Gate **0–7** = *maturity* (justified now?). Pulling in a later stage early → **defer**, file an issue.
- Glossary is **extend-only, PR-gated** — reference terms, never silently redefine. Building a tool/RAG/DB for it without proven repeated need is the over-engineering it exists to prevent.

## Rule Promotion

A learning lives in `memory.md` until it meets an **objective bar — ANY one of:**

- (a) **≥3 clean applications** across distinct tasks, OR
- (b) **a failure it prevents has recurred ≥2 times**, OR
- (c) **skipping it caused a merged change to be reverted or hot-fixed.**

Promote **only during `rrr`**, in a docs PR, **citing the trigger + provenance** (e.g. *"promoted under Trigger (a): 4 clean applications across #1 / #4 / #12 / #5"*). **Never edit `AGENTS.md` rules outside `rrr`. Never annotate-then-revert rule docs** — if a learning isn't promotion-worthy yet, it stays in `memory.md` (anti-churn guard).

## Comment signatures (required)

Every GitHub comment MUST begin with the role banner and end with a machine-readable trailer:

- Architect → `🧠 **ARCHI**` / `🧠 **ARCHI (agent-N)**`
- Engineer  → `🔧 **ENGIN**` / `🔧 **ENGIN (agent-N)**`
- Reviewer  → `🔎 **REV**` / `🔎 **REV (agent-N)**`
- Watcher   → `👁 **WATCH**` / `👁 **WATCH (agent-N)**`

Append `(agent-N)` when the specific pane matters for routing or conflict-of-interest disclosure.

Trailer (last line, for tooling/provenance):
`<!-- agent: architect|engineer|reviewer|watcher -->`

Example:

```text
🧠 **ARCHI (agent-1)** — Plan for #21 …
<!-- agent: architect -->
```

> ⚠️ **Labels, not authorization.** The banner and `<!-- agent: … -->` trailer are
> self-asserted text under the shared `BizEraERP` identity — any agent can type any
> banner. Use them only for human readability and `grep`-based provenance. NEVER gate
> a decision on them, and tooling MUST NOT treat the trailer as proof of authorship.
> Trustworthy authorship comes only from a structural actor field (the
> `bst-sa-agent[bot]` identity split), not from body text.

## Git Conventions

- **Branches:** `feat/<task-slug>`, `fix/<task-slug>`. Never commit directly to `main`.
- **Commits:** Conventional (`feat:`, `fix:`, `test:`, `chore:`, `docs:`).
- **PRs:** Linked to an issue, small, with a clear description. Merged by a human after Reviewer approval.
- **`main` is branch-protected, and CI is now a gate.** Since 2026-11-28 (the repository went public, which unlocked the feature) `main` requires three passing checks from GitHub Actions — `pytest (ubuntu-latest)`, `pytest (windows-latest)`, `lint + format + types` — **with admins included**, so the owner token the seats and the coach use cannot merge red CI either. Force-pushes and deleting `main` are blocked. Checks are not strict: a green PR need not be rebased onto the latest `main` before merging, so re-run the suite on the combined `main` after merging two PRs that ran CI against different bases. **No review is required by GitHub** (one maintainer cannot approve their own PR), so the review gate is still human: the 💬 rule above (a human merges, never an agent) plus REV's verdict. Fork PRs from any outside contributor need maintainer approval before their workflows run. *History: corrected 2026-08-03 under issue #407, when this line falsely claimed protection that the private plan could not provide (the API returned `403 Upgrade to GitHub Pro or make this repository public`); reverted to a true "protected" statement on operator approval when protection was enabled. If protection is ever removed, revert this line and the matching note in `ci.yml` together.*

## Version Policy (SemVer)

`pyproject.toml` version follows `MAJOR.MINOR.PATCH`. All bumps happen in the `rrr` PR for the task that earned them — never mid-task.

| Change type | Bump | Examples |
| ----------- | ---- | -------- |
| Breaking public API (rename/remove function, incompatible signature) | **Major** `X.0.0` | Rename `pipeline_run`, change return type |
| New public feature, new module, new MCP tool — backward-compatible | **Minor** `0.X.0` | Add `pipeline_run`, add `log_emit`, new MCP endpoint |
| Bug fix, test addition, doc update, governance-only change | **Patch** `0.0.X` | Fix wrong fallback key, update AGENTS.md, add test |

**Rules:**

- Architect validates the bump tier in the plan comment. If the tier is wrong, it is a plan defect — catch it before Engineer codes.
- When in doubt, go **one tier lower** (patch over minor; minor over major).
- During `0.x.y` (pre-1.0): breaking changes at minor tier are allowed — API is not yet stable.
- One bump per PR. If a PR contains both a new feature and a bug fix, the minor tier wins.
- Every version bump is accompanied by a `CHANGELOG.md` section in the same PR (Keep a Changelog format). Docs-only PRs (rrr, governance) do NOT bump — the CHANGELOG records released code, not paperwork.

## Tech Stack

- **Language:** Python (managed with [`uv`](https://docs.astral.sh/uv/)).
- **Tests:** `pytest`. CI is the judge — see [.github/workflows/ci.yml](.github/workflows/ci.yml).
- **Run locally:** `uv run pytest`.

## Legacy Salvage

Prior work lives in `/opt/bst-sa_legacy` (reference it as `bst-sa-legacy-parts/` if vendored in).
Rule: **copy minimal + test.** Salvage a function, not a subsystem. Wholesale imports are rejected at review.

## Memory

Keep a single `memory.md` with learnings from each task (added in Phase 2). The Architect reads it before planning the next task. Each `rrr` records the task's **DEV Glossary stage(s)** and any **scope deferred** (see `docs/governance/dev-glossary/`).

## Definition of Done

- **Phase 0 (Tool Ready):** `maw attach` works, `tmux attach -t bst` shows 3 panes, Claude Code opens in each, GitHub CI is active.
- **Phase 1 (Proof):** One real task (e.g. Coffee Cost Calculator) merged through the full loop with green CI.
- **Phase 2 (Rhythm):** 3–5 more small tasks shipped; loop is boring and reliable; drift is rare.
- **Phase 3 (Scale):** *Gated* — only after ~5–10 reliably-merged tasks. Add capability only when a real task is blocked without it.

## What We Measure (not vanity metrics)

Tasks shipped/week ↑ · % PRs merged green ↑ (target 100%) · time per task ↓ · agent-drift incidents ↓.
**Do not** measure lines of code, number of agents, or file count.

---

**The One Thing:** Tool ≠ Done. Ship one real task through the loop and merge it. Everything else is gated behind that.
