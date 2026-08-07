# URE-Loop v0.9 — reconciliation with the bstSA engineer loop

**Date:** 2026-08-07 · **Source:** [`docs/research/ure-loop-v0.9.md`](../research/ure-loop-v0.9.md)
**Prior version:** [`ure-loop-v0.4.md`](../research/ure-loop-v0.4.md) (superseded the same day; retained because ADR-0009 rev 4 was decided against it)
**Corrects the factual basis of:** [ADR-0009](../adr/0009-work-package-authority.md) line 167 · [#450](https://github.com/bstBizEra/bst-sa/issues/450)
**Status:** Record of what the readable source changes. Decides nothing on its own.

---

## 1. Three corrections, recorded rather than edited out

This file was written against **v0.4** and revised twice under SARCHI review. **v0.9 arrived the same day** and moves three things. They are listed first because two of them were load-bearing claims of the earlier draft.

| Earlier claim | v0.9 |
| --- | --- |
| *"URE-Loop contains no `G0–G7`"* | **False for v0.9.** §10 defines all eight gates with authorization decisions and evidence requirements |
| *"Author unattributed; first externally-authored doc in `docs/research/`"* | **False.** v0.9 self-identifies **Developer: BST**. This is bstSA's own upstream framework, not a third-party import |
| *"URE-Loop contains no `R0–R4`"* | **Still true.** Neither v0.4 nor v0.9 defines a risk-tier scale. §9's `EBIV R1-R5` is a human ballot-voting rule, not a risk taxonomy; §12 classifies **ballots** A–D, not risks |

**ADR-0009's `risk_tier` exclusion survives unchanged**, and its corrected basis is unaffected: the tier vocabulary #450 attributed to URE-Loop still has no located definition in either supplied version.

**The `G0–G7` exclusion also survives — but the reason moves**, from "not in the source" to "in the source, and colliding with three numberings already here." See §4.

## 2. What v0.9 adds

§§1–6 are byte-identical to v0.4. New: **§7** Agentic ADR Engine · **§8** Continuous State & Telemetry Reconciliation · **§9** Governance & Analytical Review Lens Binding · **§10** Enterprise Documentation & Stage-Gate Standard · **§11** Core Engineering Skills & Capability Matrix · **§12** Project Ballot Governance.

## 3. Auto-merge — refused, on bstSA's grounds

An earlier draft of this section was headed *"v0.9 forbids its own auto-merge clause"* and argued the refusal from the source. That claim is withdrawn below; the heading is corrected rather than deleted so the correction is legible.

§6.5 and §8.3 have an agent run `gh pr merge --squash --delete-branch` on a rubric score ≥85. §9 and §12, added in the same document, appear to say it may not — **this table is accurate as to what those clauses contain; the inference drawn from it below is the part that was withdrawn**:

| v0.9 clause | Text |
| --- | --- |
| §9 Strict Authority Separation | `execution_authority: false`, `approval_authority: false` · *"Final release authority remains with human operators (`approver: BizEra`)"* |
| §9 Boundary 3 | *"NOT an Authority over ADRs: Does not supersede human ADR dispositions"* |
| §9 Boundary 4 | *"NOT a Quorum Contribution: Cannot count toward formal release quorum"* |
| §12.3 | *"AI Agents **do not vote** on ballots as human voters or count toward human quorums"* |
| §12 Class A | Production releases require **100% mandatory roles and ≥75% total quorum**, ≥75% or unanimous approval |

The withdrawn inference ran: *merging to `main` is the exercise of approval authority; §9 grants an agent none; §12 Class A puts production releases behind a human quorum; so §6.5 hands an agent the one action all of that exists to withhold.*

**It is over-read.** The earlier draft offered two readings of the apparent contradiction, both favourable to the conclusion it had already reached, and omitted the two that are not. SARCHI supplied them:

- **§9 is seat-scoped.** Its box is headed `ANALYTICAL REVIEW LENS SEAT`, scope "Staff Architect Lens", and §9.1 seats only that lens. The four boundaries bind a *review persona*, not §6's Autonomous Git Lifecycle Engine.
- **v0.9's own Practical Implementation Workflow refutes the "layered on without revisiting" reading outright.** Written *for* v0.9, downstream of §§7–12, step 6 re-affirms *"if score ≥ 85, auto-merge to `main`"* — and **tightens** it with G3/G4 checks and ballot certification rather than dropping it. It also puts merge at G3/G4 while G6 is the separate production gate, so §12 Class A "Production Releases" is **not** merge in v0.9's own vocabulary.

**`main` merges are Class-A-shaped in bstSA — that is a fact about this repo, which has no G6, not a reading of the source.** Stating it as "either way" crossed that line.

So the refusal stands, and **it does not rest on v0.9 §9.** It rests on bstSA's own grounds, which are sufficient on their own — and citing §9 here would in any case contradict §5 below, which rules that §9 and §12 are *not in force in this repo and nothing should be written as though they are*. §9 remains worth reading as independent corroboration that this framework's authors also think an agent should not hold approval authority. It is not the authority.

- `main` is **not** branch-protected (the API returns 403 on this plan), so nothing mechanical would stop an auto-merging agent. `AGENTS.md` is explicit that CI is a signal, not a gate.
- `--delete-branch` **cost a PR on 2026-08-06**: merging #445 with it deleted #446's base branch, GitHub auto-closed #446, and then permanently refused to reopen it (*"state cannot be changed. The … branch was force-pushed or recreated"*). Four recovery attempts failed; the work continued as #456. That was a human who knew the repo. §6.5 hands the same command to an agent that does not.

### On the rubric itself

The score is **not** self-assessed — v0.9 §1 spawns three independent reviewer personas and the diagram routes all three into the grade. An earlier draft of this file called it self-assessment and was wrong; the correction is kept here rather than removed. bstSA runs the same shape and it works: REV broke a detector ENGIN had tested, SARCHI caught an ADR arguing from a stale exploit twice.

What a panel cannot grade is what it is never shown. Three defects this session shipped or nearly shipped with a green suite and no reviewer in the loop — a console script raising `ImportError` under **986 passing tests**; three more console scripts deleted for six weeks; a status board rendering a 404 as `(no open missions)` at exit 0. Two others were caught pre-merge by REV and SARCHI and **support** the panel. A sixth was red on Windows CI, which §6.5's conjunction would itself have blocked — counter-evidence, recorded as such.

The objection is therefore narrow and real: **an automatic merge guarantees nobody looks.**

### Refuse vs. untriggered — the line

*"Untriggered, not rejected"* is a **trigger test, and a trigger test has meaning only over capability *additions***, withheld because nothing is blocked without them. **A HARD INVARIANT has no trigger condition by construction.** §6.5 does not add a capability; it removes a control. Asking what would license removing the human merge gate presupposes it is tradeable, which is the proposition the invariant denies. Capability additions get the trigger test; invariant removals get refused.

## 4. §10's G0–G7 — the collision is now concrete

v0.4 gave no gate definitions, so the collision argument was precautionary. v0.9 §10 defines all eight, and bstSA already carries **three** numbering systems:

| Axis | Range | Answers |
| --- | --- | --- |
| DEV Glossary stages (`glossary-source-v1.0.md`) | **1–14** | *What kind of work is this?* |
| Maturity gate (`.claude/ARCHITECT.md`) | **0–7** | *Is building it justified now?* |
| Governance stages (`docs/governance/stage-N-*.md`) | **0–16** | *Which lifecycle phase?* |

`docs/governance/dev-glossary/regulation.md` §2 is literally headed *"Two axes — do not conflate them"*, and the repo already fails that: glossary Stage 4 is Backend & API while `stage-4-system-architecture.md` is System Architecture. `con_agents/SARCHI.md` indexes against the governance axis rather than the binding regulation — SARCHI raised that against itself and it needs an `rrr`.

**URE-Loop §10's G0–G7 would be a fourth**, and it collides head-on with the maturity gate, which is also 0–7 and means something else entirely (*justified now?* vs *what approval has this passed?*).

`AGENTS.md` § DEV Glossary makes this a hard stop, not a preference: *"Reference terms, never silently redefine."* **Disposition: not adopted. Reconcile or rename first.** The three questions — *what kind of work · is it justified now · what approval has it passed* — are genuinely distinct and collapsing any pair loses a control.

Same for §10's `docs/pack/` 13-folder topology: `docs/governance/` already holds a 17-stage structure, so adopting it means a second documentation tree.

**But "not a gap being filled" was too strong.** Grepped `docs/governance/`: **zero hits** for `pentest`, `SBOM` or `SAST`. Folders 05, 07 and 09 cover surfaces bstSA genuinely does not document. The correct disposition is the same one this file gives §8.1–8.2 one row away — **not applicable**: there is no deployed service to pentest, no published artifact whose SBOM anyone consumes, and the last release is seven versions stale. If a real deployment appears, those three folders describe work that will need doing, and the topology question can be revisited then.

## 5. §9 and §12 do not resolve against this repo

§9 declares `DEC-URE-ARCHITECT-LENS` *"IN FORCE via AGENTS.md §26.2"*. **bstSA's `AGENTS.md` has no §26.2 and no numbered sections at all.** Grepped across `AGENTS.md` and `docs/governance/`: no `§26.2`, no `EBIV`, no `agent-identity-register.json`, no `BAL-GOV`, no `DEC-URE`. The `approver: BizEra` role has no counterpart in this repo's governance.

So §9 and §12 describe a binding that is in force in **some** repo's `AGENTS.md` — not this one. They are cited above for what they say *about agent authority*, which is sound and which bstSA independently agrees with. They are **not** in force here, and nothing should be written as though they are.

## 6. §11 — the one section worth adopting, and bstSA already learned it the hard way

§11's **Skill 5, Verification Before Completion**, is marked the *#1 Mandatory Control*:

> *"No `DONE` status is accepted without fresh command execution logs and verified runtime output. Unverified edits remain classified as incomplete."*

**That is the single lesson of session 2026-08-06/07, arrived at independently and paid for in full.** `bst-coffee` shipped a console script that raised `ImportError` on every invocation for the entire life of the entry point, under 986 passing tests, because every test called `main()` directly and none went through the command a user types. What found it was typing the command.

`AGENTS.md` has no such rule. What this session did instead was enforce it ad hoc, in prompts: every ENGIN and REV brief required real command output and a mutation proving each new test could fail, and it caught things every time — including `uv run --frozen pytest` detecting zero steps while the suite stayed green.

**This is a Rule Promotion candidate, not an import.** § Rule Promotion requires ≥3 clean applications, or a failure recurring ≥2 times, or a revert. The bar is met several times over by this session alone. It belongs in `AGENTS.md` via an `rrr` docs PR, cited to bstSA's own occurrences — with §11.5 noted as independent corroboration, not as the authority.

§11's other skills largely restate existing bstSA practice (traceability, TDD, systematic debugging, subagent isolation). **Skill 7's structured subagent statuses** — `DONE`, `DONE_WITH_CONCERNS`, `BLOCKED`, `NEEDS_CONTEXT` — are a small, real improvement on the free-text summaries currently used, and cost nothing. Worth an issue; not urgent.

## 7. Disposition table

| v0.9 | Disposition |
| --- | --- |
| §1 panel · §2 Tier-3 review | Already present — ARCHI / ENGIN / REV + SARCHI, sequentially. bstSA routes one task to one pane (a promoted hard rule); parallelism here is operator-side, not seat behaviour |
| §3 rubric | Usable as a checklist. **Refused as a merge threshold** |
| §4 skill synthesis | Present in two tiers. `memory.md` has no bar — that is the tier matching automatic distillation. Promotion into `AGENTS.md` needs an objective bar and a docs PR |
| §5 token architecture | **Not triggered.** ADR-0002 sets four graduation prerequisites, asks whether the waste is *irreducible* rather than large, and had already recorded ~6.4M tokens when it was deferred. This session's ~1.5M is four times smaller than evidence already ruled insufficient |
| §6.1 branch naming | **Untriggered.** `feat/<slug>` / `fix/<slug>` already fixed by § Git Conventions; changing it is churn with no defect behind it |
| §6.2 `Co-authored-by: URE-Loop Agent <agent@antigravity.local>` | **Refused.** Asserts an identity no key backs, against *"labels, not authorization"* and #205's identity-gating invariant |
| §6.3 PR synthesis · §6.4 CI watch and self-healing push | Already practised — three times in this session |
| **§6.5 · §8.3 auto-merge** | **Refused**, on v0.9 §9's own authority separation. See §3 |
| §7 Agentic ADR Engine | **Present, stricter on approval, weaker on two things.** bstSA has `docs/adr/`, MADR-lite, nine ADRs, and mandatory SARCHI review — ADR-0009 was deferred twice where §7's flow has one panel pass. But bstSA has **no §7.1 auto-detection trigger** (ADR drafting is a judgement call) and **no §7.2 mandatory ADR re-read** before future work, which ADR-0009:341-343 already names as an open defect against itself. Calling this simply "stricter" would be flattery |
| §8.1–§8.2 reconciliation | **Not applicable.** No OpenAPI surface, no IaC, no production deployment. Revisit if one appears |
| §9 lens binding | **Sound in principle, not in force here.** Its `AGENTS.md §26.2` / EBIV / identity-register references do not resolve in this repo. bstSA reaches the same result through `AGENTS.md`'s human merge gate and #205 |
| §10 G0–G7 | **Not adopted.** Would be a fourth 0–7 numbering, overlapping the maturity gate's range. Reconcile the existing three first |
| §10 13-folder pack | **Not applicable**, not "no gap". Folders 05/07/09 (security, DevSecOps, pentest) cover surfaces bstSA does not document — because it has no deployed service, no consumed SBOM, and a release seven versions stale. Revisit if a deployment appears |
| §11.5 Verification Before Completion | **Rule Promotion candidate** — the bar is already met by this session. `rrr` docs PR |
| §11.7 structured subagent statuses | Small real improvement. Worth an issue |
| §12 ballot governance | **Not triggered.** One operator; a quorum of one is not a quorum. §12.3's agent boundaries already hold here by other means |

## 8. What this changes in the repo

1. **ADR-0009** — rev 5: the `risk_tier` basis now cites v0.9, and the `G0–G7` row's reason changes from *absent from the source* to *present and colliding*. **Decisions unchanged.** Requires SARCHI.
2. **#450** — corrected again; the blocker is lifted and the G0–G7 finding is reversed.
3. **Two follow-on issues** — §11.5 promotion via `rrr`; §11.7 structured statuses.
4. **Nothing else.** No rule changes, no new agents, no new services, no new documentation tree.

## 9. Deliberately not decided here

Nothing in v0.9 is adopted by this document. The two candidates worth acting on (§11.5, §11.7) go through the repo's own instruments — Rule Promotion and an issue — because *"it is in the framework"* is not a trigger, and this file has now been wrong twice about what the framework contains.
