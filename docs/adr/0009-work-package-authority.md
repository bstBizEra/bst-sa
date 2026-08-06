<!--
ADR convention (MADR-lite). File: docs/adr/NNNN-kebab-title.md.
Sections: Title · Status · Context · Decision · Consequences.
Status vocabulary: Proposed / Accepted / Superseded by ADR-NNNN.
-->

# ADR-0009: Work-package authority — bind capability to the task, not to the agent

**Status:** Proposed — awaiting SARCHI. No implementation or migration is performed by this ADR.
**Date:** 2026-08-07
**Deciders:** SARCHI (pending); draft by the operator seat
**Issue:** [#450](https://github.com/bstBizEra/bst-sa/issues/450)
**Adopts:** BST-ELF §5 only. §3, §7 and G0–G7 are deferred — see #450 for why.

---

## Context

### How authority works today

Two signed artifacts govern what a seat may do, both under the same Ed25519
operator trust root:

| Artifact | Binds to | Lifetime | Carries |
| --- | --- | --- | --- |
| `keys/manifest-agent<N>.json` | **the agent** | ~7 days (`issued_at` → `expires_at`) | `bash_exec`, `file_write`, `mcp_tool` glob lists |
| `MissionEnvelope` (`maw/mission.py`) | **the task** | one dispatch | `issue`, `agent`, `steps`, `ts`, `nonce` |

The manifest says what a seat may do. The mission says what a seat was asked to
do. **Nothing says what a seat may do *for this task*.**

The consequence is structural, not a bug: an agent's authority is byte-identical
for every task it performs between two mints. A seat dispatched to fix a
docstring holds exactly the authority of a seat dispatched to change the L0 gate.
The narrowing that `scope` would provide is currently supplied by the agent's own
compliance with the issue text, which is to say by nothing enforceable.

### The measurement that prompted this

Session 2026-08-06, WATCH audit of the fence. All three manifests grant
`bash_exec: ["git *"]`. Reproduced live from the root repo:

```console
$ git -c alias.zzprobe='!echo ARBITRARY_SHELL_RAN; id -un' zzprobe
ARBITRARY_SHELL_RAN
vily
```

The command begins with `git` followed by a space, so the glob admits it, and it
runs arbitrary shell. The same grant admits `git worktree add <anywhere>` — which is how a
worktree escaped to `/tmp` owned by `vily:vily`, documented at
`docs/research/git-worktree-substrate-2026-08.md:128-193` (2026-08-04).

**This ADR does not close that hole, and it is important not to claim it does.**
A per-task envelope that also spells `git *` inherits the same escape. The glob
itself must be narrowed, which is a separate change with its own issue. What
per-task authority changes is the *blast radius*: today a confused or
compromised seat holds that grant for every task until the manifest expires;
under this ADR it holds whatever the current work package granted, for that work
package only.

### Why the mission envelope is the right place

`maw/mission.py` is already the pure, fail-closed verify core, already signs a
fixed field set with the same trust root as `mint-manifest.py`, and already
mirrors that script's canonical serialization byte-for-byte. Adding scope to it
is rung ⑥ of the minimality ladder — the minimum change to existing code — where
a new Work Package Contract Service (BST-ELF §4) would be rung ⑤ at best and a
second trust root at worst.

## Decision

**Extend `MissionEnvelope` with a signed scope block. Effective authority becomes
the intersection of the manifest and the work package; a work package may only
narrow, never widen.**

### Fields adopted from BST-ELF §5

| Field | Why it is adopted now |
| --- | --- |
| `allowed_paths`, `prohibited_paths` | L0 already enforces a `file_write` glob list; this narrows it per task with no new enforcement mechanism |
| `allowed_commands` | Same, against `bash_exec` |
| `max_iterations`, `max_duration_minutes` | The Budget and Termination Controller is the one kernel service with no analogue anywhere in the tree, and runaway loops are a failure this repo has observed |
| `stop_conditions` | `maw/interrupts.py` already models typed interrupts and resolutions; this names which ones bind for this task |

### Fields deliberately not adopted

| Field | Reason |
| --- | --- |
| `risk_tier` (R0–R4) | The vocabulary is defined in URE-Loop v0.3, which is not readable from this repo. #408 refused to reconstruct a roadmap's forward half on the reasoning that *"a fabricated roadmap is worse than a stale one because it reads as authoritative."* A fabricated risk scale reads the same way, and this one would gate real decisions |
| `gate` (G0–G7) | bstSA already has a Stage-Gate 0–7 on the *maturity* axis (DEV Glossary). Two 0–7 systems meaning different things is the debt the glossary regulation exists to prevent. Reconcile or rename first |
| `rtm_ids`, `evidence_destination` | No RTM service and no evidence ledger exist. A field nothing reads is a field that drifts |
| `allowed_network_destinations`, `allowed_environments`, `production_access` | L0 has no network or environment enforcement. Declaring authority that nothing checks is worse than declaring none — it reads as a control |
| `required_controls` | CI already fixes the control set for every PR. A per-task list would be a second, quieter source of truth |
| `acceptance_criteria`, `non_goals` | The GitHub issue is the system of record for these. Duplicating them into a signed envelope means they can disagree |

The exclusions are the substance of this ADR as much as the inclusions: BST-ELF
§5 is a contract for an organisation that has an RTM service, an evidence ledger
and a risk taxonomy. bstSA has none of the three, and a signed field that no
enforcement point reads is decoration with a signature on it.

### Two invariants

1. **Intersection, never union.** The effective grant is
   `manifest ∩ work_package`. A work package naming a path outside the manifest's
   `file_write` list grants nothing. Verification must reject a widening envelope
   rather than silently clamping it, so the mistake is visible at dispatch.
2. **Scope is inside the signature.** The new fields join `_SIGNED_FIELDS`. Scope
   outside the signed set would be advisory text that anything writing to a pane
   could rewrite — which is the threat `maw/mission.py` was written against.

### Versioning

The envelope gains a signed `v` field. `verify_mission` rejects an unknown
version fail-closed, as it already does every other error. Adding fields to
`_SIGNED_FIELDS` changes `canonical_bytes` output, so signatures do not survive
the change in either direction; `v` makes that a clean refusal rather than a
confusing bad-signature verdict.

## Consequences

### Accepted costs

- **A breaking wire change.** Missions signed under the current canonical form
  will not verify afterwards. At current scale (one operator, one signing key,
  missions dispatched and consumed within a session) the cutover is a re-mint,
  not a migration.
- **More to write at dispatch.** Every mission acquires a scope block. Where a
  task genuinely needs the full manifest, the envelope says so explicitly, and
  that explicitness is the point.
- **The verify core stays pure and grows.** `verify_mission` gains the
  intersection check. It must remain total, IO-free and fail-closed.

### What this obliges the implementing PR to do

**Implementation touches the enforcement path**, so `AGENTS.md`'s hard rule
applies in full: any PR modifying `hook_gate.py`, `shim.py`, `_should_enforce`,
`check_call` or `from_env` **must** pass `test_m6_enforcement_e2e`, and REV must
Request Changes if that test is absent or weakened. Unit tests of the pure core
are necessary and not sufficient — the L0 deployment boundary is where this
repo's enforcement changes have failed twice before (#65, #68-B3). See
`knowledge/playbooks/verifying-enforcement-changes.md`.

The Lean Engineering gate is set to **disabled** for the implementing work, per
`AGENTS.md` § Lean Engineering: this is identity and L0 territory, where hard
invariants are not traded for leanness.

### What is explicitly not decided here

- The narrowing of `bash_exec: ["git *"]`. Separate defect, separate issue.
- Whether bstSA adopts any further part of BST-ELF. Deferred under *"add
  capability only when a real task is blocked without it"* — untriggered, not
  rejected.
- Any implementation schedule. This ADR decides a shape; it builds nothing.
