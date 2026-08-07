<!--
ADR convention (MADR-lite). File: docs/adr/NNNN-kebab-title.md.
Sections: Title · Status · Context · Decision · Consequences.
Status vocabulary: Proposed / Accepted / Superseded by ADR-NNNN.
-->

# ADR-0009: Work-package authority — bind capability to the task, not to the agent

**Status:** Accepted — **shape only; implementation untriggered** pending [#452](https://github.com/bstBizEra/bst-sa/issues/452) and a named blocked task. No implementation or migration is performed by this ADR.
**Date:** 2026-08-07
**Deciders:** SARCHI (conditional approve with mitigation, rev 2 + M1–M3); draft by the operator seat
**Issue:** [#450](https://github.com/bstBizEra/bst-sa/issues/450)
**Adopts:** BST-ELF §5 only. §3, §7 and G0–G7 are deferred — see #450.
**Revision:** rev 5. Rev 2 addressed SARCHI's Defer conditions D1–D6; rev 3 applied mitigations M1–M3 and condition 0; rev 4 corrected the `risk_tier` basis once the source became readable; **rev 5 corrects the `G0–G7` basis after URE-Loop v0.9 arrived the same day and turned out to define the gates rev 4 said were absent.** Both decisions are unchanged; twice now only the stated reason was wrong. Reversals are recorded inline rather than edited out — a decision record that hides its own corrections is worth less than one that shows them, and this row has been corrected twice in one day.

---

## Stage-Gate

Per `.claude/ARCHITECT.md` § Stage-Gate, mandatory for a new architecture proposal.

- **Stage (0–7):** **2 — concept-map.** This maps an external framework onto what
  the tree already has and decides which one piece to keep. It builds nothing.
- **Decision:** **Continue self-exercise** for §5 · **Reject (over-engineering)**
  for §7's eleven services and three apps · **Defer to roadmap** for §3's agent
  roles, G0–G7 and the RTM/evidence fields.
- **Over-engineering risk:** importing *vocabulary* faster than *mechanism* — a
  signed envelope full of fields no enforcement point reads. The exclusion table
  below is the specific defence, and rev 2 exists because the first draft did not
  apply that test to its own adopted set.
- **If Continue:** the minimal next exercise is the implementing PR for the three
  adopted fields, gated on the conditions in § Consequences. No further BST-ELF
  layer is authorized by this ADR.
- **Glossary stage(s):** **6** (Authentication, Authorization & Security) as the
  primary, **7** (Architecture & Infrastructure) and **13** (AI/Agent) as
  touched. No later-stage deliverable is pulled in early: the RTM, evidence-ledger
  and release-controller concepts from BST-ELF are Stage 8/10 work and are
  explicitly deferred rather than partly modelled.

## Context

### How authority works today

Two signed artifacts govern a seat, both under the same Ed25519 operator trust root:

| Artifact | Binds to | Lifetime | Carries |
| --- | --- | --- | --- |
| `keys/manifest-agent<N>.json` | **the agent** | ~7 days (`issued_at` → `expires_at`) | `bash_exec`, `file_write`, `mcp_tool` glob lists |
| `MissionEnvelope` (`maw/mission.py`) | **the task** | one dispatch | `issue`, `agent`, `steps`, `ts`, `nonce` |

The manifest says what a seat may do. The mission says what it was asked to do.
**Nothing says what a seat may do *for this task*.** A seat dispatched to fix a
docstring holds exactly the authority of one dispatched to change the L0 gate;
the narrowing is supplied by the agent's compliance with the issue text, which is
to say by nothing enforceable.

### What is already closed — and why it matters here

`43ea30e` (**#430**, 2026-08-05) made `shim.py` refuse shell-escape forms
*before* consulting any capability, so that "no grant, however broad, can
authorize them" (`shim.py:697-699`). Probed against the real function:

```text
_bash_exec_hazard("git -c alias.z='!sh' z")  ->  'git_global_option:-c'   DENY
_bash_exec_hazard("git -C /tmp status")      ->  'git_global_option:-C'   DENY
```

`tests/test_l0_shim.py:739-744` proves a manifest *explicitly granting the exploit
string* is still refused, and `tests/test_l0_hook_gate.py:796-812` proves it
through the real hook subprocess under `BST_L0_ENFORCE=1`.

> **Supersession, recorded because the chain would otherwise resolve to a stale
> terminal.** `docs/research/git-worktree-substrate-2026-08.md:128-193`
> (2026-08-04) documents `git *` admitting `git -c alias.x='!cmd'`. **That finding
> was closed the following day by #430.** Rev 1 of this ADR cited it as live
> evidence, having reproduced it in an unfenced `vily` shell — which shows that
> `git` can execute shell and shows nothing about whether L0 denies it to a
> fenced seat. `memory.md:10` already recorded the fix. Caught by SARCHI (F1).

The design that closed it is the precedent this ADR builds on: **a hazard the
capability system must not be able to buy.** It is the right instrument for a
form that is *never* legitimate.

### What is open — and why a hazard rule cannot fix it

`_bash_exec_hazard` returns `None` for any first token other than `git`
(`shim.py:1054-1055`). Every manifest grants `uv run *`. Probed:

```text
_bash_exec_hazard('uv run bash -c "id -un"')  ->  None
_bash_exec_hazard('uv run pytest')            ->  None
```

`None` falls through to capability matching, where `fnmatch(cmd, "uv run *")`
allows it. **`uv run bash -c <anything>` is arbitrary shell, granted to all three
seats, today.** Tracked at [#452](https://github.com/bstBizEra/bst-sa/issues/452).

This is the motivating case, and it is stronger than the one it replaces
precisely because **the #430 instrument does not reach it.** `uv run pytest` is
the seats' daily bread, so `uv run` cannot be declared a hazard; the legitimate
and the illegitimate use share a prefix. What distinguishes them is *the task* —
a seat reviewing a PR has no business spawning a shell, and a seat running the
suite does. Task-scoped authority is the lever that a hazard rule structurally
cannot be.

### Why the mission envelope is the right place

`maw/mission.py` is already the pure, fail-closed verify core; it already signs a
fixed field set with the same trust root as `mint-manifest.py` and mirrors that
script's canonical serialization byte-for-byte. Extending it is rung ⑥ of the
minimality ladder — the minimum change to existing code — where a Work Package
Contract Service (BST-ELF §4) would introduce a second kernel alongside the small
one this repo grew from measured need.

### Rung ② was cheaper, and it closes the motivating case

That comparison is sound and §4 loses it — but it was the *only* alternative rev 2
weighed, and **rung ② of the ladder was never asked** (SARCHI Q4):

> **Narrow the manifest globs.** `uv run *` → `uv run pytest *`, `uv run ruff *`,
> `uv run mypy *`. Three JSON files and a re-mint. Zero code, no wire break, no
> new trust-bearing input to the enforcement core, no replay surface, no new
> invariant, no M6 gate.

That is #452's job, and it closes the entire motivating case above. Rev 2 stated
both halves of this and never joined them — it tracked the hole at #452 and then
called #452 *"independent of this ADR."* Independent in mechanism, yes;
**but #452 removes this ADR's trigger**, and that is the Phase 3 gate applying.

What survives is the shape, not the urgency. Narrowing the globs does not deliver
per-task binding: afterwards a seat still holds one authority across every task
it performs, and the diagnosis above stands. What does not survive is the claim
that it must be built now.

**This ADR must pass the test it administers to everything it defers.** It calls
§3, §7, G0–G7 and every excluded field *"untriggered, not rejected"* — and rev 2
did not apply that formula to itself. It does now: the status line says so, and
condition 0 below gates implementation.

## Decision

**Extend `MissionEnvelope` with a signed scope block. Effective authority becomes
the intersection of the manifest and the work package; a work package may only
narrow, never widen.**

### Adopted — the fields an existing matcher can enforce

| Field | Enforced by |
| --- | --- |
| `allowed_paths`, `prohibited_paths` | the shim's existing `file_write` matching, narrowed per task |
| `allowed_commands` | the shim's existing `bash_exec` matching, narrowed per task |

Three fields. That is the whole adopted set, and it is deliberately smaller than
rev 1's.

### Excluded — and the test applied evenly

The criterion is **not** "declared vs enforced" but **"does the field read as a
control?"** A field that purports to constrain authority while nothing enforces it
is actively harmful: a human or agent reading the envelope infers a fence that is
not there. Descriptive metadata is merely inert.

| Excluded | Reads as a control? | Reason |
| --- | --- | --- |
| `max_iterations`, `max_duration_minutes` | **Yes** | No Budget Controller exists anywhere in the tree — and `verify_mission` is defined as pure: "no IO, no shelling out, no network, no clock" (`mission.py:9`). A clock-free, stateless function cannot enforce a duration or count an iteration. These are not merely unread; they are *unreadable by the component this ADR would put them in*. **Rev 1 adopted them, and in doing so suspended this ADR's own criterion for one row (SARCHI F2).** |
| `stop_conditions` | **Yes** | `interrupts.py` maps *controller actions* (`await_approval`, `await_ci`) to human gates. It has no concept of `repeated-failure` or `destructive-action`. Rev 1 claimed it as the reader; it is not. Same test, same outcome. |
| `risk_tier` (R0–R4) | Yes | **The vocabulary has no located definition.** Rev 1–3 said it was "defined in URE-Loop v0.3, not readable from this repo". The operator supplied **v0.4** and then **v0.9** on 2026-08-07, both now vendored — **neither defines a risk-tier scale.** (v0.9 §9's `EBIV R1-R5` governs human ballot voting; §12 classifies *ballots* A–D, not risks.) Adopting the tiers would mean authoring the scale, not importing it. #408 refused to reconstruct a roadmap's forward half because *"a fabricated roadmap is worse than a stale one — it reads as authoritative."* A fabricated risk scale reads the same way and would gate real decisions. See [`docs/governance/ure-loop-reconciliation.md`](../governance/ure-loop-reconciliation.md) |
| `gate` (G0–G7) | Yes | **Reason changed in rev 5; decision unchanged.** Rev 4 said the gates were absent from the source — true of v0.4, **false of v0.9**, whose §10 defines all eight with authorization decisions and evidence requirements. They are excluded because they *collide*: bstSA already carries three numberings (glossary Stages 1–14, the maturity gate 0–7, governance stages 0–16) and already conflates two of them. G0–G7 would be a **fourth**, overlapping the maturity gate's range while meaning something else — *what approval has this passed* vs *is building it justified now*. `AGENTS.md` § DEV Glossary: *"reference terms, never silently redefine."* Reconcile or rename first |
| `rtm_ids`, `evidence_destination` | No — inert | No RTM service, no evidence ledger. Excluded as drift hygiene, not as a safety matter. Honest about which argument is doing the work |
| network / environment / `production_access` | **Yes** | L0 enforces none of them. Declaring authority nothing checks is worse than declaring none |
| `required_controls` | Yes | CI already fixes the control set. A per-task list is a second, quieter source of truth |
| `acceptance_criteria`, `non_goals` | No — inert | The GitHub issue is the system of record; duplicating them lets them disagree |

Every exclusion is **deferred to a `v2` envelope, not rejected.** The `v` field
below makes later addition a clean versioned change rather than a breaking one,
so "exclude now, add when the reader exists" costs nothing.

#### On G0–G7 specifically

`docs/governance/dev-glossary/regulation.md` §2 is headed *"Two axes — do not
conflate them"*: glossary **Stages 1–14** (scope) and the maturity gate **Stages
0–7** (`.claude/ARCHITECT.md`). A third live numbering exists —
`docs/governance/stage-N-*.md`, 0–16 plus extensions — and it collides with the
glossary directly: glossary Stage 4 is Backend & API while governance `stage-4`
is System Architecture. SARCHI's own role file indexes against the governance
axis rather than the binding regulation (F6), a discrepancy SARCHI raised against
itself and which needs an `rrr`. Importing G0–G7 would make a fourth numbering in
a repo that cannot keep three straight. **Reconcile or rename first; G0–G7 must
not supersede either existing axis** — they answer three different questions
(*what kind of work* · *is it justified now* · *what approval has it passed*) and
collapsing any pair loses a control.

### Three invariants

1. **Intersection, never union.** Effective authority is
   `manifest ∩ work_package`. A widening envelope is **rejected visibly at
   dispatch**, never silently clamped, so the mistake surfaces where it was made.
2. **Scope is inside the signature.** The new fields join `_SIGNED_FIELDS`. Scope
   outside the signed set is advisory text anything with pane access could
   rewrite — the exact threat `maw/mission.py` was written against.
3. **A work package is bounded and single-use.**
   **Bounded is primary:** a signed `expires_at` scoped to one dispatch —
   **minutes, not days** — enforced statelessly, so no lost or rolled-back state
   can re-open the window.
   **Single-use is defence-in-depth:** nonce consumption is best-effort against
   whatever store is wired, and the design must not depend on it.
   **Revocation is expiry plus `l0/halt.py`.**

Invariant 3 is not optional, and rev 1 omitted it entirely (SARCHI F3).
`verify_mission` checks the signature and nothing else — no `ts` freshness, no
nonce check, no expiry; the docstring says replay tracking "is deliberately
absent here" (`mission.py:12-15`). Without the invariant this ADR would convert a
replayable *authenticity claim* into a **bearer capability with unbounded
lifetime**: a seat replays an older, validly-signed, *broader* package, every
signature checks out, and intersection-never-union does not help because the old
package was legitimately wide. That is strictly worse than the manifest it was
meant to narrow.

**Why bounded and single-use are asymmetric, against rev 2's own claim that both
halves are load-bearing (SARCHI M1).** Expiry is stateless and cannot be rolled
back. A nonce store can be deleted — and the concrete one is *seat-chosen*:
`hook_gate.py:103-112` takes its path from `BST_NONCE_LOG_PATH`, defaulting to
`tempdir/bst-nonce-{PPID}.json`, so a fresh session gets a fresh empty log and
every nonce is unspent again. Rev 2's wording also contradicted itself: the shim
runs *as the seat*, so consuming a nonce means writing the store, and "seat
cannot write it" and "consumed at the enforcement point" cannot both hold.

**And this repo already backed that mechanism out after a live outage.**
`shim.py:36-48` records nonce replay protection demoted to audit-only in PR #75,
and the M6 docstring names #68-B3 — *a file-backed nonce bricked call 2 of every
session*. Rev 2 cited that demotion while proposing an invariant it forecloses.
Short expiry is what makes the replay surface go away without a durable store,
and it is nearly free: a work package is consumed within one dispatch by
construction, so a window of minutes costs nothing operationally.

Where a genuinely seat-untamperable store is wanted, exactly one candidate exists
in the tree — `l0/sink_server.py`, the operator-side append-only HMAC-chained
audit log with `verify_chain` — but `from_env` falls back to `_NullSink` when the
sink env is unset, so making it authoritative means making the sink mandatory and
fail-closed. That is far larger than this invariant implies and is out of scope.

### Scope grammar — containment must be decidable

Rejecting a widening envelope requires deciding glob containment: is
`git commit *` inside `git *`? Subset-testing `fnmatch` patterns is fiddly, and
every matcher in `shim.py` answers the easier question — *does this concrete
string match this pattern*. An implementer handed "reject widening" with no
algorithm will err, and erring permissive is a silent widening arriving through
the invariant's own implementation (SARCHI F4).

**The constraint is grammatical, not algorithmic.** Work-package scope is
restricted to forms where containment is trivial:

- `allowed_paths` / `prohibited_paths` — **literal path prefixes**, no globs.
- `allowed_commands` — the **same shape as manifest entries**: a literal token
  prefix followed by a single trailing `*`, no interior globs.

Containment reduces to a string-prefix test — a work-package entry is inside the
manifest iff its literal prefix begins with some manifest entry's literal prefix.

**Rev 2 said `allowed_commands` took exact strings, and that would not have
survived first contact (SARCHI M2).** A REV seat's commands are discovered
*during* the task — `gh pr view 451`, `gh pr diff 451`, `gh pr checks 451`, a
dozen `git log`/`git diff` forms, `uv run pytest tests/test_x.py -k foo`. An
operator cannot enumerate those at dispatch, so the field would be left empty and
ignored, and #452's own AC-4 already names the consequence: *"a fence that stops
the team working will be turned off, which is worse than the hole."* The fix
costs nothing because the manifests already have the shape — verified across all
three, every `bash_exec` entry is `<literal prefix> *` with no interior glob. So
`uv run pytest *` is expressible and containment stays trivially decidable.

### Where the intersection is computed

Named, because it is the module-boundary question and rev 1 was silent on it
(SARCHI F5). Neither component can do it today: `verify_mission` has no access to
the manifest by design, and `ToolShim.from_env` (`shim.py:506-575`) loads a
manifest and has no concept of a mission.

**The seam is `ToolShim.from_env`**, which gains a signed work-package envelope
alongside the manifest. Two consequences follow and are accepted:

- This is a **new trust-bearing input to the enforcement core**, not the "no new
  enforcement mechanism" rev 1 claimed. It is also the surface invariant 3's
  replay attack arrives on.
- **The work-package channel must inherit `keys/`'s seat-unwritable property.**
  The manifest is safe partly because `keys/` sits outside every seat's
  `file_write` grant. A work package a seat can write — or can point the shim at
  — is not a constraint on the seat.

### Versioning

The envelope gains a signed `v`. `verify_mission` rejects an unknown version
fail-closed, as it already does every other error. Adding fields to
`_SIGNED_FIELDS` changes `canonical_bytes` output, so signatures do not survive
the change in either direction; `v` turns that into a clean refusal rather than a
confusing bad-signature verdict.

## Consequences

### Accepted costs

- **A breaking wire change.** Missions signed under the current canonical form
  will not verify afterwards. At one operator, one signing key, and missions
  dispatched and consumed within a session, the cutover is a re-mint.
- **More to write at dispatch.** Every mission acquires a scope block. Where a
  task needs the full manifest, the envelope says so explicitly.
- **The verify core barely changes.** `verify_mission`'s only differences are the
  `_SIGNED_FIELDS` set and the `v` check; the intersection is entirely shim-side.
  It stays total, IO-free, clock-free and fail-closed. Rev 2 half-carried rev 1's
  phrasing here and undersold this by half (SARCHI Q5).

### Conditions on the implementing PR — set by SARCHI, binding when it arrives

0. **Implementation is untriggered and gated.** #452 must land first, and a
   **named task must be blocked** by the absence of per-task authority before
   implementation begins. If narrowing the manifests proves sufficient in
   practice, this ADR remains an Accepted shape that was never built — **which is
   the correct outcome, not a failure.**
1. **M6 is mandatory.** `test_m6_enforcement_e2e` (`tests/test_l0_hook_gate.py:334`)
   must pass; REV **must Request Changes** on its absence or weakening. The seam
   is `from_env`, which the `AGENTS.md` rule names explicitly — so M6 is
   consequential here, not precautionary. Unit tests of `mission.py` are
   necessary and not sufficient; this repo's enforcement changes have failed at
   the deployment boundary twice (#65, #68-B3). See
   `knowledge/playbooks/verifying-enforcement-changes.md`.
2. **Lean gate `disabled`**, per `AGENTS.md` § Lean Engineering — identity and L0
   territory, where hard invariants are not traded for leanness. Recorded so it
   is not re-litigated at review.
3. **The work-package channel must be seat-unwritable**, asserted by a test, not
   a comment.
4. **A replay test is an acceptance criterion.** Re-dispatching a previously
   valid, broader work package must be refused, proven **at the subprocess
   boundary**, not only in a unit test.
5. **Widening must be proven rejected, not clamped** — a visible refusal at
   dispatch.
6. **Fail-closed on unknown `v`**, with a test.
7. **No `_SIGNED_FIELDS` change without a `v` bump in the same commit.**
8. **Return to SARCHI before merge** — a new module seam into the enforcement
   core re-triggers review (`con_agents/SARCHI.md:105`).

An implementing issue must carry conditions 1–8 explicitly. Until it exists the
traceability chain has a `task` break: obligations recorded only in an ADR nobody
is required to re-read are obligations that will be missed.

### What is explicitly not decided here

- **The `uv run` escape.** Owned by #452, independent of this ADR: a work package
  spelling `uv run *` inherits the escape unchanged. Neither blocks the other.
- **Any further BST-ELF adoption.** Deferred under *"add capability only when a
  real task is blocked without it"* — untriggered, not rejected.
- **The three-way stage-numbering collision.** Needs an `rrr`; not this PR's job.
- **Any implementation schedule.** This ADR decides a shape and builds nothing.
