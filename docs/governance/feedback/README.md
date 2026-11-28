# External feedback intake + synthesis (D6, issue #6)

Loop 3 of Loop Engineering (Ng, The Batch 2026-06-30; SARCHI decision D6,
2026-07-08): external observations about the **product** flow in through a
labeled intake, and a periodic SARCHI synthesis clusters them into spec
changes → missions.

## Intake

- **Label:** `feedback` on `bstBizEra/bst-sa` (GitHub). Until 2026-11 this was
  a Gitea label; the local Gitea and its issues were lost in the October 2026
  machine reinstall, and ADR-0007 keeps GitHub as the platform.
- **Template:** `.github/ISSUE_TEMPLATE/feedback.md` — required fields:
  observation (what happened, product not process), source
  (`operator | user | bpro-operations | production`), date, impact, evidence
  link. bPro operating experience via M-BPRO-1 explicitly qualifies as a
  source.
- Feedback issues carry **no mission labels** — they are raw intake, not work
  orders.

## Routing test — feedback vs rrr (binding, per D6)

**rrr = process retro** (how the loop ran); **FBS = product retro** (what the
product does in the world).

> Ask: "Is this an observation about what the PRODUCT does in the world, or
> about how the AGENT LOOP ran?" Product → `feedback` label (FBS pipeline).
> Process/workflow → rrr. An observation about agent workflow goes to rrr,
> not the feedback label.

## Synthesis (FBS records)

A SARCHI-run pass clusters open `feedback` issues into a synthesis record:

- **Location:** `docs/governance/feedback/FBS-<YYYY-MM-DD>.md`
- **Required sections:**
  1. `## Clustered themes`
  2. `## Spec deltas proposed`
  3. `## Missions filed / updated`
  4. `## Feedback issues linked`

**Closing rule:** a feedback issue closes **only** by link to an FBS record or
a mission — nothing evaporates.

## Cadence

Phase close or ~weekly, whichever comes first — **human/coach-triggered,
never agent-polled** (the L0 fence forbids autonomous polling). The cadence
owner is SARCHI, who lives outside the fence.

## FBS record template

```markdown
# FBS-<YYYY-MM-DD> — feedback synthesis

## Clustered themes
- <theme>: issues #<n>, #<m> — <one-line summary>

## Spec deltas proposed
- <requirements-language amendment> (target issue #<n>)

## Missions filed / updated
- #<n> [M-<ID>] <title> (filed | updated)

## Feedback issues linked
- #<n> → <FBS section or mission>; closes with this record: yes/no
```
