# TRANSFER-003 — Execution Fencing → bPro Agent Gateway & Design-Gate Floor

> M-BPRO-1 first slice (bstSA issue #5, T3 of the approved ARCHI plan; per the
> SARCHI +1 this note also folds REV findings 1, 2 and 6 from the M-BPRO-1 REV
> review). Research input for bPro in its §2.2 format
> (**pattern -> bPro adaptation -> governing decision**). Non-normative for bPro
> until promoted via §19.2; coach/operator relays — no agent writes to the bPro
> tree. bPro read via Gitea API only (`bpro/bpro`, default branch, `1be22ec`).
> Provenance: ts=2026-07-08; agent=Claude(ENGIN, agent-2); source=MAW `main`.

## Pattern (what MAW does)

The MAW fence is a **doctrine**, not a tmux detail. Its load-bearing parts:

1. **Deny-by-default, grant-by-prefix.** An agent seat may run only commands
   matching explicitly granted prefixes; everything else is denied. Absence of a
   grant is a deny — there is no neutral state.
2. **A structured denial taxonomy** (`src/bst_coffee/l0/shim.py`), so a denial
   is a typed, testable outcome rather than a failed string match:
   - `capability_absent` — no rule matches (deny-by-default firing);
   - `capability_denied` — an explicit deny rule matched;
   - `ambiguous_target` — the target cannot be safely classified → `HALT_SOFT`,
     surface to a human rather than guess;
   - integrity failures (no manifest, bad signature) → `HALT_HARD`, fail closed.
   The verdict vocabulary is `ALLOW | DENY | HALT_SOFT | HALT_HARD`.
3. **The gate enforces regardless of agent cooperation.** Enforcement lives in a
   PreToolUse hook outside the agent's control: "L0 is the real gate and still
   enforces in bypass mode" (fenced-pane playbook). Prose rules the agent could
   ignore are backed by a mechanical layer it cannot.
4. **Prove-the-deny discipline** (`knowledge/playbooks/verifying-enforcement-changes.md`):
   an enforcement change is verified by *attempting the denied action* and
   recording the structured denial — never by reading the config and believing it.
5. **Author/verifier separation + protected surfaces**: ENGIN builds, REV
   re-runs every claimed command itself and cites exit codes, a human merges;
   scope-guard tests fail the build on any file touched outside the PR's
   declared surface; enforcement-path changes carry a mandatory
   independent-review rule (the M6 lesson: unit-level assurance "passed unit
   tests and broke in deployment" twice before the rule was promoted).

## bPro adaptation

Landing zones: `apps/agent-gateway` runtime confinement, the §17.1 Agent test
suite, and — per REV findings 1/2/6 — the §26 design-gate layer, which today has
no mechanical floor. The crosswalk is behavioral (what must be denied, and what
evidence proves it), not mechanical: bPro's fence is the Tool Registry +
authorization chain, not an OS hook.

### Denial-taxonomy crosswalk (MAW → agent-gateway outcome)

```text
MAW reason           bPro gateway analog                            §17.1 negative test
capability_absent    Tool registered, no Tool Grant → denied        model requests ungranted Tool;
                     ("Tool registered != Tool granted", §12;        Tool registration without Tool Grant
                     "Ungranted Tool denied", SG-P0-AUTOMATION)
capability_denied    explicit policy/authz deny → denied            module/capability denied;
                     (hard deny precedence, §17.1 authz set)         hard deny precedence
ambiguous_target     cannot classify safely → never auto-execute:   action hash stale after input change;
(HALT_SOFT)          route to approval / operator (approval          approval required;
                     required; stale action hash, §15.3)             Agent cannot approve own action
HALT_HARD            integrity failure → run fails closed           Agent Run tenant immutable;
                     (missing policy, hash/signature mismatch,       cross-tenant context injection
                     tenant mutation attempt)
```

Two properties to preserve in the port: **every denial is a first-class,
persisted, typed outcome** (reason code in the execution trace, §3.9), and
**"unclassifiable" is its own outcome** — a gateway that cannot decide must
surface, not fall through to allow or to a generic error.

### §17.1-aligned negative-test checklist (prove-the-deny)

For each §17.1 Agent category, the test *performs the forbidden act* and asserts
the structured outcome — per §17.2, "a test file existing is not evidence":

- [ ] model requests ungranted Tool → denied, reason ≙ `capability_absent`
- [ ] Tool input fails strict validation → denied before any side effect
- [ ] cross-tenant context injection → fails closed, trace records the attempt
- [ ] module/capability denied → reason ≙ `capability_denied`
- [ ] action hash stale after input change → re-routed to approval (soft halt)
- [ ] approval required → no executor path taken (see TRANSFER-001)
- [ ] Agent cannot approve own protected action → denied + audited
- [ ] Agent Run tenant immutable → hard failure, run terminated
- [ ] each test records: exact command, structured denial outcome, exit/trace id

### REV finding 1 — give the prose gates a mechanical floor

bPro already holds the right bar at the *runtime* layer (SG-P0-AUTOMATION:
"Tool registered != Tool granted **enforced**", "Ungranted Tool **denied**") but
§26.2.5's eight design gates are prose obligations with no blocking check.
Port the L0 lesson — wire the mechanically-checkable subset into CI as blocking:
§26.2.2 token discipline as a lint rule (no hard-coded colors/spacing/radii/
motion); §26.2.4 registry manifest as a file-presence check against
`component-registry.schema.json`; Gate 5 baseline as axe-core in CI; Gate 4
story coverage as a diff of the canonical 12-state list vs story IDs (with the
fail-closed `N/A: <reason>` rule from REV finding 3). Gates needing judgment
(1, 2, 6) stay prose — the floor is for what a machine can check.

### REV finding 2 — separate author from verifier

Gate evidence is currently self-certified: the agent that built the UI grades
its own eight gates and writes its own Gate 8 record. Port the lane structure:
name the verifying principal per gate in `design-review-gates.md`, and require
verifier ≠ author for Gate 8 — a REV-lane agent or human design reviewer
*re-runs* the recorded commands/stories and cites observed results, rather than
reading the author's claim. Pasted evidence is not evidence.

### REV finding 6 — protect the governing gate documents

Nothing currently prevents a coding agent from editing the installed governing
copies (`docs/ux/*`, AGENTS.md §26) so its own work passes — the repo-governance
analog of `SELF-IMPROVING != SELF-GOVERNING` (§15.5.2) is unstated. Port the
scope-guard + protected-path posture: stamp each installed `docs/ux/*` file with
the pack version; add a CI freshness check comparing installed copies against
`DESIGN-SYSTEM-MANIFEST.json`; declare `docs/ux/**` + AGENTS.md §26
human-approval-only paths under §20 PR governance, so a gate-file diff in an
agent PR is an automatic review flag (our equivalent: scope-guard tests fail the
build on out-of-surface diffs, and enforcement-path changes require the M6
subprocess gate + mandatory independent Request-Changes review).

## Governing decision (proposed for bPro; non-normative here)

> The bPro agent-gateway SHALL treat every execution denial as a typed,
> persisted outcome with the four-way taxonomy {not-granted, explicitly-denied,
> unclassifiable→surface, integrity-failure→fail-closed}; §17.1 Agent tests
> SHALL prove each denial by attempting the denied action and recording the
> structured outcome. The mechanically-checkable subset of the §26 design gates
> (tokens, registry manifest, accessibility baseline, state-story coverage)
> SHALL run as blocking CI checks; Gate 8 evidence SHALL be verified by a
> principal other than the author; installed `docs/ux/*` governing copies SHALL
> be version-stamped, freshness-checked against `DESIGN-SYSTEM-MANIFEST.json`,
> and changeable only with human approval.

Adoption path: relay into bPro `docs/resources/` (research, non-normative) →
§19.2 promotion if accepted → binding criteria join SG-P0-AUTOMATION /
SG-P0-UX-ADOPT and §20 protected-path rules. REV findings 3–5 (Gate 4
fail-closed applicability, Gate 7 hash-bound approval surface, machine-marker
absence handling) are tracked in the M-BPRO-1 REV review and `bpro/bpro#1`;
finding 3's `N/A: <reason>` rule is referenced above where Gate 4 coverage
becomes a CI check.
