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
