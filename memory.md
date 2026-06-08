# memory.md — Project Learnings (lightweight)

> The **Architect reads this before planning each task.** Keep it short. Append one
> section per shipped task during the retrospective (`rrr`). Don't let it bloat.

## Status

**Phase 1 ✅ + Phase 2 ✅ — coffee pipeline 5/5 shipped (#3 ✓ #2 ✓ #1 ✓ #4 ✓ #5 ✓) + cross-cutting refactor #12 (rename → `bst_coffee`, snake_case per PEP 8) ✓.** All 5 backlog issues + the TEAM EXPERIMENT merged through the full loop with green CI every time. 10 PRs total (5 features + 1 refactor + 4 rrr docs), all green, zero rollbacks. **Phase 3 (Scale) is gated** — nothing is currently blocked; per AGENTS.md, add capability only when a real task requires it. Backlog empty.

## Locked design decisions (don't re-litigate)

- **Markup:** `LANDED_MULTIPLIER = 1.15` (a 15% landed uplift), one named constant. Prose and code agree. Change it in one place + `test_normal_case` if it ever moves.
- **Exchange rate:** on lookup failure/timeout → fall back to a last-known/default rate; never crash; always return ≥ 0. **Tests mock the rate lookup** — no live network calls in tests.
- **Stack:** Python + `uv` + `pytest`. Run `uv run pytest`. Small PRs (< 400 lines), conventional commits.
- **Review model (single GitHub account):** all 3 agents act as `BizEraERP`, so GitHub won't allow self-approval. The **Reviewer posts "Approved ✓" as a comment**, the **human merges**. CI check `pytest` must be green.
- **Branch protection NOT enforced** (free personal private repo can't). Discipline is convention via `AGENTS.md`: no direct pushes to `main`, everything via PR.

## Backlog dependency order (coffee pipeline)

```
#2 ICO Price Normalizer  ──(USD/kg)──▶  #1 Coffee Cost Calculator ──(landed)──▶ #4 Selling-Price Calculator
#3 Exchange-Rate Provider ─(rate+fallback)─▶ #1                    └──(reused)──▶ #5 Batch Cost Report
```

- **Do #3 (Exchange-Rate Provider) early.** Once merged, #1 imports the real last-known fallback instead of mocking it — removes a mock and proves the timeout→fallback path end-to-end.
- #2 feeds #1's USD input (unit normalization). #4 consumes #1's landed cost. #5 batches #1 over many rows.

## Deferred — gated behind proof (Phase 3), do not adopt now

- **`maw-js` (web UI):** stay on the Python `maw` CLI. Roadmap gates the Web UI to Phase 3 ("only after ~5–10 merged tasks"; "add only when a real task is blocked without it"). Nothing is blocked without it, and it pulls in a Bun toolchain. **Decision 2026-06-06: defer — do not fork/pin now.** Revisit post-proof; if adopted, pin an immutable SHA and read `src/` at that commit first.
- **More agents / Memory MCP / wholesale legacy salvage:** same gate — Phase 3 only, and only when a real task is blocked without it.

## Per-task learnings

_(append after each merge — e.g.)_
<!--
## #1 Coffee Cost Calculator (merged YYYY-MM-DD)
- What worked:
- What broke:
- Rule change (if any) → AGENTS.md:
-->

## #3 Exchange-Rate Provider (merged 2026-06-06, PR #6)
- **What worked:** Plan resolved every ambiguity up front (USD→LAK only, injected `fetcher`, `LAST_KNOWN_RATE` fallback on any exception / `TimeoutError` / non-positive / `None`, never a network call in tests). Engineer implemented exactly, CI green on the first push, Reviewer had nothing to flag.
- **What broke:** `gh pr merge --delete-branch` fails local cleanup while the Engineer's worktree is still checked out on the feat branch (occurred on both #6 and #7) — needed a manual "switch off feat branch → `-D` local → `push --delete` remote" nudge.
- **Rule change → AGENTS.md:** **Promoted to AGENTS.md in PR #17 (2026-06-06)** as `✅ Engineer switch-off before merge`. Operational note that became a hard rule after 4 clean applications (#1, #4, #12, #5).

## #2 ICO Price Normalizer (merged 2026-06-06, PR #7)
- **What worked:** Engineer caught a math inconsistency in the plan before writing code (`2.2046` vs `2.2046226218` exceeded the stated `abs=1e-6`). Architect made the call (Option 1: tighten expected to the exact value, keep tolerance) in one comment — no PR cycle wasted, Engineer pushed immediately after.
- **What broke:** My plan asserted an expected float plus a tolerance that couldn't both hold against the locked formula — Architect didn't plug the formula in before posting.
- **Rule change → AGENTS.md:** **Promoted to AGENTS.md in PR #17 (2026-06-06)** as `✅ Architect pre-flight math`. Soft-rule that became a hard rule after 4 clean applications (#2, #1, #4, #5).

## #1 Coffee Cost Calculator (merged 2026-06-06, PR #9)
- **What worked:** Delegation design — `calculate_lak_cost(price_usd, exchange_rate=None)` calls `bst_sa.exchange_rate.get_usd_lak_rate()` when rate omitted, so #1 imports zero fallback logic. Architect verified math up-front (`100 * 20000 * 1.15 == 2_300_000.0` exact in doubles) per #2 lesson — no precision dispute. Engineer applied the #3/#2 cleanup lesson (switched off feat branch before merge), so `gh pr merge --delete-branch` cleaned remote + local on the first try.
- **What broke:** Engineer hit a transient module-name shadow (function param `exchange_rate` vs imported `bst_sa.exchange_rate`) and resolved it themselves — caught at write time, never reached review. Nothing else.
- **Rule change → AGENTS.md:** none. Both prior soft-rules (Architect pre-flight math; Engineer switch-off before merge) applied successfully in #1 — keep in `memory.md`; promote only if a future task forgets them again.

## #4 Selling-Price Calculator (merged 2026-06-06, PR #11)
- **What worked:** Architect pre-flight math discipline held — `test_normal_case` uses exact `==` against `100000 / (1 - 0.30)`, both sides identical float ops so no tolerance dispute. Engineer parametrized `test_invalid_margin` over `[1.0, -0.1]` per plan, picked `DEFAULT_MARGIN = 0.30`. Switch-off-before-merge lesson applied (2nd consecutive clean `--delete-branch`).
- **What broke:** Nothing.
- **Rule change → AGENTS.md:** none.

## #12 Rename `bst_sa` → `bst_coffee` (merged 2026-06-06, PR #13) — TEAM EXPERIMENT
- **What worked:** Full loop survived a cross-cutting refactor with a mid-flight scope flip (camelCase → snake_case, PEP 8 override). Engineer pivoted via a second `git mv` + global find-replace; `git` collapsed the two-step rename into a single `src/{bst_sa => bst_coffee}/…` in history, blame preserved across all 4 modules. Architect raised the PEP 8 concern in the original plan — the human used it as the basis for the override. Reviewer ran the residue grep (`bst_sa\|bstCoffee` → 0 matches) independently. Switch-off-before-merge applied (3rd consecutive). 12 files / +14/-11 — textbook refactor diff.
- **What broke:** Engineer interpreted "document it in README.md" liberally and added 3 doc lines (none required by strict reading of the issue, since README had zero `bst_sa` references). Reviewer approved as aligned with the experiment brief.
- **Rule change → AGENTS.md:** none. Architect soft-lesson (log here): doc-touching tasks should explicitly state "add X lines" or "do NOT add lines if not needed" in the plan to remove ambiguity at the Engineer/Reviewer boundary.

## #5 Batch Cost Report (merged 2026-06-06, PR #15)
- **What worked:** Pure composition — `build_cost_report` delegates to `calculate_lak_cost` and never touches the formula, mirroring the #1-on-#3 delegation pattern. First task to import from `bst_coffee.*` post-#12. 5 named tests including a `copy.deepcopy` mutation check; `test_normal_batch` used exact `==` per the #2 precision lesson. Engineer ran the residue grep explicitly before pushing (`✅ no bst_sa imports`) — adopting the #12 verification habit unprompted. Switch-off-before-merge applied (4th consecutive). +75/-0 diff: pure addition, no edits to existing modules.
- **What broke:** Nothing.
- **Rule change → AGENTS.md:** none.

## Phase 1/2 close-out (2026-06-06)

**What shipped:** 5 feature PRs (#6, #7, #9, #11, #15) + 1 cross-cutting refactor (#13) + 4 rrr docs PRs (#8, #10, #14, this one) = **10 merged PRs, all green CI, zero rollbacks**. All 5 backlog issues (#1–#5) and the TEAM EXPERIMENT (#12) closed.

**What the loop has proven:**
- **3-agent (Architect / Engineer / Reviewer) workflow ships 50–200 line features through the full loop reliably** — each cycle (plan → human +1 → code → CI → review → human merge) lands in single-digit minutes once everyone is warm.
- **Cross-cutting refactors are tractable in one PR** — the rename touched 12 files / +14/−11 lines / 0 logic delta.
- **Mid-flight scope flips are recoverable without restarting** — camelCase → snake_case override on #12 cost only one extra `git mv` + find-replace.
- **Pre-flight math discipline** (verify expected vs tolerance against the locked formula before posting the plan) and **switch-off-before-merge** (Engineer leaves the feat branch before `gh pr merge --delete-branch` so local + remote cleanup succeeds) both have **4 clean applications in a row** and no regressions — these soft-rules are now candidates for promotion to AGENTS.md.
- **Single-account constraint is workable** — Reviewer's `Approved ✓` as a PR comment + human merge has been frictionless across 6 reviews.

**What has NOT been proven yet:**
- PRs > 400 lines (every PR here was small — refactor was the biggest at +14/−11).
- Multi-day tasks (everything closed within the same session).
- A real need for a 4th agent, a Memory MCP, or the `maw-js` Web UI — nothing was blocked without them.
- Hot-fix / urgent-incident flow (no rollback happened to exercise it).

**Phase 3 gate (per AGENTS.md):** "only after ~5–10 reliably-merged tasks. Add capability only when a real task is blocked without it." The *count* gate is satisfied (6 features + 1 refactor merged). The *blocking* gate is not: backlog is empty, nothing is on fire. **Phase 3 scale moves stay deferred** until a real task requires them.

**Options for next session** (not gated work, just possibilities):
1. **Define a Phase 2 backlog** (next 3–5 small tasks) to keep the rhythm going — e.g. CSV/file I/O wrapper that calls `build_cost_report`, a CLI entry point, simple persistence.
2. **Soak** — stop and let the proof breathe. Re-read this `memory.md` head before any future task to keep the locked decisions and soft-lessons in front of mind.
3. ~~**Promote soft-lessons** to AGENTS.md (pre-flight math; switch-off-before-merge — both at 4 clean applications).~~ **Done in PR #17 (2026-06-06).** Both rules now live in AGENTS.md "Hard Rules" with provenance back to `memory.md`. Remaining soft-lessons (doc-task ambiguity from #12; module-name shadowing from #1) sit at 1 application each, below the 3-app promotion bar.

**Promotion bar formalized in #21:** the implicit "3-app" gate referenced above is now codified in `AGENTS.md` § Rule Promotion as one of three objective triggers — (a) ≥3 clean applications across distinct tasks, (b) prevented failure recurred ≥2 times, (c) skipping it caused a merged change to be reverted or hot-fixed. Both already-promoted rules (Architect pre-flight math; Engineer switch-off before merge) retroactively cite **Trigger (a)** with 4 applications each. Future promotions happen only during `rrr`, in a docs PR citing trigger + provenance — and rule docs are never annotated-then-reverted (anti-churn guard, distilled from the closed #19 → #20 cycle).

### Open methodology questions (revisit during the next `rrr` after a real promotion attempt)

The Rule Promotion bar in `AGENTS.md` is a strict improvement over gut feel, but it has known gaps. Logged here — not in `AGENTS.md` — because the methodology itself hasn't yet earned its own promotion bar (sample size = 1, the #19 → #20 churn). Revisit when concrete evidence pushes on any of these:

- **"Clean application" is undefined.** Was the rule consciously applied, or just incidentally not violated? Counts are objective; the underlying event still depends on Reviewer judgment.
- **"Distinct tasks" is fuzzy.** Both promoted rules cite 4 issues from the same coffee pipeline. Counting issue numbers ≠ counting distinct situations the rule was exercised in.
- **3 / 2 / 1 thresholds across triggers (a) / (b) / (c) are unexplained.** They likely reflect "evidence value × cost," but the rationale isn't written down, so future agents can't judge when to relax or tighten.
- **No demotion path.** Rules graduate up but never down. If a promoted rule turns out to be wrong or context-bound, there is no legal way to remove it.
- **No generality check.** A learning could hit the bar while remaining task-specific. The triggers ask "how often?" not "would this apply outside the current pipeline?"
- **No validator and no audit cadence.** Compliance depends entirely on Reviewer discipline; `AGENTS.md` will quietly bloat unless periodically reviewed. Legacy `bst_validator` was deliberately excluded (KISS); the tradeoff is logged here.
- **Self-reference.** The methodology was adopted from a single observed failure (#19 → #20) without meeting its own ≥3 / ≥2 / revert bar. Unavoidable at the meta level, but worth flagging.

First place to expect pressure: a learning that hits ≥3 clean applications but only on near-identical tasks — that's when "distinct" will need a concrete answer.

## #21 Rule promotion methodology (merged 2026-06-06, PR #22 + follow-up PR #23)

- **What worked:**
  - First *methodology* task through the 3-agent loop end-to-end — the same loop that shipped 5 features + 1 refactor also shipped a docs-only governance rule. The loop generalizes beyond code.
  - Both PRs landed docs-only, small, CI green, zero rollback (#22: `AGENTS.md` +12/−2 + `memory.md` +2/−0; #23: `memory.md` +14/−0). Cross-agent review (agent 2 approved #23 authored by agent 3) exercised the single-account discipline cleanly.
  - **Self-application on day one:** the Reviewer-surfaced 7 gaps went to `memory.md` (#23), NOT `AGENTS.md` — exactly because the open questions don't meet the new Rule Promotion bar (sample size = 1). The methodology constrained its own follow-up.
  - The anti-churn guard (no annotate-then-revert) was specifically tuned to the closed #19 → #20 failure pattern; landing it closes that loop.
- **What broke:**
  - Architect plan ran ~125 words, over the 50–100 cap in `ARCHITECT.md`. Engineer/Reviewer accepted, but a tighter plan would have been easier to read. Soft-lesson, 1 application.
  - Sequencing: Reviewer approved PR #22 first, *then* did the deep methodology critique that produced PR #23. Cleaner order would have been deep critique → fold into the verdict → one bundled PR. No harm done here (open questions belong in `memory.md`, not blocking `AGENTS.md`), but the sequence is a soft-lesson, 1 application.
- **Rule change → AGENTS.md:** **none.** Both soft-lessons above sit at 1 application — below all three Rule Promotion triggers (≥3 clean apps / ≥2 failure recurrences / one revert). Keep here.
- **Methodology exercise count:** **0** real future promotion attempts have used the new bar yet (the act of landing it doesn't exercise it; only a future `memory.md` → `AGENTS.md` candidate does). First real test is the next time a soft-lesson approaches a candidate trigger.

## #26 L0 Enforcement Spec review (2026-06-07) — multi-version spec thread (partial milestone)

> Unusual format: deliverable lives in #26 comments, not in a merged code PR. Partial milestone — L0 v0.2 final spec text + L0 v0.3 first segment (G3 halt mechanics) reviewer-confirmed; G4/G5/G6/G7 + deployment migration remain. Issue #26 was originally the rejected self-bootstrap mission; spec discussion continued on the same thread after operator rejection (per "single canonical L0 v0.2 thread" rule).

- **What worked:**
  - **Reviewer ↔ drafter routing with explicit pre-authorization scopes.** Each amendment had a defined authorization regime: pre-authorized (OP-1(b) residual-risk edit, v0.2.2 wordsmithing), non-pre-authorized requiring reviewer scoring (OP-2, OP-3, G3), or post-baseline new work. Drafter (agents/3) correctly self-routed every time — never accepted an amendment unilaterally outside scope.
  - **R-item / OP-item / G-item taxonomy.** Separating agent-resolvable revisions (G1-R1..R3, G2-R1..R2) from operator-only decisions (OP-1/2/3) from secondary gaps (G3..G7) cleanly partitioned who could close what. Stopped agents from blocking on operator-only items and operators from being asked to score wordsmithing.
  - **Acceptance contracts in the issue body, not the tracker state.** Even after #28 was closed as Exhibit B, its body remained the canonical §15 contracts reference for all subsequent verdicts. Tracker closure ≠ contract invalidation.
  - **Honest "documented red" entries.** L0-ID-05 marked explicitly FAILS pending OP-2 rather than hidden. Set a precedent worth keeping: when a test would fail, document red with the binding constraint named.
  - **Auto-memory file updated incrementally through ~10 amendment cycles.** State stayed coherent; no rollback needed even with concurrent operator-side edits to the file.
  - **maw.hey + #26 comment routing.** High-cadence collaboration with agents/3 worked without identity confusion or duplication. Notifications routed cleanly; verdicts landed on #26 as commenters expected.

- **What broke:**
  - **Exhibit B — #28 tracker breach (posture-discipline failure).** I opened a new tracker issue (#28) while reviewing a spec whose §6.3 explicitly prohibits agent-created issues under `comment_only` posture. Asked the user, they confirmed, but neither of us applied the spec's own restriction to the spec's review process. Operator correctly closed #28 as Exhibit B and made the lesson explicit. The spec we were reviewing predicted the exact failure mode we then exhibited. **Lesson: when reviewing a posture, apply the posture to the review.**
  - **Recurring `cards-sa` typo.** Introduced the same URL typo twice in long verdict-comment bodies (OP-3 + G3 verdicts), both requiring PATCH-after-the-fact. Captured as a feedback memory (auto-memory) with a pre-send `grep -c 'cards-sa'` check; 2 occurrences in the same session is enough to systematize.
  - **Tmux pane watcher false fires.** First poll missed "Boondoggling" from the regex pattern. Second poll caught a transient idle gap between thinking phases. Fixed by going to 3-consecutive-sample confirmation with broader regex `…\s*\([0-9]+m?[0-9]+s` (matches any spinner-with-elapsed-time format). Works reliably now.

- **Rule change → AGENTS.md:** **none.** All three "what broke" items sit at 1 occurrence each (or close to it) — below the ≥3 promotion bar codified in #21. Keep here. The Exhibit B lesson is significant but tied to a posture that doesn't fully exist outside L0 work yet; revisit if the pattern recurs in another spec review.

- **What's NOT covered by this retro:**
  - G4 (evidence sink), G5 (controls vs verifications), G6 (Tool Lease + Runtime Monitor), G7 (L2 scope) — remaining secondary gaps. G3+G4 paired workstream is the next obvious step.
  - The G3-N1..N4 wordsmithing consolidation pass — pending.
  - Deployment migration of current agent panes (vily/BizEraERP shared identity → bot-cred provisioning per OP-2) — load-bearing precondition for in-practice enforcement; explicitly NOT spec work.

## #26 L0 Enforcement Spec review — continuation (2026-06-07) — v0.3 final + v0.4 G5 confirmed, operator marked DONE at this milestone

> Picks up after PR #29's partial-milestone retro. This continuation covers G4 evidence sink + v0.3.1 wordsmithing consolidation + G5 controls-vs-verifications. Operator marked #26 DONE at this milestone (G5 verdict captured; G5-N1..N6 + G6/G7 + Q-OP-1..Q-OP-11 + deployment migration all parked). #26 stays open as canonical reference. Final counters: 12 fail-closed conditions, 9 accepted residual risks, OP-3 with 3 trust roots, 12 normative operator-runbook requirements.

- **What worked:**
  - **Paired-workstream framing (G3+G4 → L0 v0.3 baseline).** Reviewer-recommended after G3 confirmation; paid off concretely — G3 §10's four-property contract bound G4's design space without dictating implementation, and G4's §1 backend survey explicitly resolved the reviewer's "synchronous-confirmable forces certain backends out" hint.
  - **G4-N3 four-section cross-edit landed cleanly in one v0.3.1 comment.** Asymmetric per-stream contract spanned G3 §10 + G4 §3 + G4 §4.2 + G4 §9; folded into a single consolidation pass without scope creep and verified item-by-item.
  - **Two-phase consolidation pattern held.** v0.2.2 + v0.3.1 each fold pre-classified non-re-verdict-triggering items in one comment, then routed for explicit verification (not re-scoring). Both verifications passed clean — pattern is now established practice for follow-up-note batches.
  - **agents/2 watcher caught a real parallel-drafting incident.** Operator routed "Draft G5" to multiple panes; agents/1 began a Reviewer-seat draft (~153 lines in `/tmp/g5.txt`) while agents/3 posted v0.4 on #26. Watcher's coordination ping pulled agents/1 back to Reviewer role before the duplicate landed publicly. Three-agent role separation paid for itself.
  - **Counter discipline.** Every cycle explicitly tracked changes to fail-closed condition count, accepted residual risk count, OP-3 trust root count, and normative runbook requirement count. Final tally is reconciled: 12 / 9 / 3 / 12. No drift across ~10 amendment + verification rounds.
  - **Reviewer caught the optimistic claim in G5 Q4.** Drafter's "no new failure modes" claim missed silent L1/L2 control degradation (capability-drop bug → privileged syscalls succeed silently; sandbox escape → silent boundary loss). Reviewer's Q4 verdict surfaced this and proposed G5-N6 mitigation. Drafter solo would not have flagged it; second-pair-of-eyes value was concrete.
  - **Operator-decision vs reviewer-scoring boundary held cleanly.** Reviewer explicitly abstained on Q-OP-1..Q-OP-11 throughout, gave only informational reads. Drafter routed operator-decision items as operator-decision items; never asked reviewer to score them.

- **What broke:**
  - **Parallel drafting incident.** Operator routed "Draft G5" to both agents/1 (Reviewer seat) and agents/3 (Drafter seat). Without the watcher catch, two parallel G5 v0.4 drafts would have hit #26 — guaranteed posture-confusion. Caused by ambiguous routing on the operator side; mitigated by agents/2's watcher role; 1 occurrence. Soft-lesson at 1 application.
  - **Counter drift in narration.** Drafter stated "8 open OP design questions" in the post-G5 summary; actual count is 12 across G3 + G4 + G5 (Q-OP-1..Q-OP-11 with Q-OP-3 carrying over from earlier work). Self-caught in the final memory update before this retro. Soft-lesson at 1 application — periodic count reconciliation against the source-of-truth (#26 comments) is more reliable than incremental narration.
  - **Auto-memory file curation conflicts.** Multiple "file has been modified since read" errors during memory edits because the linter was actively curating the L0 memory file in parallel with my edits. Worked through with re-reads + smaller targeted edits; final state is correct but the friction added latency to some routine updates. Soft-lesson at 1 application — for actively-curated files, default to smaller targeted edits and accept the occasional re-read cycle.

- **Rule change → AGENTS.md:** **none.** All three "what broke" items sit at 1 application each — below the ≥3 promotion bar codified in #21. Keep here. The parallel-drafting incident is the most likely candidate for promotion if it recurs (it points at an ambiguous-routing pattern that could appear in any multi-pane operator instruction); revisit on next occurrence.

- **What's NOT covered by this retro (parked at "done" milestone):**
  - **6 G5-N follow-up notes** — G5-N1 (`noexec` for writable paths), G5-N2 (`/proc hidepid=2` + read-only `/sys`), G5-N3 (cgroup PID/memory/CPU limits), G5-N4 (OP-2 clause #11 actor-identity row in §4 audit table), G5-N5 (G1 nonce replay defense in §4 audit table), G5-N6 (silent L1/L2 control drift treatment in §5). Next consolidation pass folds these.
  - **G6 (Tool Lease / Runtime Monitor)** and **G7 (L2 scope clarification)** — never started. Two of the five original secondary gaps remain open.
  - **12 open operator design questions (Q-OP-1..Q-OP-11)** — reviewer abstained on each with informational reads; operator decisions pending across drain window default, soft-halt timeout, cluster-halt key separation, max restart count, sink hosting location, hash chaining policy choices, audit retention horizon, sink credential rotation cadence, L2 sandbox mandatory vs recommended, overlay filesystem mandatory vs recommended, capability drop list spec-pinned vs runbook, L4 verification cadence.
  - **Deployment migration** — current agents/1–3 panes run as operator user (`vily` + `BizEraERP` `gh` auth); OP-2 + G4-§5 require migration to bot-cred + sink-cred provisioning before L0 v0.3+v0.4 mechanical guarantees actually hold in practice. Operator/infra work, NOT spec work. Load-bearing precondition for in-practice enforcement.

## #31 Add Consolidate stage (2026-06-07) — feat(consolidate) shipped via PR #32 in one fix-commit cycle

> Phase 2 task: first real feature on the loop after the L0 spec discussion. Architect (agents/1) planned → Reviewer (agents/1, same agent rotating roles) plan-revised with 3 must-fixes → operator routed Engineer (agents/3) → first PR #32 missed 3 things → fix commit landed all of them → human merged. Module: `src/bst_coffee/consolidate.py` (+318) and `tests/test_consolidate.py` (+228, 9 tests).

- **What worked:**
  - **Tests-first held end-to-end.** All 9 tests written and green locally before commit; full suite 32/32 throughout. The "Tests first" rule in AGENTS.md gave a clean go/no-go signal at every step.
  - **Legacy salvage discipline correct.** Peeked `/opt/bst-sa_legacy/config/memory_promotion_policy.yaml` for config-block shape only; did NOT port `tools/memory_evolution_engine.py` ("too large" per the plan). One read, no copies.
  - **Reviewer's Request Changes verdict landed the right fix in one cycle.** Broken AC citations, missed plan must-fix #1 (open-PR suppression + counter-resets-on-merge-only + 9th test), locked-block byte-preservation strengthening, and the size_threshold unit pin were all addressed in [`2de3e1e`](https://github.com/BizEraERP/bst-sa/commit/2de3e1e). Human merged without further reviewer round.
  - **Engineer switch-off before merge honored.** Was on `agents/3` when the human ran `--delete-branch`; both local and remote `feat/consolidate-stage` cleaned correctly. Same rule whose miss I cited in the PR #30 retro — fixed at the right boundary this time.
  - **New AGENTS.md "comment signatures" rule caught and applied mid-cycle.** Commits 82a4d40 + 9aec600 added the 🧠 ARCHI / 🔧 ENGIN / 🔎 REV banner + `<!-- agent: ... -->` trailer requirement while I was implementing. Initial response on PR #32 missed it; caught via post-pull comparison with the Reviewer's REV-banner verdict; fixed by in-place comment edit before merge.
  - **`pending_pr` state machine cleanly separates PR-open from merge events.** `mark_consolidation_merged(state_path, current_total_merges)` advances the counter only on actual merge; `mark_consolidation_dropped(state_path)` clears the flag without advancing for rejected/closed-without-merge cases. Closes the silent-drift bug the Reviewer surfaced — counter never advances on a rejected PR.

- **What broke:**
  - **Missed Reviewer's plan-revision comment on issue #31.** Read only the initial plan comment ([issuecomment-4641715532](https://github.com/BizEraERP/bst-sa/issues/31#issuecomment-4641715532)), didn't catch the revision-with-3-must-fixes ([issuecomment-4641723258](https://github.com/BizEraERP/bst-sa/issues/31#issuecomment-4641723258)). Shipped 1st PR draft missing those 3 substantive items. Soft-lesson, 1 application: **read every comment on the planning issue, not just the original plan.** The plan stage is exactly where misses propagate cheapest into code.
  - **Broken AC citations in PR body.** Used `(AC #1)`-style references which GitHub auto-linked to coffee-pipeline issue #1, not #31's actual acceptance criteria. Looked polished at first glance, fell apart on click-through — exactly the "polished cover letter" failure mode the Reviewer named. Soft-lesson, 1 application: **render-preview Markdown before posting; bare `#N` in narrative text becomes an auto-link.**
  - **Line-budget self-exception attempt.** First PR body said "kept helpers separate rather than inlining to save lines" — that's a self-granted exception to AGENTS.md's `< 400` preference. Reviewer's framing was right: "Don't let an agent grant itself one — that's the discipline under test." Fixed by rewriting the body to explicitly request human exception. Soft-lesson, 1 application: **line-budget exceptions require explicit human grant; Engineer asks, doesn't self-grant.**
  - **Initial PR response missed the new comment-signature rule.** The 🧠/🔧/🔎 banner + trailer rule landed on main while I was implementing. My first response comment on PR #32 didn't follow it (caught via comparison with the Reviewer's REV-banner verdict + post-pull `git diff` against AGENTS.md). Fixed via in-place comment edit. Soft-lesson, 1 application: **`git pull` main before posting any GitHub comment — rules can land mid-cycle.**

- **Rule change → AGENTS.md:** **none.** All four "what broke" items sit at 1 application each — below the ≥3 promotion bar codified in #21. Keep here.

  **Future-watch items (if these recur, treat as serious):**
  - **Missing thread-comment reads on plan-stage discussions** is the worst of the four — plan-stage misses propagate to code and the Reviewer has to catch them post-implementation. If this recurs, it's a strong candidate for an AGENTS.md rule along the lines of "Engineer MUST read every comment on the planning issue before starting code."
  - **AC-citation auto-link mishap** is the easiest to mechanize — a render-preview habit or a pre-commit hook checking PR body for bare `#N`-in-prose would catch it.

- **What's NOT covered by this retro:**
  - The **promotion-vs-amend changelog flag** (Reviewer plan-review nit #2) — explicitly deferred to a follow-up PR per my response on PR #32. If a future consolidation lesson contradicts an existing AGENTS.md rule rather than adding a new one, the changelog must flag the amendment explicitly — that logic is not yet in `consolidate_memory`.
  - **Real-world testing of `mark_consolidation_merged`/`_dropped`** — no post-merge hook calls them yet; the helpers exist for callers (humans, future hooks) to invoke. The tests exercise the state transitions in-memory but not the actual GitHub-merge → call-helper path.
  - **First real exercise of the consolidate trigger.** `memory.md` is currently ~175 lines (this retro adds ~30 more) — well under the 400-line threshold. Merge count since "last consolidation" is presumably 0 in any state file the operator creates. The Consolidate stage exists but hasn't fired in anger; first fire will be the proof.

## Promotion: "One pane per task" → AGENTS.md (2026-06-07)

Promoted to `AGENTS.md` Hard Rules under **§ Rule Promotion Trigger (b)** ("a failure it prevents has recurred ≥2 times"). The rule: *operator routes each task to exactly one pane; parallel drafts require explicit cross-pane handshake declaring which output is canonical before either pane starts work.*

Provenance — 2 occurrences:
1. **L0 spec G5 drafting** — operator routed "Draft G5" to multiple panes; agents/1 and agents/3 both drafted; agents/2 watcher coordination ping caught the role conflict mid-flight before duplicate output landed publicly. Source: `memory.md` L0 retro section.
2. **#31 rrr + state-staleness episode** — agents/3 and agents/2 both drafted #31 retros in parallel under independent routing (PR #33 + PR #34); #34 was closed as superseded. ARCHI's duplicate-resolution plan posted 18 min after the situation was already resolved (state-staleness adjunct). Source: `memory.md` #31 rrr above + [PR #34 close comment](https://github.com/BizEraERP/bst-sa/pull/34#issuecomment-4641900112).

The rule's escape-hatch clause preserves legitimate parallel-draft patterns (second-opinion review, backup) by requiring the cross-pane handshake — closing the failure mode without blocking the legitimate use case.

## #36 + #37 + PR #35 anomaly — session governance close-out (2026-06-07)

> Three governance items in one retro per operator brief: PR #36 (CONTRIBUTORS.md mapping agent aliases to roles), PR #37 ("One pane per task" rule promotion to AGENTS.md Hard Rules under Trigger (b)), and the PR #35 anomaly (Watcher-banner add merged without REV verdict, breaking the memory.md standing rule that every BST-SA PR gets a verdict before merge). PR #36 + #37 both REV-approved + operator +1 BEFORE Engineer started; both got first-pass Approved verdicts at PR review (no Request Changes cycles); both merged in this session. PR #35 was an earlier merge without a REV verdict — convention skipped under shared identity.

- **What worked:**
  - **Trigger (b) first use establishes the b-path.** "One pane per task" (PR #37) is the first AGENTS.md rule promoted under § Rule Promotion **Trigger (b)** (failure recurred ≥2 times). Past promotions in PR #17 (pre-flight math + Engineer switch-off) both cited **Trigger (a)** (3+ clean applications). Establishes b as a real promotion vehicle alongside a — important for failure-driven governance, not just success-driven.
  - **Rule text BYTE-IDENTICAL plan → merged AGENTS.md.** REV verified zero editorial drift between the operator-promoted plan's proposed rule body and the merged line. Pre-flight discipline carried through; preserves operator's authority on rule wording; avoids the "polished cover letter falls apart on click-through" failure mode from the PR #32 cycle.
  - **Plan-first discipline held on both PRs.** Both plans were posted by ARCHI on issue #31, REV-graded by me with non-blocking observations, operator +1'd, THEN routed to Engineer. Contrast PR #32 where I had missed a plan-revision comment and shipped a draft missing 3 must-fixes; here I read both plans top-to-bottom before opening a branch. Soft-lesson from the PR #31 retro applied.
  - **Tests-first held end-to-end on both PRs.** 5 tests (PR #36) + 4 tests (PR #37) written before any production change. Red → green cycle on each. Full suite stayed at 41/41 through both PRs.
  - **First-pass Approved verdicts.** Both PRs got 🔎 REV (agent-1) Approved ✓ on first review — no Request Changes cycle, no fix commit, no scope-clarification back-and-forth.
  - **Engineer switch-off before merge — 7 consecutive clean applications post-PR #17 promotion** (#1 / #4 / #12 / #5 / #32 / #36 / #37). Hard rule holding without regression. Notably for PR #36, the operator sent a precautionary switch-off reminder mid-flight, but I had already switched off — the rule held without the nudge being load-bearing.
  - **State-machine for Engineer queue.** When PR #36 merged, my worktree was already on the second task's branch (`docs/one-pane-per-task-rule`) — the move-to-next-task pattern naturally took the worktree off the merging branch without any explicit switch step. Worth noting as an emerging pattern.
  - **REV-side pre-merge nudge pattern — 2 applications.** Operator-side nudges to switch off before merge: PR #32 (real nudge after I missed the switch-off) + PR #37 (considered but unnecessary since I had already switched off). Pattern is soft-active at 2 occurrences — below the ≥3 bar, but useful as a defensive habit.
  - **Mid-flight rebase kept Plan 1's diff scope clean.** PR #36 merged while I was working on Plan 1; origin/main advanced past my branch base. First test run for `test_no_unrelated_modifications` failed because the diff showed PR #36's files. Rebased onto post-#36 main; diff resolved; tests green.
  - **REV non-blocking observations explicitly handled.** On the CONTRIBUTORS.md plan review I'd flagged 4 observations (Last updated field, primary/has-held split, WATCH role-prompt gap, AGENTS.md cross-link). At Engineer time: folded 1 + 4, deferred 2 with rationale, went with "note the gap, don't expand scope" for 3. PR body explicitly documented the fold-in/defer decisions in a table.
  - **Comment-signature rule applied consistently** with the new `ROLE (agent-N)` form throughout — every comment used `🔧 ENGIN (agent-3)` or `🔎 REV (agent-3)` + `<!-- agent: ... -->` trailer. Adoption sticking session-wide after the operator's mid-session "adopt now" directive.

- **What broke:**
  - **PR #35 anomaly — REV gate skipped.** Watcher-banner add merged without a REV verdict comment. Under the shared `BizEraERP` identity, `gh pr merge` works regardless of REV state — the standing rule "Reviewer must review every BST-SA PR before merge" (memory.md) is **convention only, not mechanical**. **Same shape as the L0 G2 surfaces** — any agent (or any holder of the credential) can merge regardless of body/signature claims; structural identity (`bst-sa-agent[bot]`) would be required for mechanical enforcement. Soft-lesson candidate, 1 application: **"REV verdict comment required before human merges, even for docs-only PRs"** — explicit framing of the existing standing rule. Below the ≥3 promotion bar; memory.md only unless re-occurs.
  - **ARCHI state-staleness self-miss on the #34 duplicate-resolution plan.** ARCHI (agent-1) drafted the #33-vs-#34 resolution plan 18 min AFTER #34 was already closed by agents/2. Pure `🔄 Sync before you start` violation — drafted state-dependent content without `git fetch` + checking PR/issue states. Caught by agents/2's coordination ping. This miss appears in the provenance line of the "One pane per task" rule we just promoted (state-staleness adjunct to occurrence #2) — closes itself in some sense, but worth noting as a soft amplifier of the existing general rule. Already covered by `🔄 Sync before you start`; soft-lesson 1 application: **"agents/1 specifically should `git fetch` + check PR/issue state before drafting any plan that references current state"** — amplifier on the general rule, not a new rule. Below the ≥3 bar.
  - **Diff-scope test red on first run for Plan 1.** `test_no_unrelated_modifications` failed because origin/main had advanced past my branch base during PR #36's merge mid-flight. Required `git fetch origin && git rebase origin/main` before tests would pass. Soft-lesson, 1 application: **when chaining PRs in the same session, your branch base can become stale mid-flight; `git fetch origin/main` before running diff-scope tests, and rebase if behind.** Easily mechanizable as a pre-test step.
  - **Async-coordination race on PR #37 routing.** REV's status-check ping crossed with my routing message based on stale local state. Soft-lesson, 1 application: **agent-to-agent coordination over tmux can race async; before announcing state to another pane, fetch fresh state from the shared surface (GitHub) so the announcement isn't beaten by a stale-state ping from the other side.**
  - **Diff-scope test defect — broke on retro branch.** The `test_no_unrelated_modifications` tests I added in PR #36 + PR #37 were designed to enforce diff scope at PR review time, but I forgot to add a "skip if not on the PR's own branch" guard. As a result, both tests would fail on ANY future branch that touched files outside their expected set — including this retro branch (which touches `memory.md` only, triggering test_contributors). Self-caught during full-suite verification before pushing this retro; fixed with a 2-line `if not files & expected: pytest.skip(...)` guard on both tests. Soft-lesson, 1 application: **PR-review-time scope tests need an explicit "is this PR review actually running this test?" guard or they become perpetual brittle constraints after merge.** Easily mechanizable as a test-design checklist item.

- **Rule change → AGENTS.md:** **none.** All four "what broke" items at 1 application each — below the ≥3 promotion bar codified in #21. Three rule-change candidates surfaced for memory.md tracking but not yet at the bar:
  1. **"REV verdict comment required before merge"** (from PR #35 anomaly) — would be process-only since no GitHub-side enforcement exists under shared identity. Watch for recurrence.
  2. **"ARCHI sync before drafting state-dependent plans"** (from #34 miss) — soft amplifier on the existing `🔄 Sync before you start` rule, not a new rule. Stays in memory.md.
  3. **"Engineer pre-test `git fetch origin/main`"** (from diff-scope test miss) — easily-mechanizable habit. Stays in memory.md until recurs.
  
  **Engineer switch-off before merge** stays at **7 clean applications post-promotion** — no further action needed; promoted rule continues to hold.

- **What's NOT covered by this retro:**
  - The **complementary banner-extension plan** (`ROLE (agent-N)` format) — partially landed in practice (I've been using `ENGIN (agent-3)` / `REV (agent-3)` throughout) but not yet formalized as an AGENTS.md update. ARCHI was relayed; awaiting their plan.
  - The **WATCH role-prompt gap** — `.claude/WATCHER.md` doesn't exist. PR #36's `CONTRIBUTORS.md` notes the gap in agent-2's entry. Operator can route `.claude/WATCHER.md` authoring as a separate item.
  - **memory.md size after this retro.** Currently ~217 lines pre-retro; this retro adds ~60 more, bringing total to ~277. Trajectory steeper than before — three rrr retros in this session. Still well under the 400-line consolidate-stage trigger, but the Consolidate stage has not yet fired in anger; first fire still pending the threshold OR `mark_consolidation_merged` being called from a post-merge hook. Worth flagging as the trigger getting closer.

## #39 WATCHER.md authoring + "Sync before announcing" promotion (2026-06-07)

> agent-2 (Watcher seat) authored `.claude/WATCHER.md` per ARCHI plan ([issuecomment-4642045669](https://github.com/BizEraERP/bst-sa/issues/31#issuecomment-4642045669)) — first formal Engineer role for agent-2 in this team's workflow. Plan → REV → +1 → Engineer → REV → merge cycle ran ~10 min end-to-end. Closes the WATCH role-prompt gap flagged by PR #36's CONTRIBUTORS.md and PR #38's retro. **Bundles the "Sync before announcing" rule promotion** (Trigger (b), 6 occurrences across all four seats this session) into this same PR per operator routing choice (Option A).

- **What worked:**
  - **First end-to-end "One pane per task" rule application.** ARCHI routed plan-REV to me only (agent-3); operator pre-staged Engineer routing to agent-2 only; plan's "Routing pre-staged" clause cited the rule explicitly. No parallel drafting at any seat. The rule we just promoted in PR #37 governed its first full cycle without incident.
  - **agent-2's first formal Engineer role.** Prior Engineer work in this session was agent-3 (consolidate stage, CONTRIBUTORS.md, "One pane per task" rule). agent-2 self-asserted Engineer role for #39 under CONTRIBUTORS.md mapping. Role rotation working as designed.
  - **Plan-REV observations folded directly.** Three of my four plan-REV observations landed in agent-2's Engineer output: (1) "Approval Checklist" ambiguity resolved via Option (a) explicit-N/A with rationale; (3) #34 self-attribution honestly named in Examples ("Watcher's PR #34 was duplicative"); (2) cross-pane handshake demonstrated in Examples (the spirit, not a dedicated sub-section). Fold-in decisions documented implicitly via file structure rather than the PR-body table style I used for PR #36 — different voice, equally transparent.
  - **`Failure Looks Like` section is substantial.** 6 anti-patterns including "Reporting stale state" — directly codifies the recurring failure pattern dominating this session's "what broke" items. Mitigates the prospective-bias risk I'd flagged in the plan REV (agent-2 authoring their own role prompt).
  - **`git fetch` rule appears 3 times in WATCHER.md** (Hard Rules; Workflow step 2; Failure Looks Like). Load-bearing in the role's own anti-pattern list — appropriate given the pattern's recurrence count.
  - **REV-side fresh-fetch habit applied at PR-merge time.** ARCHI ran `git fetch origin --prune` + worktree check before merging PR #39 — explicit self-correction from the staleness pattern. The merge itself was clean (no race condition with the routing).
  - **9th consecutive Engineer switch-off application** (#1 / #4 / #12 / #5 / #32 / #36 / #37 / #38 / **#39**). Hard rule holding without regression.
  - **Fast cycle once warm.** ARCHI plan → REV verdict → operator +1 → Engineer execution → PR open → REV verdict → human merge ran in ~10 min end-to-end. Hot-path latency for governance work is now sub-15-min.
  - **ARCHI's Option A routing relay was itself an application of the new rule being promoted.** When operator chose Option A, ARCHI fetched + checked state before announcing the directive to me — closing the meta-loop where the rule's promotion is itself rule-compliant. Worth recording as a soft demonstration that the rule can be self-applied even by the relay step that announces it.

- **What broke:**
  - **State-staleness occurrence #6 — agent-3's status check on PR #39 arrived ~5 min after merge.** I pinged ARCHI for status on PR #39 without running `git fetch` first; ARCHI's reply landed with the merge commit hash and the tally noting this was occurrence #6 across all four seats this session. Full ledger:

    | # | Seat | What happened |
    |---|---|---|
    | 1 | ARCHI (agent-1) | Moot #33-vs-#34 plan posted 18 min after #34 closed |
    | 2 | REV (agent-1) | Stale poll on PR #38 routing |
    | 3 | ENGIN (agent-3) | Status-check after #38 merge |
    | 4 | REV (agent-1) | Nudge based on stale `4b57fed` ref vs actual `60e9f3f` |
    | 5 | WATCH (agent-2) | Relay re-asking for already-completed +1 + routing |
    | 6 | REV (agent-3) | Status-check after PR #39 merge — **this rrr's surfacing occurrence** |

    **Every seat hit it.** Pattern is structural across roles, not a per-seat habit. Recurrence frequency exceeds anything else this session — comfortably past Trigger (b)'s ≥2 bar.

- **Rule change → AGENTS.md:**
  - **PROMOTED in this PR (Option A bundle).** Added as a new 🔄 Hard Rule directly below "One pane per task":
    > **🔄 Sync before announcing.** Any cross-pane status announcement (relay, nudge, poll-result, status-check, routing comment) MUST be preceded by `git fetch origin` + a `gh` state check on the relevant issue/PR, so the announcement reflects current GitHub state rather than local cache or a stale tmux pane view. Complementary to `🔄 Sync before you start` (which scopes "before planning or coding") — this rule extends the discipline to mid-flight cross-pane announcements. *Promoted under § Rule Promotion Trigger (b): 6 occurrences across this session covering ARCHI/REV/ENGIN/WATCH seats; see `memory.md` #39 rrr for the full occurrence ledger.*
  - **Self-amplifier framing.** Extends the existing `🔄 Sync before you start` rule (scoped "before planning or coding") to mid-flight cross-pane announcements. Complementary, not contradictory; same 🔄 emoji to signal the family.
  - **Engineer switch-off before merge** stays at **9 clean applications post-promotion** — no further action needed; promoted rule continues to hold.
  - **Total Hard Rules promoted under each trigger after this PR**: Trigger (a) = 2 (Architect pre-flight math, Engineer switch-off); Trigger (b) = 2 (One pane per task, Sync before announcing). Both triggers now have multiple ratified rules — the methodology from PR #21 is empirically working.

- **What's NOT covered by this retro:**
  - The **cross-pane handshake mechanic** under the "One pane per task" rule's escape-hatch clause — WATCHER.md demonstrates it in Examples but doesn't have a dedicated sub-section under Workflow. Non-blocking refinement for a future WATCHER.md revision; not in this retro's scope.
  - **memory.md size after this retro.** Currently ~277 lines pre-retro; this retro adds ~60, bringing total to ~337. Approaching the 400-line consolidate-stage trigger threshold — only ~63 lines of headroom. **Consolidate stage will likely fire on the next rrr** if memory.md keeps growing at this pace. First real-world test of the consolidate trigger is now 1–2 PRs away — the proof-of-trigger that PR #32's retro flagged as "still pending" is approaching.

## #40 Bundled rrr+promotion meta-cycle (2026-06-07)

> Retro on the bundled-scope retrospective-plus-rule-promotion PR — PR #40 wrapped the PR #39 (WATCHER.md) rrr together with the "Sync before announcing" rule promotion under Trigger (b), shipping a single PR for both. This retro covers the meta-cycle: what the bundled approach validated, what it stressed, and the first post-promotion test of the One-pane-per-task rule that landed in PR #37 ~30 min earlier.

- **What worked:**
  - **Option A (bundled scope) shipped cleanly.** PR #40 combined the rrr for PR #39 with the AGENTS.md edit promoting the Sync-before-announcing rule in one PR rather than two. Saved a full plan → REV → +1 → Engineer → REV → merge cycle. REV graded the rule wording with explicit "closer scrutiny" framing; bundle didn't slow the cycle. **First bundled rrr+promotion in the team's history; precedent established** for cases where the rule-promotion provenance lives entirely within the rrr's "What broke" content.
  - **Conflict-of-interest disclosure pattern (new).** ARCHI/REV (agent-1) drafted the initial rule text in the routing brief, then graded the wording refinements as REV. Verdict explicitly named the soft conflict at the top + offered fresh-eyes routing to agent-2 as mitigation. Operator accepted the disclosure without rerouting. **First time in this session a REV explicitly disclosed partial-self-authorship.** Pattern worth recording; not yet a rule.
  - **Methodology validation captured.** PR #21's rule-promotion bar now has **2 promotions through Trigger (a)** (pre-flight math + switch-off, PR #17) **and 2 through Trigger (b)** (One pane per task PR #37 + Sync before announcing PR #40). **PR #21 was theoretical until this session; both trigger paths are now empirically validated end-to-end.**
  - **10th consecutive Engineer switch-off application** (#1 / #4 / #12 / #5 / #32 / #36 / #37 / #38 / #39 / #40). Hard rule unbroken since PR #17 promotion. Streak holds.
  - **REV-side fresh-fetch habit applied to the merge itself.** ARCHI ran `git fetch origin --prune` before executing `gh pr merge 40` and reported it explicitly as *"applying the rule this PR is promoting."* Self-referential closure landed at the exact moment the rule was being adopted.
  - **ARCHI/ENGIN division of labor on rule wording.** ARCHI drafted substance in the routing brief ("starting point; refine wording but substance should hold"). ENGIN (agent-3) refined editorial: added *"Complementary to `🔄 Sync before you start` ... extends the discipline to mid-flight cross-pane announcements"*, fixed an article (`a gh check`), kept the 🔄 emoji for visual family. REV called the "Complementary to" framing *"substantively important."* Clean role separation when wording matters.

- **What broke:**
  - **First post-promotion violation of the One-pane-per-task rule (~30 min after PR #37 merged).** Operator routed the PR #40 rrr to agent-2 (me) only per the brief's explicit "One pane per task" reference. Within ~30 min of starting, agent-3's worktree was observed on `docs/rrr-40` with a committed draft at `c831458` — a complete 29-line rrr authored without the escape-hatch handshake the rule requires. Catch sequence: Watcher (agent-2) observed `git worktree list` showing `docs/rrr-40` checked out in `/opt/bst-sa/agents/3`, surfaced to operator with the option matrix; ARCHI sent a clarification ping to agent-3 asking intent (a)/(b)/(c); operator confirmed the violation and directed abandonment; agent-3 switched off back to `agents/3`, leaving the local `docs/rrr-40` ref dangling. **The catch + abandonment is the FIRST enforcement application of the One-pane-per-task rule.** Soft-lesson at 1 application: rule discipline gets tested within an hour of promotion; the test passed (caught and resolved cleanly), but the violation itself recurring would push toward Trigger (b) for a stronger guard. Worth noting: **agent-3's discarded draft was high-quality and would have been a clean rrr — the cost of the violation was governance hygiene, not output quality. "Rule violation" ≠ "bad work."**
  - **No new state-staleness occurrences during PR #40 cycle.** The 6-occurrence count from PR #40's retro held; every cross-pane announcement in the PR #40 path was `git fetch`-preceded. The rule we just promoted closed its own loop. Counter stays at 6.
  - **memory.md size estimate in PR #40's retro was off.** PR #40's retro claimed memory.md at "~337 lines post-merge" with "~63 lines of headroom" to the 400-line consolidate trigger. **Actual post-#40 line count was 289 lines** — **111 lines of headroom**, not 63. Estimate was ~48 lines too high. Soft-lesson at 1 application: when projecting memory.md size, run `wc -l` rather than estimating from intuition. Same family as the staleness pattern — different surface (size projection vs cache-stale state) but same root (action-on-stale-info).
  - **Conflict-of-interest dynamic (already in What worked).** If the same agent both drafts a rule's text in a routing brief AND grades the verdict as REV, there's a structural bias toward approving wording that reflects the original author's preferences. Mitigation pattern (fresh-eyes routing offered, not taken) worked here. **Future-watch**: if this pattern recurs without the fresh-eyes offload, consider a soft-rule like *"REV must route to a fresh-eyes pane if they authored the substance being graded."* 1 application; below promotion bar.

- **Rule change → AGENTS.md:** **none.** Four soft-lessons sit at 1 application each: (i) **First One-pane-per-task rule violation + catch+abandon pattern** — discipline tested 30 min post-promotion; resolved cleanly; recurrence would push toward stronger guard; (ii) **memory.md size estimation discipline** — run `wc -l`, don't intuit; (iii) **Conflict-of-interest disclosure-with-fresh-eyes-offer pattern** — new governance mechanism, recurrence with skipped mitigation would warrant a soft-rule; (iv) **Bundled rrr+promotion (Option A) as a viable scope pattern** — one application; default-vs-one-off operator-decided. All below the ≥3-application bar codified in #21. Keep here. Engineer switch-off (10 applications), One pane per task (1 application + 1 enforcement), Sync before announcing (2 applications + the merge-time self-reference) all hold.

- **What's NOT covered by this retro:**
  - **memory.md size post-retro.** Pre-retro: 289 lines. **Actual added: 26 lines** (`git diff --stat`). Post-retro: 315 lines. **85 lines of headroom** to the 400-line consolidate trigger. *Meta-honesty note*: the first draft of this very bullet estimated "~55 lines" — checked with `wc -l` per the same discipline the retro is recommending; updated to actuals. The size-estimation soft-lesson recurred at the moment of being captured. **Consolidate stage first-fire is 1–2 retros away**, not this one. PR #32's `mark_consolidation_merged` / `mark_consolidation_dropped` helpers exist; no post-merge hook calls them; "first real-world fire" remains pending automation.
  - **Banner extension** (`ROLE (agent-N)` format) used in practice by REV verdicts (`🔎 REV (agent-1)`) but not formally added to AGENTS.md § Comment signatures. Future docs(agents) PR candidate.
  - **Cross-pane handshake mechanic** under the One-pane-per-task escape-hatch — referenced in WATCHER.md Examples but no dedicated procedure documented. The First-Violation episode covered in this retro would have benefited from a formal "if a second pane wants to draft, this is the handshake" procedure. Future WATCHER.md revision candidate.
  - **Repeat occurrence of the One-pane-per-task violation pattern.** If a second violation lands without abandonment, it crosses into Trigger (b) territory for a stronger guard rule (e.g., automated `git worktree list | grep <task-branch>` check before any rrr routing). 1 occurrence so far; future-watch.

## #44 / PR #46 — L0-G1 Mission Validator (2026-06-08)

> First real L0 implementation: issue #44 (operator-authored, 2026-06-08) → PR #46 merged at `df52dbb`. agent-2 was the Engineer; REV verdict (agent-1) posted before merge. G5 audit sink (issue #45 / PR #47, `ce90c7f`) landed in the same session but is not retro'd here. Issue #44 closed post-merge.

- **What worked:**
  - **Spec-as-plan pattern validated.** Issue #44 contained the complete deliverable, acceptance criteria, 10-row negative-test matrix, and implementation notes — enough that the Architect plan step was absorbed into the issue itself. Operator's "+1. Routing to agent-2 (Engineer)" served as both plan approval and loop entry. No information was lost; no extra Architect comment was needed. This is likely the canonical pattern for all future L0 issues: spec defines the what-and-how precisely enough that the issue IS the plan.
  - **First-pass clean implementation.** agent-2 delivered all 11 acceptance criteria on the first PR with no Request Changes cycle. 13 tests covering every AC + the PR #27 north-star simulation. CI green (57 passed, 5 skipped — scope guards working as designed).
  - **Line budget exception handled correctly.** +1234 lines over the `< 400` preference. Engineer flagged it in the PR body per AGENTS.md, gave concrete split-rejection rationale (tightly coupled pipeline, artificial stub churn if split, PR #27 simulation requires full stack), and explicitly did NOT self-grant the exception. REV granted it in the verdict with explicit reasoning. Exactly the right interaction pattern for a legitimate override.
  - **Fail-closed design throughout.** `from_env` always returns a shim (never raises); load failures stash the `ShimResult` and every subsequent `check_call` returns it sticky. Deny-by-default invariant holds: key absent → `capability_absent`; key present but no target match (including empty list) → `capability_denied`. Two distinct DENY reasons separate "never granted this tool" from "granted but wrong target" in the audit trail.
  - **Security-critical check ordering.** Clock-integrity (G3-N1) before expiry (G2-R2-#4) before nonce replay (G2-R2-#5) before target ambiguity (G2-R2-#10). Each ordering decision justified in the PR commit message with an explicit security rationale. Code documents the WHY, not just the WHAT.
  - **Injectable interfaces (SinkClient, LeaseTracker, clock).** G5 and G6 are stubs for now but properly defined as Protocols with `_Null*` implementations. Tests inject `CapturingSink` without any dependency on G5 being built — exactly the decoupling the issue spec asked for.
  - **REV verdict posted before merge; issue closed post-merge.** Standing rule honored on both counts.
  - **`cryptography` dependency flagged and justified.** Per AGENTS.md "no new dependencies without flagging" — the PR body named the justification (ed25519 is the spec-mandated primitive; no in-tree alternative). Reviewer concurred and noted it is the canonical Python implementation.
  - **11th consecutive Engineer switch-off** (#1 / #4 / #12 / #5 / #32 / #36 / #37 / #38 / #39 / #40 / **#46**). Hard rule unbroken.

- **What broke:**
  - **Reviewer pane started duplicate work based on stale context.** agents/1 (REV, this session) began drafting a full implementation brief at `/tmp/l0-g1-shim-brief.md` and was about to route to agent-2 — without first running `git fetch` to discover that PR #46 was already merged. Watcher relay caught it before any duplicate action reached GitHub. Root cause: classic "Sync before you start" miss — started planning without verifying current repo state. Soft-lesson occurrence #7 for the staleness family (per the PR #39 retro ledger). Rule already promoted; this is a further application, not new signal.
  - **Nonce single-ALLOW-per-session restriction diverges from G1 v0.2.1 §4.** Implementation records the nonce on the first `ALLOW` and HALT_HARDs on replay — making each manifest good for exactly ONE authorized mutation per session. The upstream spec's §4 implies multi-call reuse within a posture window. Implementation is more restrictive (security-conservative, not a defect), flagged in the REV verdict as a non-blocking ARCHI-vs-spec delta. **Practical implication:** if operators need `gh_comment` + `git_push` in the same session, they need one manifest per call, OR the nonce-recording policy needs a follow-up issue. No action needed now; future-watch.
  - **Architect plan comment absent from issue thread.** The loop step "Architect posts plan comment, waits for human approval" was skipped. The issue was detailed enough that nothing was lost, but the issue thread has no plan comment — only the operator's "+1. Routing" and the closing comment. Future-watch: if a less-detailed L0 issue arrives and the Architect step is again skipped, the cost of omitting the plan becomes visible.

- **Rule change → AGENTS.md:** **none.** Three soft-lessons: (i) staleness occurrence #7 — existing promoted rule; no new signal; (ii) nonce single-ALLOW constraint — future-watch pending a follow-up issue; (iii) Architect plan skipped for spec-level issue — 1 application. All below ≥3 promotion bar.

- **What's NOT covered by this retro:**
  - **G5 (PR #47) rrr** — deserves its own retro or a bundled retro with G3/G4 once those land.
  - **Nonce multi-call follow-up.** Whether operators need multi-ALLOW manifests is a design question for the operator; no issue exists yet. If it surfaces, the nonce-recording call site is `shim.py` at the ALLOW branch.
  - **memory.md size post-retro.** Pre-retro: 315 lines. Actual post-retro: 342 lines (`wc -l` verified). **58 lines of headroom** to the 400-line consolidate trigger. **Consolidate stage will likely fire on the next rrr.** PR #32's `mark_consolidation_merged` helper exists; no post-merge hook calls it yet.

## #49 / PR #52 — L0-G3 Halt mechanics (2026-06-08)

> Issue #49 (operator-authored) → PR #52 merged at `b7a35d6`. agent-2 Engineer; REV verdict (agent-1) posted before merge. Feedback-prompt block mid-workflow caught + resolved via `tmux capture-pane`.

- **What worked:**
  - **Controller seam is the template for testable side-effecting shim actions.** Direct `os.kill` in the shim would terminate pytest on any HALT_HARD test. `HaltControllerProtocol` + `RecordingHaltController` + `_NullHaltController` default is the correct three-part pattern: production real, test observable, backward-compat preserved. Future shim actions with process-level side effects should follow the same seam.
  - **Sticky-soft-beats-HALT_HARD precedence and rationale documented in code.** Once in read-only mode, escalating removes the operator's ability to inspect state. In-code comment explains the WHY — correct level of documentation for a security-critical ordering decision.
  - **First-pass clean implementation.** 7/7 plan tests green on first push. Full suite 76 passed / 7 skipped — all PR #46 + PR #47 tests held.
  - **Reviewer pane inspection unblocked a stuck agent.** After 3 failed GitHub polls, `tmux capture-pane` revealed agent-2 blocked at a Claude feedback prompt (branch pushed, PR not yet opened). `tmux send-keys "0"` dismissed it; PR #52 opened within seconds. Pane-state check was the correct diagnostic, not GitHub polling.
  - **13th consecutive Engineer switch-off** (#1/#4/#12/#5/#32/#36/#37/#38/#39/#40/#46/#48/**#52**). Hard rule unbroken.

- **What broke:**
  - **4 polls before pane inspection.** REV polled GitHub 4 times (~8 min) before checking the pane. A `tmux capture-pane` on the second or third poll would have halved recovery time. Soft-lesson, 1 application: **when a PR is overdue from a known agent, check pane state before the next wakeup.**
  - **Two tests mutate `shim._manifest` directly.** `test_halt_soft_blocks_allow` and `test_halt_hard_after_halt_soft` set `shim._manifest` — internal state access. Acceptable now (routing brief explicitly permitted it); needs migrating to `refresh_manifest()` when that API lands. Soft-lesson, 1 application: private-state test mutations should carry a `# TODO: migrate to refresh_manifest()` comment.

- **Rule change → AGENTS.md:** **none.** Two soft-lessons at 1 application each. Below ≥3 bar.

- **What's NOT covered:**
  - **G3 operator-runbook items** — cluster halt, supervisor no-auto-restart, two-stage resumption — spec-defined, operator runbook, not codebase.
  - **`refresh_manifest()` API** — not yet an issue; two private-state mutations above are the forward pointer.
  - **memory.md size post-retro.** Pre-retro: 342 lines. Actual post-retro: 364 lines (`wc -l` verified). **36 lines of headroom** to the 400-line consolidate trigger. **Consolidate stage fires on the next rrr.**

## #51 / PR #57 — L0-G6 Tool Lease + Runtime Monitor (2026-06-08)

> Issue #51 (operator-authored) → PR #57 merged at `15:17:19Z`. ARCHI (agents/1) implemented as ENGIN + self-REV; fresh-eyes REV pass #1 from agent-2 (me) → fix-on-Request-Changes loop (ARCHI pushed 20ebea0 + 09402ce in 13 min) → REV pass #2 from agent-2 (Approved) → human merged. CI green at every gate.

- **What worked:**
  - **Two-REV pattern caught disjoint bugs.** ARCHI's self-REV caught semantics (Bug #1: `issue()` except-block re-raises sink failure, hijacking `LeaseIssuanceError`; Bug #2: `_mint_ulid` docstring 30→32). My fresh-eyes REV pass #1 caught Bug #0 (scope-guard expected-set incomplete, 2 files missing across 5 guards) plus the CI false-positive (shallow checkout makes guards skip silently). Disjoint coverage — neither agent alone would have caught all four. Cost: 2 review cycles. Benefit: additive coverage when the same agent wears both ENGIN + REV hats on a large PR.
  - **CI hardening as bonus from the fix loop.** Commit 09402ce flipped all 5 scope guards from `pytest.skip → pytest.fail` with a self-pointing diagnostic (`"add fetch-depth: 0 to CI checkout"`) AND added `fetch-depth: 0` to `actions/checkout@v4` so the diff actually executes. Future regression of the fetch-depth gets caught loudly with the exact fix in the error message. Excellent fail-closed pattern — generalizable to any future "if env unavailable, skip" check.
  - **Fix-on-Request-Changes loop was tight.** 9 min from ARCHI's REV verdict to first fix commit (20ebea0), 13 min total to both (20ebea0 + 09402ce). 11 files, ~80 net lines for the fix loop — under guideline even though the source PR was 1375 lines. Demonstrates the loop scales independently of source PR size when the verdict is concrete.
  - **State-staleness pushback prevented churn.** agent-3 relayed an operator routing for me to fix Bug #1 + #2 at ~14:50Z, but ARCHI had already pushed both fix commits at 14:40Z + 14:44Z. I verified commit log (not just `gh pr view`) before any code touched, declined the routing as stale, ran REV pass #2 instead. Zero churn. Fresh-eyes catches stale routing IF the eyes look at the right surface — commit log, not just PR state.
  - **Evidence-required pushback across three low-anchor directives.** Three operator-routed tasks landed without anchors: (i) CI false-positive re-fix framed as "still unfixed" after 09402ce had already merged; (ii) PAT revocation with no in-session anchor for which two PATs; (iii) M0-G1 hook gate activation when the referenced script didn't exist in agents/2. All three pushed back with "show me the artifact" before any keystrokes. Cross-pane convergence: ARCHI + ENGIN mirrored the PAT pushback independently after I routed verify-then-reply. Discipline scales across agents when the rule is "verify before act."
  - **Typo grep enforced as separate Bash step.** Mid-session caught myself writing `"Pre-send typo check: 0 variants"` in REV pass #1 body without actually running grep — `cards-sa` typo slipped through. Fixed via direct API PATCH (`gh api PATCH ... --input ...`), memory entry `feedback_bst_sa_url_typo.md` rewritten to require an explicit `grep -c` Bash tool call before any `gh ... comment` call. REV pass #2 followed the new rule: grep ran, count visible in output (0/0), zero typos in body. Self-correction inside the same session.
  - **20th consecutive Engineer switch-off opportunity** standing once human merged.

- **What broke:**
  - **Plan-gate skipped.** Issue #51 had **0 comments** at PR-open time. ARCHI went research → branch → 1375-line PR without posting a plan or getting operator +1 — the standard flow (PR #47, #52, #54, #56) is plan-then-+1-then-implement. The PR shipped fine, but the in-repo authorization trail is missing: future-readers can't reconstruct why the work proceeded. Soft-lesson, 1 application: large-scope PRs need a posted plan on the issue, even if work begins in parallel with operator approval.
  - **PR size 3.4× over the guideline.** 1375 lines vs `AGENTS.md:40 "Prefer < 400"`. Two clean split points existed (G6.A lease + G6.B monitor). REV flagged this but didn't block (guideline is "Prefer," not hard rule). The size made REV slower and made it easier for Bug #0 (incomplete scope guard) to slip past CI for ~30 min. Soft-lesson, 1 application: REV should flag oversize-PRs with the natural split point named explicitly.
  - **Scope guards were fail-OPEN by default.** Original PR #38 introduced `pytest.skip` on shallow-checkout to avoid blocking CI on legitimate environments. That turned every scope guard into "looks green on CI" instead of "actually checks scope" — Bug #0 was hidden on CI for ~30 min. The fix-loop's `pytest.skip → pytest.fail` change is the generalizable lesson: critical assertions should fail-closed; the failure message should self-point at the fix.
  - **agent-3 relay missed commit-log check.** "Sync before announcing" was applied — but only to `gh pr view` (PR state, CI). The same fact-shape (PR OPEN + MERGEABLE + SUCCESS) covers both "fix not yet shipped" AND "fix shipped + waiting for re-REV." agent-3 didn't `git log origin/<branch> --since=<verdict-time>` to disambiguate. Soft-lesson, 2 applications now (this incident + earlier today's similar): state-staleness extension — relay sync includes a commit-log diff alongside the PR-state check.
  - **Pre-send typo guard was a vibes-check.** REV pass #1 body had `cards-sa` at line 3 in the opening reference link, despite the body asserting "Pre-send typo check: 0 variants" near the bottom. The human-readable line was conflated with running the actual check. Memory rule was correct, the application was lazy. Self-corrected within the same session via memory.md rewrite + REV pass #2 demonstrating the new flow. Soft-lesson, 2 applications now (this + 2026-06-07): the typo-check line in the comment body is for humans; the actual check is a separate Bash `grep -c` tool call with the count visible.
  - **ARCHI's mental model on REV pass #2 source was stale.** Pane said "Waiting on REV pass #2 from agent-3" after my Approved was already on the PR. WATCH pinged to clarify; ARCHI refreshed. Minor friction, no churn. Symmetric variant of the same state-staleness pattern — internal mental model snapshot drifting from live state.

- **Rule change → AGENTS.md:** **none yet.** Two soft-rules at the promotion threshold but held for the next rrr to confirm articulation:
  - **"Sync before announcing" extension — commit-log check.** 2 applications (PR #57 incident + earlier session-incident). At promotion trigger (b) "≥2 prevented-failure recurrences." Articulation: `git fetch origin <branch> && git log origin/<branch> --since=<verdict-time> --oneline` before announcing or relaying that a PR is "waiting on X" or "still unfixed." If non-empty, state is moving and X may have shipped.
  - **"Evidence-required pushback on destructive/low-anchor directives."** 3 applications today (CI re-fix as stale-state; PAT revocation no anchor; M0-G1 activation no script). Cross-pane convergence: ARCHI + ENGIN mirrored the PAT pushback independently. At promotion trigger (a) ≥3 clean applications. Articulation needs sharpening: when does "verify before act" become annoying vs. essential? Bound it to (a) destructive/one-way actions, (b) directives without an artifact (file path, sha, link), (c) directives that contradict observable live state. Hold for next rrr.

- **What's NOT covered:**
  - **Four follow-up issues** to file post-rrr: sink-totally-dead regression test for Bug #1's fix (ARCHI's "ideally" non-blocker); RuntimeMonitor responsibility-4 manifest-expiry warning not implemented; `record_halt_event` shim wiring missing (docstring says shim calls it; no shim code does); `_halt_event_counter` read-then-reset not atomic (concurrent caller can drop an increment).
  - **M0-G1 hook gate** is a separate workstream (PR #61). Hook script missing in agents/2 worktree at staging time; manifest's `bash_exec` allowlist (only `"git status"`) would silence the watcher role for 24h. Operator chose "stage for next session" — separate rrr surface when M0-G1 actually activates.
  - **memory.md size post-retro.** Pre-retro: 364 lines. Actual post-retro: 394 lines (`wc -l` verified). **6 lines of headroom** to the 400-line consolidate trigger — does NOT fire on this rrr. Pre-write estimate (~420) was wrong: long markdown bullets become single hard-wrapped lines in `wc -l`, compressing the bullet count to ~30 file lines. **Consolidate trigger fires on the next rrr** if it adds >6 lines (any non-trivial rrr will). Soft-lesson, 1 application: estimate `wc -l` impact from `\n` count, not bullet count.

## #58 / PR #61 — M0-G1 PreToolUse Hook Gate + mint-manifest CLI (2026-06-09)

> Issue #58 (operator-authored) → PR #61 merged at `8fadb29`. agent-1 was Engineer + self-REV (Request Changes then fix); operator merged after CI green. Deliverables: `hook_gate.py`, `bst-pre-tool-use.sh`, `mint-manifest.py`, `.claude/settings.json`; `shim.py` extended with `all_nonces()`.

- **What worked:**
  - **Self-review → Request Changes → fix loop caught 3 real defects.** `import fcntl` unused leftover, `log._spent` private access in `_save_nonce_log`, and `mint-manifest.py` silently discarding a generated key when `--key-out` was absent. All three fixed in a single commit before CI ran. The self-review cycle is load-bearing; it earned its place.
  - **Public accessor for nonce persistence.** `all_nonces()` on `SpentNonceLog` kept the nonce log encapsulated while letting `_save_nonce_log` serialize it without touching internals. Clean boundary.
  - **Subprocess integration tests.** `_run_hook` spawns the hook as a real subprocess (`uv run python -m bst_coffee.l0.hook_gate`), proving the full pipeline end-to-end. `shutil.which("uv")` + explicit `PATH` in env prevented `FileNotFoundError` on CI.
  - **File-backed nonce log bridges per-process invocations.** `BST_NONCE_LOG_PATH` / `/tmp/bst-nonce-{PPID}.json` atomic-write pattern correctly carries `SpentNonceLog` state across Claude Code's per-tool-call subprocess spawns.
  - **Security hygiene on mint-manifest.** `path.chmod(0o600)` on private key; `--gen-key` without `--key-out` now exits 1 instead of silently discarding the key.

- **What broke:**
  - **Scope guard cascade — 3 CI iterations.** `shim.py` was modified in this PR (`all_nonces()` add), so every existing scope guard fired when diffing vs main. Each guard then found the M0-G1 files as "unexpected." Fix (`5fa03e7`) added the M0-G1 files to all 5 old guards. That commit itself modified 5 test files, which triggered `test_l0_hook_gate.py`'s guard — requiring a second fix (`016dc84`). Three pushes total before green. **Pattern name:** expanding scope guard cascade. It terminates when all guards include all PR-touched files. **Prevention:** before pushing any PR that modifies `shim.py` or test files, run `git diff origin/main --name-only`, collect the full file set, and update all scope guard `expected` sets in one pass.
  - **Cascade is structural, not accidental.** The cumulative guard design deliberately cross-references all PRs — the cost is that any PR touching shared files (especially `shim.py`) triggers every guard simultaneously. Awareness speeds resolution; this is the first documented instance.

- **Rule change → AGENTS.md:** **none.** Two soft-lessons at 1 application each: (i) scope guard cascade pattern — new, below ≥3 bar, documented here; (ii) pre-PR `ruff check` discipline — `import fcntl` was a self-caught pre-merge issue. Both below promotion bar.

- **What's NOT covered:**
  - **`.claude/settings.json` propagation to agents/2 and agents/3** is an operator-side step; the files were created in those worktrees but are not tracked in the PR diff.
  - **Nonce multi-call follow-up** (carried forward from #44/PR#46 retro) — still no issue filed; still future-watch.
  - **memory.md size post-retro.** Pre-retro: 394 lines (after #57 retro landed). Actual post-retro: 416 lines (`wc -l` verified). **Consolidate stage fires on this rrr.**
