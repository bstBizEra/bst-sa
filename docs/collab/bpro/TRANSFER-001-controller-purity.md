# TRANSFER-001 — Controller Purity Pattern → bPro Agent Run Engine

> M-BPRO-1 first slice (bstSA issue #5, T1 of the approved ARCHI plan). Research
> input for bPro, written in the bPro §2.2 research format
> (**pattern -> bPro adaptation -> governing decision**). Non-normative for bPro
> until promoted through its §19.2 `/docs/resources` path; coach/operator relays —
> no agent writes to the bPro tree. bPro sources read via Gitea API only
> (`bpro/bpro`, default branch, HEAD `1be22ec` per SARCHI pin).
> Provenance: ts=2026-07-08; agent=Claude(ENGIN, agent-2); source=MAW `main`.

## Pattern (what MAW does)

The MAW control spine splits into a **pure decision core** and a **thin impure
shell** (`src/bst_coffee/maw/controller.py` / `orchestrator.py`):

- `next_action(state: MawState) -> Action` is a total function — no IO, no
  subprocess, no network, no clock. Given a plain snapshot of the world it
  returns exactly one next action. The purity guard as actually built is
  modest: a source-token denylist test (`test_controller_is_pure`,
  `tests/test_maw_controller.py:228-233`) asserts the controller source
  contains no IO/dispatch primitives (`subprocess`, `os.system`, `open(`,
  `tmux`, …), and the IO shell is deliberately not *imported* by the core — a
  reviewed convention stated in the module docstring, not a mechanical
  impossibility. **Recommendation for bPro (stronger variant — not current MAW
  controller behavior):** enforce purity as an import *allowlist* instead —
  AST-parse the pure core's imports and fail the build on anything outside an
  approved pure set (MAW uses this form elsewhere, for `templates.py`), so the
  guard fails closed on new escape hatches rather than relying on a denylist
  keeping up.
- **Structural gate exclusion**: the shell dispatches *only* kinds in
  `ROUTING_KINDS = {route_plan, route_build, route_review, route_fix}`. The two
  human gates (`await_approval`, `await_merge`) are in a disjoint `HUMAN_GATES`
  set with **no code path to the dispatcher** — a human gate is un-dispatchable
  by construction, not guarded by a skippable runtime `if`.
- **Fail-safe default**: any state the decision table does not explicitly match
  collapses to `await_approval` — an unmodelled state surfaces to a human, it
  never routes.
- **Operational rails** in the shell: a `.maw/HALT` kill-switch sentinel checked
  at the *top* of every loop iteration; a bounded `for _ in range(max_iterations)`
  loop (never `while True`); `dry_run=True` as the default, so the caller must
  opt in to real dispatch.

Why this shape earned its keep: the pure core "can never misfire on the
unauthenticated dispatch channel — it does not have one", and every
approval-bypass bug class we red-teamed died at the same wall: there is no
branch to trick, because the dangerous edge does not exist in the graph.

## bPro adaptation

Landing zone: the **Agent Run lifecycle engine** behind AGENTS.md §3.8 (P0-G
workstream, SG-P0-AUTOMATION gate). The §3.8 chain already declares "Agent model
output is a proposal, not authority"; this pattern makes that declaration
structural inside the run engine:

- **Pure core signature (pseudo-contract).** MAW is single-operator; bPro is
  multi-tenant, so tenancy and policy enter as *explicit inputs to the pure
  core*, never ambient state (§3.1/§3.2 — TenantContext is constructed by
  trusted code):

  ```text
  next_step(
      run:    AgentRunState,        # immutable Run snapshot (§3.8)
      ctx:    TenantContext,        # trusted input, never model-derived (§3.2)
      policy: ProjectAgentPolicy,   # grants, approval classes, quotas
  ) -> RunStep

  EXECUTABLE_KINDS = { invoke_granted_tool, build_context, emit_trace, ... }
  GATE_KINDS       = { await_approval, await_stop_ack, done, ... }
  # The executor imports EXECUTABLE_KINDS only. A RunStep whose action's
  # approval class (per policy + canonical action hash, §15.3) requires
  # human approval is a GATE kind — there is no executor path for it.
  ```

- **Invariants strengthened from procedural to structural**:
  - `REFLECTION != AUTHORIZATION` (§15.5.2) — the model's output selects among
    *proposals*; only the pure core, reading `policy`, decides whether the next
    step is executable or a gate. This is also exactly BPRO-UX-001 §31
    prohibition 19: the model response never defines permission/approval state.
  - "Approval policy + exact action hash" (§15.3) — an action whose hash lacks a
    recorded approval cannot be *represented* as an executable step; a material
    input change (new hash) re-classifies it back to a gate kind.
  - Fail-safe default: an unmodelled run state maps to a gate kind (surface to
    approval/operator), mirroring bPro's deny-by-default posture
    ("Tool registered != Tool granted", §12).
- **Stop/cancel (§15.2) ≙ kill-switch**: check the stop signal at the top of
  every engine iteration, before any further dispatch, and record the lifecycle
  transition — same placement discipline as `.maw/HALT`.
- **Bounded loops ≙ quota**: the engine's iteration bound is an input from
  policy/quota (§3.8 Capability/Entitlement/Quota node), never unbounded.
- **Dry-run default ≙ proposal mode**: the engine can evaluate a full run plan
  with dispatch disabled — useful for §17.1 Agent tests ("model requests
  ungranted Tool" is provable without any side effect) and for LOOP 2 eval
  harnesses (§15.5.1) that must never execute real tools.

**Does not transfer**: tmux/pane dispatch, Gitea-comment mailboxes as transport,
single-seat role integers. bPro's transport is its own governed runtime.

## Governing decision (proposed for bPro; non-normative here)

> The bPro Agent Run engine SHALL be built as a pure decision core with a thin
> executor shell. The core is a total function
> `(AgentRunState, TenantContext, ProjectAgentPolicy) -> RunStep` with no IO and
> no ambient state; approval-required actions are represented only as gate-kind
> steps, for which the executor has no dispatch path; any unmodelled state maps
> to a gate kind. Stop signals are checked at the top of every engine iteration;
> iteration is bounded by policy/quota; dispatch-disabled (dry-run/proposal)
> evaluation is the default mode for eval harnesses and negative tests.

Adoption path: relay into bPro `docs/resources/` (research, non-normative) →
bPro-side promotion per §19.2 if accepted → binding text lands in the P0-G
workstream / SG-P0-AUTOMATION criteria. Prior art note for the record: MAW also
signs dispatched mission text (HMAC header + Ed25519 envelope); bPro's canonical
action hash + audit chain (§3.8/§3.9) already covers that integrity need, so the
envelope mechanism itself is intentionally not proposed (see plan T2 for the
typed-gate schema where the correspondence is used).
