# DEC-PROGRESS-LOG-001 — Freeze the legacy `Progress_Log.md`; preserve, do not adopt

- **Date:** 2026-08-04
- **Status:** Accepted — **PRESERVE, DO NOT ADOPT** (the legacy logging rule is declined; the history is kept)
- **Responsible agent:** ENGIN (decision by SARCHI; premises re-verified by ENGIN before implementation)
- **Relates to:** `BST-SA_MINIMALITY_POLICY.md` (the ladder, rungs ① and ②),
  `DEC-RESEARCH-AWARENESS-001` ("Awareness ≠ Adoption"; `docs/research/` as the awareness store),
  `tests/test_self_description.py` (#404-era self-description checks), `memory.md` (`rrr`)

## Decision

Three files sat **untracked** in the working tree from 2026-07-07/08 until this commit
(638 lines). They are now **tracked in place**, each carrying a header stating what it is —
but with **two different headers, because they are two different things**:

1. **`docs/governance/Progress_Log.md` — FROZEN.** Declared a historical record, not to be
   appended to. bstSA **does not adopt** the legacy `Progress_Log.md` logging rule. The
   canonical record remains **`memory.md` (`rrr`, extend-only) + the issue trail +
   `docs/governance/decisions/` + `docs/adr/` + `CHANGELOG.md`**.

2. **`docs/research/loop-engineering-ng-2026-07.md` and
   `docs/research/maw-improvement-inspiration-2026-07.md` — LIVE, not frozen.** These are
   **origin decision records whose decisions D1–D6 are shipped in `main` today**. They are
   marked "origin record, not the *operational* record" and remain **extend-only** per their
   own declared status. Marking them "frozen/historical" was considered and **rejected as
   false** — see Reason.

Location: **kept where they are**; no `docs/archive/` tree is created.

## Reason

**On not adopting the log.** The rule requiring a `Progress_Log.md` comes from the legacy
`/opt/bizera-smartthink` organism and reaches agents only through the operator's personal
`~/.claude/CLAUDE.md`. **No tracked file in this repo ever mandated it**, and nothing but the
file itself was ever written to it. Running a second changelog alongside `memory.md` fails the
minimality ladder at **rung ② (reuse existing behaviour)** and creates two records with no
reconciliation between them — strictly worse than either alone. Deleting it, however, would
destroy real project history and break a tracked citation (below), and **"git is canonical /
never discard work" is a HARD INVARIANT** the ladder may not trade away. Preserve-and-freeze is
the only option that satisfies both.

**On the two research files being live, not historical.** The premise that these were
historical is **false, and verifiably so**. Their decisions are load-bearing in `main`:

| Decision | Where it is live in `main` |
|---|---|
| D2 (typed interrupts) | `src/bst_coffee/maw/interrupts.py`, `maw/orchestrator.py` (M-GATE-1) |
| D3 (observation masking, FTS5) | `src/bst_coffee/memory/masking.py` — names "SARCHI decision D3" (M-TOK-1) |
| D4 (eval-first missions) | `pyproject.toml`'s `mission_evals` marker, mission schema's required `evals`, `tests/evals/`, all three role templates |
| D5 (spec-delta steering) | `knowledge/playbooks/spec-delta-steering.md` |
| D6 (feedback intake) | `docs/governance/feedback/README.md`, `.gitea/ISSUE_TEMPLATE/feedback.md` |

Stamping "frozen / historical / not the canonical record" on the origin record of `pyproject.toml`'s
own test marker would have committed a **false claim about the repository into the repository** —
precisely the defect class `tests/test_self_description.py` exists to prevent. The header must be
true or it is worse than no header.

**On keeping them in place.** Two tracked files already cite these paths, and both citations were
**dangling** — pointing at files no clone contained:

- `scripts/refresh-gitea-mirror.meta.yaml:16` → `docs/governance/Progress_Log.md` (a Rule-13a
  sidecar citing the log's 2026-07-08 entry as its script's root-cause provenance).
- `knowledge/playbooks/spec-delta-steering.md:11` → `docs/research/loop-engineering-ng-2026-07.md`.

Tracking in place **resolves both citations without editing either citing file**. Moving to an
archive path would instead break them, or force edits to a Rule-13a sidecar and a playbook to
chase the move. Separately, `docs/research/` is already the awareness store named by
`DEC-RESEARCH-AWARENESS-001`, and both that record and `DEC-DEV-GLOSSARY-001` explicitly reject
new parallel folder taxonomies — a `docs/archive/` tree is exactly the fork they decline.

## Scope

The three previously-untracked files, their headers, this record, one navigation line each in
`docs/governance/README.md`, and three checks in `tests/test_self_description.py`. Docs +
tests only; zero runtime code. NO-BUMP.

## Included

- `docs/governance/Progress_Log.md` — tracked; FROZEN header. **Body content unchanged.**
- `docs/research/loop-engineering-ng-2026-07.md`,
  `docs/research/maw-improvement-inspiration-2026-07.md` — tracked; "origin record, not the
  operational record" header. **Body content unchanged.**
- This decision record.
- `docs/governance/README.md` — navigation only: this DEC in the Decisions list, plus a
  "Historical records" line for the frozen log so a reader learns it is frozen *before* opening it.
- `tests/test_self_description.py` — three checks (below), extending the existing file rather
  than adding a new one.

## Excluded (rejected / deferred)

- **Adopting the legacy logging rule** — rejected; rung ②. `memory.md` + issues stay canonical.
- **Deleting the files** — rejected; destroys history and breaks two tracked citations.
- **A `docs/archive/` (or `docs/historical/`) tree** — rejected; new taxonomy for three files,
  and it breaks the two citations that tracking-in-place repairs.
- **Marking the two research files frozen/historical** — rejected as factually false (see Reason).
- **A new `tests/test_frozen_records.py`** — rejected; `test_self_description.py` is already the
  home for "a claim this repo makes about itself must be true", already carries the marker, and
  is already in the guard allowlists. Rung ② over rung ⑤.
- **Pinning the frozen file's content by hash** — rejected as too brittle: it would fail on a typo
  fix while catching nothing a date check misses. The date check is the property that matters.
- **Editing `scripts/refresh-gitea-mirror.meta.yaml` or `knowledge/playbooks/spec-delta-steering.md`** —
  unnecessary; tracking in place makes both citations resolve as written.

## Impact

638 lines of project history and two live origin-decision records move from *untracked* — one
`git clean` from gone, invisible to every clone and to CI — into the repository, each labelled
with what it actually is. Two dangling doc citations start resolving. The legacy governance model
is declined **explicitly and in writing**, so the question does not have to be re-litigated the
next time the file is noticed. No new folders, no new test file, no runtime surface.

## Risks

- **The frozen marker rots** (someone appends, or deletes the header) → mitigated: two
  `@pytest.mark.self_description` checks — the marker must be present and name `memory.md`, and no
  dated entry after **2026-07-08** may appear. This repo has been burned by rotting markers seven
  times (see `test_self_description.py`'s docstring), which is why the marker is not left on trust.
- **The research files are read as a build mandate** → mitigated: "Awareness ≠ Adoption"
  (`DEC-RESEARCH-AWARENESS-001`) already governs `docs/research/`; their headers point at
  `memory.md`/`CHANGELOG.md` for what actually shipped.
- **The files are dropped again** → mitigated: the checks fail if any of the three is missing, and
  a third check asserts the two citing files still point at paths that exist.
- **The frozen log is mistaken for the canonical record** → mitigated: the header is the first
  thing in the file, and the governance README labels it frozen at the navigation layer.
- **Freeze-date drift** (a legitimate future edit to the log) → accepted: the check names the date
  in one place with a message saying where new entries belong (`memory.md`/`rrr`).

## Provenance

Decision by SARCHI (preserve, do not adopt); premises re-verified by ENGIN 2026-08-04 before
implementation, which **corrected two of them**: (1) `git grep -l "Progress_Log"` does **not**
return nothing — `scripts/refresh-gitea-mirror.meta.yaml` cites it, which strengthens the preserve
decision and settles the location; (2) the two `docs/research/` files are **not** historical — D1–D6
are shipped in `main`, and `knowledge/playbooks/spec-delta-steering.md` cites one of them by path.
The "frozen" framing therefore applies to `Progress_Log.md` only. Verified 2026-08-04 on `main`
@ `2dbf4ab`: all three files untracked and not gitignored; `git grep` evidence as tabled above;
`docs/research/` tracked four studies; `docs/governance/decisions/` tracked 20 `DEC-STAGE` records
plus `DEC-DEV-GLOSSARY-001` and `DEC-RESEARCH-AWARENESS-001`, whose format and `DEC-<TOPIC>-NNN`
convention this record follows.
