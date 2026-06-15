# BST-SA Lean Engineering Gate — Minimality Policy

The standing doctrine for **building the minimum that correctly solves the task** — and
no more. It formalizes what BST-SA already practices informally (reuse-first plans,
deferring v3, holding the memory Phase-2) into one referenceable policy.

> **Attribution.** Adapted from **Ponytail** (MIT, github.com/DietrichGebert/ponytail)
> as **doctrine, not code** — the *idea* of an anti-over-engineering gate is reused; no
> source text or code is copied. The BST-SA persona is **"BST-SA Lean Engineering Gate"**
> (not "lazy senior dev") and the debt token is **`bst-lean:`** (not `ponytail:`).

Per the doctrine itself, this is **Phase 1 — instruction only** (this doc + one
`## Lean Engineering` section in `AGENTS.md`). The heavier machinery is **trigger-gated**
(see the last section) — building it now would be the exact over-engineering this gate
exists to stop.

---

## The minimality ladder (ask in order; stop at the first that suffices)

For any unit of work — a feature, a module, a flag, a file — walk these six rungs **in
order** and stop at the first that does the job:

1. **Does it need to exist at all?** The cheapest code is the code you don't write.
   Can the requirement be met by *not* adding the thing (delete, decline, defer)?
2. **Reuse existing behavior / code.** Is there already a function, pattern, or path in
   the repo that does this? Extend it; don't fork it.
3. **A stdlib / framework feature.** Can the language or an already-present framework do
   it (e.g. `tomllib`, `dataclasses`, `argparse`) with no new surface?
4. **An existing dependency.** Does a dependency the project *already* ships cover it?
   (A new dependency is a rung-5 cost — justify it.)
5. **One simple new path.** If new code is truly needed, add **one** small, obvious path
   — a pure function, a thin wrapper — not a framework or an abstraction layer.
6. **The minimum change to existing code.** When touching existing code, make the
   smallest correct edit; preserve byte-identical behavior behind a default where you can.

*BST-SA already lives this:* the reuse-first plans (#218 reused `suggest_retail_price`,
#222 reused `LandedRates`, #226 read-only `LAST_KNOWN_RATE`, #229 reused the add-on line
items, #244 reused `ico_normalizer`), and the Legacy-Salvage rule ("copy the *minimal*
piece and test it — never paste hundreds of lines").

---

## HARD INVARIANTS — lean mode NEVER weakens these

Leanness trims **effort and surface**, never **correctness or safety**. The following are
non-negotiable; a lean choice that touches one of them is not lean, it is broken. The
generic invariant is named first, then the **BST-SA-specific** form it takes here:

| Invariant (generic) | BST-SA form — never traded for leanness |
|---|---|
| Authn / authz | The **+1 (plan-approval) and merge human gates** — the only authority surface (a human approves the plan; a human merges). A bot never self-approves or `gh pr merge`s. |
| Identity / trust boundaries | **P6 identity-gating (#205):** every authority signal requires the marker **and** the expected author identity; a forged marker by any other actor does not count. |
| Integrity of instructions | **Signed missions** — a dispatched mission is Ed25519-signed and verified at Step 0; a bad signature is a refusal, not a thing to weaken. |
| Financial correctness | **Money-correctness in the cost/price math** — the cost build-up and ICO-pricing engines: fail-safe validation (`__post_init__`), pre-flight exact math, negative margins surfaced honestly (never clamped). A "simpler" version that is subtly wrong on money is forbidden. |
| Data-loss prevention | **Git is canonical** — every real artifact lands via a pushed branch + PR; never discard uncommitted work, never overwrite history to save effort. |
| Fail-closed enforcement | **L0 fails closed** — the tool-gate denies on doubt (the M6 subprocess gate); a lean shortcut never turns a deny into an allow. |
| Validation at trust boundaries · audit logs · evidence receipts · rollback · compliance · observability · accessibility | Validate untrusted input where it enters; keep the audit/event trail; preserve a rollback path; keep what the operator needs to see. |

If a task is **invariant-heavy** (security, financial, identity, enforcement), the gate
runs in **`disabled`** mode (see Modes) — it does not apply leanness pressure there.

---

## The `bst-lean:` debt-comment convention

A **deliberate** lean shortcut — a choice that is correct *now* but has a known ceiling —
is marked in the code with a `bst-lean:` comment carrying five fields, so the debt is
**visible, owned, and reversible** (never a silent corner-cut):

- **ceiling** — the scale/condition the shortcut is valid up to.
- **upgrade-trigger** — the concrete event that forces the upgrade.
- **owner** — who owns the upgrade decision.
- **review-date** — when to re-check it even absent the trigger.
- **rollback-path** — how to back it out / what to do instead.

Example:

```python
# bst-lean: in-memory dict cache for the FX rate (no Redis/DB).
#   ceiling: single-process CLI, one rate, <1k lookups/run.
#   upgrade-trigger: multi-process service OR >1 cached series.
#   owner: @BizEraERP   review-date: 2026-09-01
#   rollback-path: swap for fx_cache.resolve_rate (already file-backed + atomic).
_rate_cache: dict[str, float] = {}
```

A shipped `bst-lean:` shortcut is the **trigger** that builds the `bst-decision-debt`
ledger (below) — until then the grep-able comment *is* the ledger.

---

## Modes (selected per-task by risk; default `advisory`)

The **architect sets the mode at plan time**, by the task's risk:

| Mode | Behavior | Use when |
|---|---|---|
| **`advisory`** *(default)* | Recommend the lean choice; never block. The plan notes where leanness applied. | Most tasks. |
| `enforced` | Lean choices are required; any deviation is justified in the plan. | Cost-sensitive / clearly-bounded work. |
| `aggressive` | Strip to the bone — skip niceties. | Spikes, throwaways, prototypes only — never shipped to `main` as-is. |
| `disabled` | The gate is off; no leanness pressure. | **Invariant-heavy work** — security, identity, financial-correctness, L0 enforcement. |

`advisory` as the default means the gate is a **discipline, not a blocker** — it shapes
plans, it does not fail CI. (Mirrors the #216 decision: surface, don't gate.)

---

## Trigger-gated — NOT built yet

Per the ladder applied to the gate itself, the following are **named but deliberately
not built** in Phase 1. Each ships only when its trigger fires (the same
anti-gold-plating boundary as #207's memory phases and #230's roadmap):

| Deferred phase | What it is | Trigger to build |
|---|---|---|
| `bst-lean-review` skill | A review lens that flags over-engineering against this ladder. | The **1st real over-engineering caught** in a review. *(Audit 2026-06-16 found no over-engineering, and `AGENTS.md` already gives REV the ladder — trigger NOT fired.)* |
| `bst-decision-debt` ledger | A collected register of shipped `bst-lean:` shortcuts + their triggers. | The **1st `bst-lean:` shortcut shipped**. *(0 `bst-lean:` markers as of 2026-06-16 → carried by the `grep -rn "bst-lean:"` convention; **no empty ledger file** until the first marker ships.)* |
| `bst-lean-audit` | A phase-end scan for accumulated bloat. | ✅ **DONE** — procedure + first run (2026-06-16, clean) → [`lean-audit-procedure.md`](lean-audit-procedure.md). |
| Lean-decision **receipt schema + CI deltas** | A machine-checkable record of each lean decision, gated in CI. | Lean decisions **need machine-checking** (the comment convention no longer suffices). |

Until a trigger fires, the policy is carried by **this document + the `AGENTS.md`
section + the grep-able `bst-lean:` comments + the [`lean-audit-procedure.md`](lean-audit-procedure.md)
phase-end scan** — the minimum that reaches every agent.
