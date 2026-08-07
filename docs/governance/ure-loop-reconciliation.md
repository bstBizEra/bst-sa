# URE-Loop v0.4 — reconciliation with the bstSA engineer loop

**Date:** 2026-08-07 · **Source:** [`docs/research/ure-loop-v0.4.md`](../research/ure-loop-v0.4.md) (vendored 2026-08-07)
**Supersedes the factual basis of:** [ADR-0009](../adr/0009-work-package-authority.md) line 167 · [#450](https://github.com/bstBizEra/bst-sa/issues/450)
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

**(b) A self-assessed score would have passed every defect this repo found in one day.** Session 2026-08-06/07, all evidence local:

| What shipped or nearly shipped | Would a ≥85 self-score have caught it? |
| --- | --- |
| `bst-coffee` console script raising `ImportError` on every invocation for the life of the entry point, under **986 passing tests** | No — the suite was green |
| Three more console scripts deleted by a concurrency PR, gone six weeks, named as shipped in six governance docs | No |
| `bst-coffee status` rendering a 404 as "(no open missions)" and exiting 0 | No — indistinguishable from healthy |
| `uv run --frozen pytest` invisible to the workflow-token check: **0 steps detected, no assertion fired, suite green** | No — that *is* the green-but-vacuous case |
| ADR-0009 rev 1 arguing from an exploit closed two days earlier, with the correction on line 10 of `memory.md` | No |
| A new test asserting an absolutised path, green locally, red on Windows CI | No — locally green |

Each was caught by an **independent adversarial reader** — REV, SARCHI, or CI on a platform the author was not using. None would have been caught by the author scoring their own work.

**(c) `--delete-branch` cost a PR today.** Merging #445 with that flag deleted the base branch of #446, which GitHub auto-closed and then **permanently refused to reopen** (`state cannot be changed. The … branch was force-pushed or recreated`). Four recovery attempts failed; the work continued as #456 with a new number. §6.5 prescribes exactly that command, executed by an agent, with no human in the loop to notice the stacked child.

**Disposition: refuse §6.5 and §6.1–§6.2's autonomy framing.** bstSA already implements §6.3 (rich PR synthesis) and §6.4 (CI watch and self-healing push) — by hand, three times in this session — and both are compatible with the human merge gate. Only the merge step is incompatible, and it is the step that cannot be un-done.

## 4. §3's rubric — refused as a gate, available as a lens

The 100-point weighted rubric is a reasonable *checklist*. As an **auto-merge threshold** it fails for the reason in §3(b) above: it converts an adversarial review into a self-report.

There is also a scale mismatch. `0.10(Execution Speed & Test Latency)` weights latency as a tenth of merge-worthiness. bstSA's Lean gate deliberately refuses to trade correctness for any efficiency gain, and its money-correctness and fail-closed-L0 invariants are not weighted at all — they are absolute. A weighted sum cannot express "this one may never be traded", which is precisely what a HARD INVARIANT is.

## 5. What bstSA already has, under other names

| URE-Loop v0.4 | bstSA today |
| --- | --- |
| §1 three-persona review panel | ARCHI / ENGIN / REV seats + SARCHI above them. Distinct lenses, and this session's evidence says lens *diversity* is what works: REV broke a detector ENGIN had tested, then ENGIN rejected REV's suggested patch with a better one |
| §2 Tier-3 parallel panel review | Subagent seats reviewing concurrently |
| §4 skill & memory synthesis | `rrr` → `memory.md` → § Rule Promotion. **Stricter than v0.4**: promotion needs ≥3 clean applications, or a failure recurring ≥2 times, or a revert. v0.4 "automatically distills"; bstSA requires an objective bar and a docs PR |
| §5.4 subagent context isolation | `AGENTS.md` § Token discipline — subagents return structured summaries, never raw dumps |
| §5.5 search/replace diffs | The editing tools already work this way |
| §6.3 rich PR synthesis | Standard practice; every PR in this session |
| §6.4 CI watch + self-healing push | Done manually three times this session (#446, #453 Windows, #453 wording) |

## 6. What is genuinely new, and whether it is triggered

`AGENTS.md` gates capability on *"add capability only when a real task is blocked without it."*

| Candidate | Triggered? |
| --- | --- |
| **§5.1 static KV prefix caching · §5.2 Tree-sitter AST pruning · §5.3 model cascading** | **Plausibly.** [ADR-0002](../adr/0002-context-compression-gateway.md) (Context Compression Gateway) is *Accepted and not built*; §5 is a concrete architecture for it, and this session spent roughly 1.5M subagent tokens across ten agent runs. That is the first hard measurement the ADR's "measurement seed" ever asked for. **Needs its own issue and a real before/after number — not adoption on the strength of a percentage claim in a vendor document.** |
| **§2 Tier-2 selective test execution (<1s)** | **No.** The full suite is 1099 tests in ~29s. Nothing is blocked. Revisit if the suite passes ~2 minutes |
| **§2 Tier-1 LSP/AST diagnostics (<100ms)** | **Already present** via the editor; not a repo capability to build |
| **§6.1 `feature/ag-{issue}-{slug}` naming** | **No.** `AGENTS.md` § Git Conventions already fixes `feat/<slug>` / `fix/<slug>`. Changing it is churn with no defect behind it |
| **§6.2 `Co-authored-by: URE-Loop Agent <agent@antigravity.local>`** | **No, and it would be a regression.** That trailer asserts an identity no key backs. `AGENTS.md` already warns that self-asserted agent labels are *"labels, not authorization"*, and #205's identity-gating is a HARD INVARIANT |

## 7. What this changes in the repo

1. **ADR-0009:167** — the `risk_tier` exclusion reason is rewritten. Outcome unchanged; basis corrected. Requires SARCHI, per `AGENTS.md` § Governance Authority.
2. **#450** — the "governing source is unreadable" blocker is lifted, and replaced by the narrower finding in §2 above.
3. **Nothing else.** No rule changes, no new agents, no new services. §6.5 is refused, not deferred: an autonomous merge is not a capability bstSA is waiting for a trigger to add.

## 8. What is deliberately not decided here

Whether to adopt §5's token architecture. It is the one live candidate and it deserves its own issue, its own before/after measurement, and its own ADR if it grows past configuration. Adopting a 70–85% cost-reduction claim because a document asserts it would be the same mistake as adopting a risk taxonomy because a document was said to contain one.
