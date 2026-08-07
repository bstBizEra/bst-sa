# URE-Loop v0.4 — reconciliation with the bstSA engineer loop

**Date:** 2026-08-07 · **Source:** [`docs/research/ure-loop-v0.4.md`](../research/ure-loop-v0.4.md) (vendored 2026-08-07)
**Corrects the factual basis of:** [ADR-0009](../adr/0009-work-package-authority.md) line 167 · [#450](https://github.com/bstBizEra/bst-sa/issues/450)
**Status:** Record of what the readable source changes. Decides nothing on its own; ADR-0009's amendment carries the decision.

---

## 1. Why this exists

ADR-0009 and #450 both treat URE-Loop as the governing source and both cite **v0.3** at a path unreachable from this repo. ADR-0009 excluded the `risk_tier` field on that basis:

> *"Defined in URE-Loop v0.3, not readable from this repo."* — ADR-0009:167

The operator supplied **v0.4** on 2026-08-07. It is now vendored, and the citation resolves.

## 2. What the readable source does not contain

**v0.4 contains no `R0–R4` risk tiers and no `G0–G7` gates.** Neither string appears in it. The taxonomy #450 attributed to URE-Loop, and which ADR-0009 deferred on the grounds that it could not be read, is absent from the document that was supposed to define it.

Three readings, and the repo cannot distinguish them from here:

1. v0.3 defined them and v0.4 dropped them.
2. They were BST-ELF's own extension and were mis-attributed upstream.
3. They exist in a companion document not supplied.

**The disposition is the same under all three, and it is unchanged: excluded.** What changes is the reason, and the reason matters because an ADR is a record of *why*. "Deferred pending a document we cannot read" invites someone to adopt them the moment the document arrives. It arrived, and they are not in it — so the correct wording is that the vocabulary has no located definition, and adopting it would mean authoring one.

That is a stronger exclusion, not a weaker one. It is also the exact failure ADR-0009 already names for itself: #408 refused to reconstruct a roadmap's forward half because *"a fabricated roadmap is worse than a stale one — it reads as authoritative."*

**The G0–G7 numbering-collision argument is unaffected** and stands on its own: bstSA already carries glossary Stages 1–14, the maturity gate 0–7, and `docs/governance/stage-N-*.md` 0–16. A fourth numbering lands in a repo that cannot keep three straight.

## 3. The one hard collision — §6.5 Auto-Merge

> **§6.5:** *"If `Rubric Score >= 85` AND all CI checks are green AND no breaking API changes are detected → agent triggers `gh pr merge --squash --delete-branch`."*

This is not a preference difference. It contradicts a bstSA **HARD INVARIANT**, which `AGENTS.md` § Lean Engineering defines as never traded away:

> *"💬 …a **human** merges. Never `gh pr merge` without explicit human instruction."*

Three reasons it must be refused rather than adapted:

**(a) Nothing mechanical would stop it.** `main` is not branch-protected — the GitHub API returns 403 for the protection endpoint on this plan. `AGENTS.md` is explicit that CI is a signal, not a gate, and that the human gate plus REV's verdict is the only thing holding the line. An auto-merging agent removes the only real control and leaves a rubric score in its place.

**(b) The rubric's inputs are the ones already known to go quiet — but the panel behind it is not the weak part, and an earlier draft of this document got that wrong.**

The score is **not self-assessed.** v0.4 §1 spawns three independent reviewer personas and the diagram at `ure-loop-v0.4.md:64` routes `R_ARCH & R_SEC & R_DEV --> GRADE`. That is structurally what bstSA already runs, and this session says it works: REV broke a detector ENGIN had tested and proved the break with a probe workflow; SARCHI caught an ADR arguing from a two-day-stale exploit, twice. **An adversarial agent panel is effective, and any argument that depends on calling it self-assessment is false.**

What the panel does *not* see is narrower, and the honest version of the claim covers three of six rows:

| Defect | Panel + green CI, at the moment it would have merged |
| --- | --- |
| `bst-coffee` console script raising `ImportError` on every invocation, under **986 passing tests** | **Would have passed.** Suite green, no reviewer in the loop, nothing to grade |
| Three more console scripts deleted by a concurrency PR, gone six weeks, named as shipped in six governance docs | **Would have passed.** A deleted command is absent, not broken |
| `bst-coffee status` rendering a 404 as `(no open missions)` at exit 0 | **Would have passed.** Byte-identical to healthy |
| `uv run --frozen pytest` invisible to the workflow check — 0 steps detected, suite green | Caught pre-merge **by REV**. Supports the panel |
| ADR-0009 rev 1 arguing from a closed exploit | Caught pre-merge **by SARCHI**. Supports the panel |
| A test asserting an absolutised path, green locally, red on Windows CI | **Counter-evidence.** §6.5's gate is a conjunction including "all CI checks green", and #453 was red — §6.5 as written would have blocked it |

So the rubric argument is worth exactly three rows, and those three share one property: **they shipped when nobody was reviewing, because nothing looked wrong.** A panel grades what it is shown; the first three were never shown to anyone, and a merge gate that fires automatically is a gate that guarantees nobody looks.

That is a real but limited objection. The argument that actually carries the refusal is (c).

**(c) `--delete-branch` cost a PR today.** Merging #445 with that flag deleted the base branch of #446, which GitHub auto-closed and then **permanently refused to reopen** (`state cannot be changed. The … branch was force-pushed or recreated`). Four recovery attempts failed; the work continued as #456 with a new number. §6.5 prescribes exactly that command, executed by an agent, with no human in the loop to notice the stacked child.

**Disposition: §6.5 is refused, not deferred — and the distinction is not a stylistic one.**

*"Untriggered, not rejected"* is a **trigger test, and a trigger test only has meaning over capability *additions*** — things that expand what the system can do, withheld because nothing is blocked without them. That is the set it was applied to in ADR-0009: §3's agent roles, §7's services, G0–G7, the budget and RTM fields. Every one is additive and reversible; when a task is blocked, the blockage is the trigger and the thing gets built.

**A HARD INVARIANT has no trigger condition by construction.** §6.5 does not add a capability — it removes a control. There is no future task whose blockage would license removing the human merge gate, because the entire content of the invariant is *"this one is not on the table."* Asking what would trigger its removal presupposes it is tradeable, which is the proposition the invariant denies — a category error that quietly converts an invariant into a preference.

So: **capability additions get the trigger test; invariant removals get refused.** §6.5 and §6.2 are invariant removals. §6.1 is an addition and is untriggered. bstSA already implements §6.3 (rich PR synthesis) and §6.4 (CI watch and self-healing push) — by hand, three times in this session — and both are compatible with the human merge gate. Only the merge step is incompatible, and it is the step that cannot be undone.

## 4. §3's rubric — usable as a lens, refused as a merge threshold

The 100-point weighted rubric is a reasonable *checklist*, and the panel producing it is independent — see §3(b). It is refused only as an **automatic merge threshold**, because of what happens on the other side of the threshold, not because of how the number is produced.

There is also a scale mismatch. `0.10(Execution Speed & Test Latency)` weights latency as a tenth of merge-worthiness. bstSA's Lean gate deliberately refuses to trade correctness for any efficiency gain, and its money-correctness and fail-closed-L0 invariants are not weighted at all — they are absolute. A weighted sum cannot express "this one may never be traded", which is precisely what a HARD INVARIANT is.

## 5. What bstSA already has, under other names

| URE-Loop v0.4 | bstSA today |
| --- | --- |
| §1 three-persona review panel | ARCHI / ENGIN / REV seats + SARCHI above them. Distinct lenses, and this session's evidence says lens *diversity* is what works: REV broke a detector ENGIN had tested, then ENGIN rejected REV's suggested patch with a better one |
| §2 Tier-3 parallel panel review | **Not claimed.** bstSA routes one task to one pane — 🚫 *One pane per task* is a promoted hard rule. Panel review here is sequential (ARCHI → ENGIN → REV → SARCHI), and parallelism is an operator-side convenience, not a seat behaviour |
| §4 skill & memory synthesis | **Two tiers, and only the upper one is stricter.** A lesson lands first in `memory.md`, which has **no bar at all** — that is the tier matching v0.4's automatic distillation. Promotion from there into `AGENTS.md` requires ≥3 clean applications, or a failure recurring ≥2 times, or a revert, plus a docs PR citing the trigger. bstSA is stricter about what becomes *constitutional*, not about what gets recorded |
| §5.4 subagent context isolation | `AGENTS.md` § Token discipline — subagents return structured summaries, never raw dumps |
| §5.5 search/replace diffs | The editing tools already work this way |
| §6.3 rich PR synthesis | Standard practice; every PR in this session |
| §6.4 CI watch + self-healing push | Done manually three times this session (#446, #453 Windows, #453 wording) |

## 6. What is genuinely new, and whether it is triggered

`AGENTS.md` gates capability on *"add capability only when a real task is blocked without it."*

| Candidate | Triggered? |
| --- | --- |
| **§5.1 static KV prefix caching · §5.2 Tree-sitter AST pruning · §5.3 model cascading** | **No.** [ADR-0002](../adr/0002-context-compression-gateway.md) sets four graduation prerequisites and this clears none of them. Its prerequisite asks whether the waste is **irreducible** — *not discipline-fixable* — and a token count does not answer that. Decisively: **ADR-0002 already recorded ~6.4M tokens** (`0002:11`, two ~3.2M deep-research runs) and SARCHI deferred anyway. This session's ~1.5M is **four times smaller than the evidence that was already ruled insufficient.** §5 is a good *shape* for the gateway if it is ever built, and that is all it is today |
| **§2 Tier-2 selective test execution (<1s)** | **No.** The full suite is 1099 tests in ~29s. Nothing is blocked. Revisit if the suite passes ~2 minutes |
| **§2 Tier-1 LSP/AST diagnostics (<100ms)** | **Already present** via the editor; not a repo capability to build |
| **§6.1 `feature/ag-{issue}-{slug}` naming** | **No.** `AGENTS.md` § Git Conventions already fixes `feat/<slug>` / `fix/<slug>`. Changing it is churn with no defect behind it |
| **§6.2 `Co-authored-by: URE-Loop Agent <agent@antigravity.local>`** | **No, and it would be a regression.** That trailer asserts an identity no key backs. `AGENTS.md` already warns that self-asserted agent labels are *"labels, not authorization"*, and #205's identity-gating is a HARD INVARIANT |

## 7. What this changes in the repo

1. **ADR-0009:167** — the `risk_tier` exclusion reason is rewritten. Outcome unchanged; basis corrected. Requires SARCHI, per `AGENTS.md` § Governance Authority.
2. **#450** — the "governing source is unreadable" blocker is lifted, and replaced by the narrower finding in §2 above.
3. **Nothing else.** No rule changes, no new agents, no new services. §6.5 is refused, not deferred: an autonomous merge is not a capability bstSA is waiting for a trigger to add.

## 8. What is deliberately not decided here

Nothing in URE-Loop v0.4 is adopted by this document. §5's token architecture was the one candidate that looked live, and against ADR-0002's own prerequisites it is not — see §6. If the gateway is ever built, §5 is a good shape for it; that is a note for whoever builds it, not a decision.

Adopting a 70–85% cost-reduction claim because a document asserts it would be the same mistake as adopting a risk taxonomy because a document was said to contain one. **An earlier draft of this file made a smaller version of that mistake in the other direction** — it argued against §6.5 by calling the rubric self-assessed, which the source contradicts three files away. The corrections are kept visible in §3(b) rather than edited out.
