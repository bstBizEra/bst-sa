# Playbook: Verifying Enforcement-Path Changes

**Audience:** Any agent (ENGIN or REV) touching `hook_gate.py`, `shim.py`,
`_should_enforce`, `check_call`, or `from_env`.

**Earned from:** Two production regressions that passed every unit test —
#65 (exit-1 fail-open) and #68-B3 (file-backed nonce bricked call 2).

---

## The Lesson

**UNIT-GREEN ≠ ENFORCES.**

Unit tests inject `SpentNonceLog()` in-memory and call `shim.check_call()`
directly. The real deployment path adds layers unit tests cannot see:

| layer | what can break |
|---|---|
| `hook_gate.py` subprocess | exit code contract with Claude Code (1 vs 2) |
| file-backed nonce log | `SpentNonceLog` persisted across subprocess calls |
| `BST_L0_ENFORCE=1` flag | two-condition gate must be wired in both env and code |
| `BST_NONCE_LOG_PATH` | PPID-keyed path in production; explicit path needed in tests |

Both #65 and #68-B3 lived in one of these layers. Both were invisible to
the unit test suite.

---

## The M6 Gate

Any enforcement-path PR must pass `test_m6_enforcement_e2e` in
`tests/test_l0_hook_gate.py` before it is considered reviewable.

The test runs `hook_gate.py` as a subprocess with `BST_L0_ENFORCE=1` and a
**shared file-backed nonce log** (`BST_NONCE_LOG_PATH` env var pointing to
a single `tmp_path` file) across all four calls:

| assert | what it guards |
|---|---|
| [M6-1] call 1, granted target → exit 0 | baseline ALLOW |
| [M6-2] call 2, same nonce log → exit 0 | B3 regression (idempotent nonce recording) |
| [M6-3] denied capability → exit 2 (not 1) | #65 regression (exit-code contract) |
| [M6-4] write outside granted path → exit 2 | scope enforcement |

A subset is not sufficient. All four must be present.

---

## Engineer checklist for enforcement-path PRs

Before opening a PR that modifies any of the listed files:

1. **Run M6:** `uv run pytest tests/test_l0_hook_gate.py::test_m6_enforcement_e2e -v`
2. **Verify all 4 asserts pass** — read the output, don't rely on "1 passed."
3. **Confirm `BST_L0_ENFORCE=1` is set in the test env** — a missing flag makes
   the gate audit-only and M6-3/M6-4 will pass vacuously.
4. **Confirm `BST_NONCE_LOG_PATH` points to the same file** across all subprocess
   calls in the test — separate files defeat the persistence-boundary check.

If M6 does not exist yet in the branch (e.g. you are modifying hook_gate.py
before M6 landed), add it or file a follow-up issue before the PR merges.

---

## Reviewer checklist for enforcement-path PRs

REV **must Request-Changes** if:

- `test_m6_enforcement_e2e` is absent from `tests/test_l0_hook_gate.py`
- The PR diff removes or weakens any of the 4 M6 asserts without replacing them
- The test uses in-memory `SpentNonceLog()` injection instead of a shared
  file path — that defeats [M6-2]
- Exit-code asserts use `!= 0` instead of `== 2` for blocking verdicts —
  that defeats [M6-3]

Unit tests covering `shim.py` directly are **necessary but not sufficient**.
State this explicitly in the review if unit coverage is the only evidence offered.

---

## Why the file-backed path is special

Each `hook_gate.py` invocation is a **separate OS process**. The nonce log
lives at `/tmp/bst-nonce-{PPID}.json` (or `BST_NONCE_LOG_PATH` in tests).
Sequence within one Claude Code session:

```
tool call 1 → subprocess A → from_env → nonce log empty → record nonce → save file → ALLOW
tool call 2 → subprocess B → from_env → load file → nonce present → (idempotent skip) → ALLOW
```

If recording is not idempotent, subprocess B sees a "seen" nonce and
HALT_HARDs — this is the B3 regression. Unit tests that pass `SpentNonceLog()`
directly never touch the file, so they cannot catch it.

---

## Provenance

Promoted to `knowledge/playbooks/` 2026-06-10 after two occurrences
(#65 + #68-B3). Rule also promoted to `AGENTS.md` Hard Rules under
§ Rule Promotion Trigger (b). See `memory.md` training-2026-06-10 rrr.
