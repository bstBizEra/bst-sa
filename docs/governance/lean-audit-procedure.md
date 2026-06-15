# Lean Audit — repeatable procedure + run log

The phase-end **bloat scan** for the [BST-SA Lean Engineering Gate](BST-SA_MINIMALITY_POLICY.md)
(Phase 4). Confirms the codebase hasn't accumulated over-engineering or undeclared
debt, and supplies the **evidence** for whether the other deferred phases' triggers have
fired.

**Why a doc, not a script.** A phase-end *occasional* audit doesn't justify a maintained
script + Rule-13 sidecar + retention overhead — that would itself violate the minimality
ladder (rungs ①/②: does it need to exist? reuse what's here). Copy-pasteable commands a
human/coach runs at phase end are the minimum that does the job; each run is appended to
the **run log** below.

**When to run.** A phase ends, or bloat is suspected (the Phase-4 trigger). Not on every
PR — that's what `ruff`/`mypy`/the scope guards already cover.

---

## The four checks

Run from the repo root. All read-only. Results are **judgment, not pass/fail thresholds**
— each check produces leads to investigate, then clear or flag.

### ① LOC / bloat scan — spot *surprise* bloat

```bash
git ls-files 'src/bst_coffee/**/*.py' | xargs wc -l | sort -n
```

Read the total + the largest files. **Judgment, not a hard threshold:** the large files
are expected to be the **impure shells** (the orchestrator, the L0 shim, the CLI) — they
are sized to their job. Flag only a file whose size has *no matching job* (a pure core
that has swollen, duplication, dead branches).

> Fenced seats (no shell pipes under L0): run the equivalent without a pipe —
> `uv run python -c "import subprocess; fs=[f for f in subprocess.run(['git','ls-files','src/bst_coffee'],capture_output=True,text=True).stdout.split() if f.endswith('.py')]; print(sum(len(open(f).read().splitlines()) for f in fs))"`.

### ② `bst-lean:` debt-marker count — outstanding shipped shortcuts

```bash
git grep -rn "bst-lean:" -- src tests scripts
```

Each hit is a **deliberate** lean shortcut (ceiling / upgrade-trigger / owner /
review-date / rollback-path — see the policy). Review each against its upgrade-trigger.
**Zero hits = no debt outstanding** (and the `bst-decision-debt` ledger trigger has not
fired). *(Scope the grep to `src tests scripts` so the policy docs' own description of the
convention doesn't self-match.)*

### ③ Speculative-marker grep — over-engineering smells

```bash
git grep -rniE "not used|unused|future|speculativ|will be needed|placeholder|someday" -- src
```

Each lead is **investigated → cleared or flagged**. A clear is when the match is a
*deliberate, documented* design choice (e.g. a field one layer reads and another
intentionally doesn't); a flag is genuine speculation/dead code to remove or file.

### ④ Declared-dependency usage — an unimported dep is bloat

For each dependency in `pyproject.toml`'s `[project].dependencies`:

```bash
git grep -rln "<dep>" -- src
```

Every declared dep must be actually imported/used. An unimported dep is removable bloat.

---

## Run log

### 2026-06-16 — v0.32.4 / `ca8355d` — VERDICT: CLEAN

The first run, at Phase-1 close. **No over-engineering, no shipped debt.**

- **① LOC / bloat:** **7156 LOC** across `src/bst_coffee` (38 files). Largest:
  `maw/orchestrator.py` 932, `l0/shim.py` 857, `cli.py` 640 — the known impure shells,
  **sized to their job, no surprise bloat**.
- **② `bst-lean:` markers:** **ZERO** shipped — no outstanding debt (the
  `bst-decision-debt` ledger trigger has not fired).
- **③ Speculative markers:** two leads, **both cleared as legitimate** —
  `export_cost.ico_differential` (the "NOT used by `cost_breakdown`" note) is the
  **deliberate, documented pricing-vs-cost separation** (the CLI reads the differential
  for ICO pricing; the cost build-up intentionally does not); `fastmcp` mentions are a
  **real dependency** (`memory/mcp_server.py`).
- **④ Declared deps:** `cryptography` (imported in `l0/shim.py`, `maw/mission.py`) and
  `fastmcp` (imported in `memory/mcp_server.py`) are **both used**.

**Conclusion:** the codebase is clean. This clean result is the **evidence** that keeps
the other Lean-Gate phases gated — the `bst-lean-review` skill (no over-engineering
caught), the `bst-decision-debt` ledger (zero markers), and the receipts + CI (no lean
decisions to machine-check) all remain deferred; none of their triggers has fired.
