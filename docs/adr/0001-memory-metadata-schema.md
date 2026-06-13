<!--
ADR convention (MADR-lite — Markdown Any Decision Records, trimmed).
File: docs/adr/NNNN-kebab-title.md, with NNNN a zero-padded sequential number.
Sections: Title · Status · Context · Decision · Consequences (plus any
decision-specific sections, e.g. trigger criteria). Status vocabulary:
Proposed / Accepted / Superseded by ADR-NNNN. This preamble is the
self-documenting format spec for ADR-0002+; the index lives in README.md.
-->

# ADR-0001: Memory Metadata Schema

## Status

Accepted

## Context

This is **Phase 1 (Foundation)** of #207 *Lifecycle-Aware Memory* — the keystone
that the later phases (the `memory.md` split, the backfill, and all retrieval
work) depend on.

BST-SA memory is already **git-native**: every memory entry — both the rrr
(record / reflect / retain) sections and the harness auto-memory files — lives in
version-controlled Markdown. That gives us two of the properties #207 calls for
for free:

- **Versioned** — every edit is a commit; history and blame are intrinsic.
- **Provenance-grounded** — entries reference the issues, PRs, and commits they
  came from.

What is **missing** is a *uniform, machine-readable per-entry schema*. Today the
auto-memory frontmatter (`name` / `description` / `metadata:`) and the rrr
sections diverge in shape, and there is no agreed vocabulary for an entry's
lifecycle (its type, who authored it, what it supersedes). Every later phase —
splitting `memory.md` into per-entry files, backfilling recent rrr, and
eventually retrieval — needs that vocabulary to exist first. Defining it now is
**cheap, reversible, and high-leverage**, and it seeds `docs/adr/` (the repo had
zero ADRs before this one).

This ADR therefore (a) records the Lifecycle-Aware decision it serves
(foundation now, heavy retrieval layers trigger-gated), (b) defines the concrete
front-matter schema, and (c) states the Phase-2 trigger so the foundation cannot
drift into premature retrieval work.

## Decision

Adopt a single front-matter schema for memory entries that **extends the existing
auto-memory convention rather than replacing it**: the top-level `name` /
`description` stay (the harness recall reads them), and all new
lifecycle/provenance fields nest under the existing `metadata:` block. Nothing
that works today breaks.

### Schema

Top-level fields `name` and `description` are unchanged from the current
auto-memory convention. Everything else lives under `metadata:`.

| Field (under `metadata:` unless noted) | Type | Required | Allowed / notes |
|---|---|---|---|
| `name` *(top-level)* | string | ✅ | the entry **id** — a stable, unique slug; never changes across edits |
| `description` *(top-level)* | string | ✅ | one-line recall summary (existing field) |
| `node_type` | string | ✅ | `memory` (existing marker — unchanged) |
| `type` | enum | ✅ | `working` \| `project` \| `knowledge` \| `decision` \| `evidence` \| `user-preference` \| `system-operation` \| `archived` |
| `title` | string | ✅ | human-readable title |
| `author_login` | string | ✅ | **bare** GitHub login: `bst-sa-archi` \| `bst-sa-engin` \| `bst-sa-rev` \| `BizEraERP` (see the bare-vs-`[bot]` note below) |
| `role` | enum | ✅ | `architect` \| `engineer` \| `reviewer` \| `operator` \| `coach` |
| `created_at` | string | ✅ | ISO-8601, UTC — date `YYYY-MM-DD` or RFC3339 datetime |
| `version` | string | ✅ | repo SemVer at write time (e.g. `0.22.1`) |
| `source_refs` | list[string] | ✅ (may be `[]`) | claim→source links: `#208`, `PR#209`, `commit:ba97e7f`, or a full URL |
| `supersedes` | string \| null | ✅ | slug of the entry this replaces; **default `null`** |
| `superseded_by` | string \| null | ✅ | slug of the entry that replaces this; **default `null`** |
| `confidence` | enum | optional | `high` \| `medium` \| `low` |
| `tags` | list[string] | optional | freeform |
| `originSessionId` | string | optional | existing harness-written field — preserved |

### Alignment rules

- **Same YAML-frontmatter shape** the auto-memory already uses
  (`name` / `description` / `metadata:`), *extended* — not replaced. Harness
  recall keeps working unchanged.
- **Type-enum reconciliation.** The 8-value enum above is the canonical superset.
  The legacy 4-value auto-memory `type` vocabulary remains valid as **aliases**,
  so existing entries stay interpretable with **no mass rewrite**:

  | Legacy auto-memory `type` | Canonical |
  |---|---|
  | `user` | `user-preference` |
  | `feedback` | `user-preference` (or `system-operation` for workflow corrections) |
  | `project` | `project` |
  | `reference` | `knowledge` |

- **`author_login` — bare vs `[bot]` (explicit, to prevent the P6 confusion).**
  Memory metadata stores the **bare** handle (`bst-sa-archi`). The GitHub *API*
  login form used by **P6 identity-gating** in `src/bst_coffee/maw/orchestrator.py`
  is the suffixed `bst-sa-archi[bot]` form; that code normalizes by stripping the
  `[bot]` suffix before comparing, so the two conventions reconcile to the same
  bare handle. The operator login is `BizEraERP` with **no suffix** in either
  place. Canonical bare set: `bst-sa-archi` / `bst-sa-engin` / `bst-sa-rev` /
  `BizEraERP`.
- **Forward-only adoption, by template.** New rrr entries and new auto-memory
  writes use the full schema. Existing files are **not** rewritten by this ADR;
  backfilling recent rrr is a separate Phase-1 follow-up named in #207.
- The schema is **advisory** this phase — there is no enforcement engine. git
  remains the single source of truth.

### Copy-pasteable rrr example

This is the format rrr entries adopt going forward:

```yaml
---
name: rrr-205-identity-gated-authority
description: "build_state gates archi_plan_posted/human_approved/rev_verdict on author identity; REV casts real `gh pr review --approve`. Closes the forged-marker authority surface."
metadata:
  node_type: memory
  type: decision
  title: "P6 identity-gated authority + REV real-approve"
  author_login: bst-sa-archi
  role: architect
  created_at: "2026-06-14"
  version: "0.22.0"
  source_refs:
    - "#205"
    - "PR#206"
  supersedes: null
  superseded_by: null
  confidence: high
  tags: [maw, identity, governance, rrr]
---
```

## Consequences

**Positive**

- Uniform provenance and lifecycle edges (`source_refs`, `supersedes` /
  `superseded_by`) across every memory entry — the prerequisite for the split,
  the backfill, and later retrieval.
- **Cheap and reversible.** It is a documentation convention over existing
  artifacts; nothing to migrate, nothing to roll back beyond deleting a doc.
- Unblocks the `memory.md` split and backfill follow-ups without committing to
  any retrieval machinery.
- Reconciles the memory `author_login` convention with the P6 identity-gating
  logins, so the two never drift.

**Negative / limits**

- **Advisory only** until consuming tooling reads it — there is no schema
  enforcement engine in this phase.
- Entries are **hand-authored** against the schema until the split provides a
  template/generator.
- The legacy-alias mapping means two vocabularies coexist until (if ever) a
  backfill normalizes them.
- **validation: deferred to the consuming tooling — the schema is advisory this
  phase.** A validator belongs with whatever first *reads* the schema (the split /
  backfill follow-up, or Phase 2), not here; building one now would only test a
  doc example.

## Trigger criteria for Phase 2

Per #207, Phase 1 artifacts are the whole job until a real signal appears. Begin
Retrieval (Phase 2) work **only** when **both** of the following hold:

- the **archive grows past ~2–3k rrr lines**, **OR** a **concrete
  retrieval-failure incident** occurs (an agent missed or mis-retrieved a prior
  decision); **and**
- a **real product workload** is running through the loop.

Until then, the Phase-1 foundation artifacts (this schema, the split, the
backfill) are the entire scope — the boundary that keeps the foundation from
drifting into premature retrieval work.
