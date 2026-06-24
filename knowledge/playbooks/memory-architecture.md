# Playbook: BST-SA memory architecture (lifecycle-aware, git-canonical)

> Distilled from the #207 Lifecycle-Aware Memory decision + its Phase-1 artifacts
> (ADR-0001 schema #208/PR#209, the Option-B index + generator #210/PR#211, and
> the recent-rrr backfill #212), 2026-06-14. Companion to
> [`docs/adr/0001-memory-metadata-schema.md`](../../docs/adr/0001-memory-metadata-schema.md)
> and the rrr workflow in `AGENTS.md`.

## The decision (#207) — adapt, don't rebuild

BST-SA memory is **git-native**: every learning lives in version-controlled
Markdown — the rrr (`record / reflect / retain`) sections of `memory.md` plus the
harness auto-memory files. #207 chose to make this memory **Lifecycle-Aware**
*incrementally*: build the cheap, reversible **foundation now**, and keep the heavy
retrieval layers **trigger-gated** until a real workload proves they are needed.

The load-bearing invariant: **git stays the single source of truth.** Every new
layer (the metadata schema, the index) is a *regenerable view over the files* —
never a second store that could drift out of sync with the canonical Markdown.

## The 4 principles, and where BST-SA stands

Lifecycle-Aware memory has four properties. BST-SA is **strong on two, weak on two**
— Phase 1 starts closing the weak pair without over-building:

| Principle | Status | Why |
|---|---|---|
| **Versioned** | ✅ strong | Every edit is a commit; `git log` / `git blame` are intrinsic history. |
| **Provenance-grounded** | ✅ strong | Entries link to issues/PRs/commits; authorship is identity-signed (P6 per-role bots). ADR-0001's `author_login` / `source_refs` make it machine-readable. |
| **Bounded query cost** | ⚠️ weak → starting | A flat ~745-line `memory.md` meant loading the whole archive to find one entry. The Option-B index (#210) bounds *query* cost: read the index, jump to one section. |
| **Structural multi-hop relevance** | ❌ weak (deferred) | No graph/retrieval that traverses `supersedes` edges or semantic links yet. ADR-0001 records the edges (`supersedes` / `superseded_by`); *traversing* them is Phase 2, trigger-gated. |

## Phase-1 artifacts (the foundation, now built)

1. **ADR-0001 — the metadata schema** ([`docs/adr/0001-memory-metadata-schema.md`](../../docs/adr/0001-memory-metadata-schema.md)).
   A per-entry YAML front-matter vocabulary that **extends** the existing
   auto-memory convention (`name` / `description` / `metadata:`) rather than
   replacing it. The 8-value `type` enum is the canonical superset; legacy values
   remain valid aliases (no mass rewrite). `author_login` is the **bare** login
   (`bst-sa-archi`), reconciled with the P6 `[bot]` form used in `orchestrator.py`.
2. **The Option-B index + retained generator** (#210).
   `memory.md` stays byte-stable and canonical; `scripts/gen-memory-index.py`
   (pure core + thin IO wrapper, declared by the `scripts/gen-memory-index.meta.yaml`
   Rule-13a sidecar) generates [`memory/INDEX.md`](../../memory/INDEX.md) — a compact
   table (name · type · one-line desc · source_refs · link) that an agent reads
   first, then jumps to the one section it needs. Per section the generator
   **prefers ADR-0001 front-matter, else derives from the header**, so it indexes
   header-only entries today and enriches as front-matter lands. The physical
   per-file split (Option A) is deferred — the anchored index bounds query cost at
   today's scale with the least churn and zero rework risk.
3. **The recent-rrr backfill** (#212). The newest ~8 rrr sections now carry ADR-0001
   front-matter, **prose byte-untouched** (inserts only). This is *enrichment over
   unchanged meaning*, explicitly sanctioned by ADR-0001 / #207 — the opposite of an
   overwrite, so it honors extend-only (Rule 5). Older entries stay header-only
   (forward-only adoption); the generator's prefer-front-matter-else-header rule
   makes mixed entries coexist with no special-casing.

## Phase-2.1 retrieval — ranked search over the index (now built, #243)

The index made memory **browsable**; Phase 2.1 makes it **actionable** — a ranked
keyword search so an agent finds the relevant section instead of scanning the table.
It is the *lightest* retrieval (pure stdlib, **no vector DB, no embeddings, no new
deps**), per #207's own anti-over-engineering principle applied recursively.

- **Shared parser** ([`src/bst_coffee/memory/parse.py`](../../src/bst_coffee/memory/parse.py)).
  The section/front-matter parser was factored out of `scripts/gen-memory-index.py`
  so the generator **and** search read entries from one parser. `parse_frontmatter`
  also captures `role` / `created_at` / `tags` / `title` (the generator ignores
  them, so `INDEX.md` is byte-identical; search uses them). `tags` is inline-flow
  `[a, b, c]` in `memory.md`.
- **Pure core** ([`src/bst_coffee/memory/search.py`](../../src/bst_coffee/memory/search.py)):
  `search_memory(entries, query, *, now, type=None, role=None, tags=None, limit=10)`.
  AND-filters first (`type` reconciles ADR-0001 legacy aliases, e.g.
  `reference`↔`knowledge`; `role`; `tags` must all be present), then scores by
  **keyword overlap + a bounded recency weight**. Recency only **tie-breaks** (its
  max is < one keyword match), and `now` is **injected** — no wall-clock in the
  core, so it is deterministic for a given `(entries, query, now)`. Missing
  `created_at` → recency 0; header-only entries rank keyword-only and never crash.
- **Thin CLI** — `bst-maw-memory search` (the only impure seam: reads `memory.md`
  + any `memory/rrr-*.md`, stamps `now = datetime.now(UTC)`, prints ranked hits):

  ```bash
  uv run bst-maw-memory search "L0 hook fail-closed" --limit 3
  uv run bst-maw-memory search "identity" --type decision --role architect --tag governance
  ```

  Each hit prints `score · name · type`, the one-line description, and the `link`
  back into `memory.md` (bounded cost — read the index/hit, jump to the one section).

### Phase-2.2 (vector/semantic) — still DEFERRED, own trigger

Phase 2.2 (embeddings / hybrid vector+keyword, possibly adapting `bst_Intel_VC`
STM/LTM) stays gated. **Trigger:** Phase-2.1 keyword search proves insufficient — a
**concrete incident** where keyword retrieval missed a *semantically* relevant
decision — **OR** the archive crosses **~2–3k lines**. Not before: that is the
vector-stack over-engineering #207 warned against.

## The regenerate discipline (the rule, do not skip)

> **Every change to `memory.md` must regenerate `memory/INDEX.md` in the same
> commit, or CI's `test_index_is_fresh` goes red.** One command:
>
> ```bash
> uv run python scripts/gen-memory-index.py
> ```

`memory.md` + git are canonical; `INDEX.md` is a **regenerable view, never a 2nd
source of truth** — if it is ever stale or deleted, re-run the generator. The
freshness test re-renders the index over the real `memory.md` and asserts
byte-equality with the committed `INDEX.md`, so an append that forgets the regen
fails CI with the exact fix command. This is the intended honesty guard: the index
can never silently lie about what the archive contains.

### Mini-recipe — adding a new rrr entry

1. **Append** a new `## ` section at the end of `memory.md`. As the **first
   non-blank content under the header**, insert a **bare `---` YAML block** (NOT a
   ` ```yaml ` code fence — the parser only recognizes a bare `---` … `---` block;
   a fence yields zero metadata and the row silently stays header-derived `—`):

   ```
   ## #NNN / PR #MMM — <title> (YYYY-MM-DD)
   ---
   name: rrr-NNN-<kebab-slug>
   description: "one-line summary, <=160 chars"
   metadata:
     node_type: memory
     type: decision          # decision (design/loop) | evidence (finding) | …
     title: "<title>"
     author_login: bst-sa-archi   # BARE login; operator entries use BizEraERP
     role: architect              # architect | engineer | reviewer | operator | coach
     created_at: "YYYY-MM-DD"
     version: "X.Y.Z"             # the SemVer this work shipped
     source_refs:
       - "#NNN"
       - "PR#MMM"
     supersedes: null             # set a slug only on a genuine lifecycle edge
     superseded_by: null
     confidence: high
     tags: [maw, memory]
   ---

   <prose — byte-stable from here>
   ```

   `metadata:` sits at **indent 0**; `type` / `source_refs` are indented under it;
   each `source_refs` item is a `- "…"` line.
2. **Regenerate:** `uv run python scripts/gen-memory-index.py`.
3. **Verify** the new row shows real `type` + `description` (not `—`); if it shows
   `—`, the `---` delimiter or indentation is wrong. Then `test_index_is_fresh` is
   green.
4. **Commit** `memory.md` **and** `memory/INDEX.md` together.

## Triggers — staying in Phase 1

Phase-1 artifacts are the whole job until a real signal appears. Do **not** start
heavier work pre-emptively.

- **Phase 2 (Retrieval) trigger.** Begin retrieval work only when the archive
  **grows past ~2–3k rrr lines** *or* a **concrete retrieval-failure incident**
  occurs (an agent missed or mis-retrieved a prior decision) — **and** a **real
  product workload** is running through the loop. Both halves must hold.
- **Option-A (physical per-file split) trigger.** Promote from the anchored index to
  per-entry `memory/rrr-*.md` files when the index workflow stops bounding cost: a
  single entry grows large enough that loading one section is itself costly, or
  `memory.md` crosses the ~2–3k-line threshold. The generator already emits per-file
  rows the day this happens (it globs `memory/rrr-*.md`), so deferring carries **zero
  rework risk**.

Until a trigger fires: the index is sufficient, git stays canonical, and the
foundation does not drift into premature retrieval machinery.
