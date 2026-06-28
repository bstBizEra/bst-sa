<!--
ADR convention (MADR-lite — Markdown Any Decision Records, trimmed).
File: docs/adr/NNNN-kebab-title.md, with NNNN a zero-padded sequential number.
Sections: Title · Status · Context · Decision · Consequences (plus any
decision-specific sections, e.g. trigger criteria). Status vocabulary:
Proposed / Accepted / Superseded by ADR-NNNN. This preamble is the
self-documenting format spec for ADR-0002+; the index lives in README.md.
-->

# ADR-0006: Multi-issue Concurrency — `drive_many` implementation design

**Status:** Accepted — pane-level serialization via GatedDispatcher + ThreadPoolExecutor. PaneGate skeleton merged (#364). Full implementation replaces NotImplementedError stub. SARCHI 2026-06-28.  
**Date:** 2026-06-26  
**Deciders:** SARCHI  
**Issue:** [#361](https://github.com/bstBizEra/bst-sa/issues/361)

---

## Context

### Shipped skeleton (#364)

`PaneGate` and a `drive_many` stub are already in
`src/bst_coffee/maw/concurrency.py` (merged #364, commit `1ef3882`). The stub
raises `NotImplementedError("drive_many: pending ADR-0005 approval")`. Two
tests ship with it:

- `test_pane_gate_serializes_concurrent_dispatches` — proves the single-lock
  gate blocks a second thread until the first releases.
- `test_drive_many_raises_not_implemented` — asserts the stub signal.

This ADR specifies the implementation that replaces the stub.

### `drive()` is constitutionally serial

`drive()` executes one issue at a time — the v1 contract:

> "Out of scope (v2+): multi-issue concurrency, rate-limit budgeting."
> — CHANGELOG v0.17.0 (#151)

A single `drive()` call loops `run_once(issue)` → `dispatch()` → poll until
a terminal state or `.maw/HALT`. There is no mechanism to interleave issues.

### Why concurrency matters

SARCHI dispatches multiple P-series missions simultaneously. With serial
`drive()`, a stall on issue N blocks N+1, N+2 indefinitely. Concurrency removes
this coupling — each issue drives independently to its terminal state.

### Isolation boundary analysis

| Resource | Shared? | Safe for concurrency? |
|---|---|---|
| `Reader.fetch(issue)` | Stateless shell-out per call | Yes — no shared mutable state |
| `MawState` | Pure frozen dataclass, per `run_once` call | Yes — isolated by call stack |
| `drive()` local vars | Local per call | Yes — isolated by call stack |
| `.maw/HALT` sentinel | Global (intentional kill-switch) | Yes — global halt is a design feature; see note below |
| GitHub API rate limit | Shared | Soft limit; `Reader` respects it; no structural change needed |
| `Dispatcher.dispatch(pane, ...)` | **Pane channel is shared** | **No — the real isolation boundary** |

**The tmux pane is the only isolation boundary.** Two concurrent `drive()`
calls dispatching to the same pane simultaneously interleave `tmux send-keys`
sequences — garbled commands, catastrophic state corruption. Everything else is
already safe for concurrent use without modification.

**HALT kill-switch under concurrency:** When `.maw/HALT` exists on disk, every
concurrent `drive()` thread reads it at its next poll boundary and terminates with
`halt='halted'`. This is intentional — the operator halt is a global signal that must
stop ALL in-flight drives, not just the one that happens to check first. Serial HALT
semantics are preserved under `drive_many`: the ThreadPoolExecutor does not cancel
futures when another completes with `'halted'`, but every other thread will reach the
same sentinel at its next poll and halt independently.

---

## Decision

### Chosen option: pane-level serialization (this ADR)

`drive()` is not changed. `PaneGate` (already shipped) is instantiated once per
pane; a new `GatedDispatcher` wraps the existing `Dispatcher` to acquire the
right pane gate before each dispatch. `drive_many` fans out N concurrent
`drive()` threads via `ThreadPoolExecutor`, each receiving the shared
`GatedDispatcher`.

### `PaneGate` — shipped primitive, per-pane instantiation

The shipped `PaneGate` is a single `threading.Lock` context manager:

```python
class PaneGate:
    def __init__(self) -> None:
        self._lock = threading.Lock()

    def acquire(self) -> None: self._lock.acquire()
    def release(self) -> None: self._lock.release()

    def __enter__(self) -> PaneGate:
        self.acquire()
        return self

    def __exit__(self, *_: object) -> None:
        self.release()
```

`drive_many` creates **one `PaneGate` per physical pane** (seats 1, 2, 3) and
stores them in a `dict[int, PaneGate]`. This maps directly to the seat layout:
pane 1 = ARCHI, pane 2 = ENGIN, pane 3 = REV.

Per-pane semantics: two threads dispatching to pane 2 (ENGIN) block on
`pane_gates[2]`; threads dispatching to pane 1 and pane 3 proceed concurrently
because they hold different gates.

**Thread-safety note:** The pane-gates dict is created once in `drive_many`
before the `ThreadPoolExecutor` is started and is never mutated after that —
reads are safe without additional locking. Do **not** use `defaultdict` here:
lazy key creation from concurrent threads is not thread-safe (two threads
simultaneously accessing a missing key could both call `__missing__`, creating
two distinct `Lock` objects for the same pane and silently defeating
serialization).

### New: `GatedDispatcher` (in `concurrency.py`)

```python
class GatedDispatcher:
    """Wraps an inner Dispatcher; acquires the per-pane PaneGate before each call."""

    def __init__(self, inner: Dispatcher, pane_gates: dict[int, PaneGate]) -> None:
        self._inner = inner
        self._gates = pane_gates

    def dispatch(self, pane: int, text: str, *, issue: int) -> None:
        with self._gates[pane]:
            self._inner.dispatch(pane, text, issue=issue)
```

`GatedDispatcher` satisfies the `Dispatcher` protocol — injectable into tests
via a `FakeDispatcher` or `RecordingDispatcher` double without real tmux.

### `drive_many` — full implementation spec

```python
def drive_many(
    issues: Sequence[int],
    *,
    reader: Reader,
    dispatcher: Dispatcher,
    max_iterations: int,
    dry_run: bool = True,
) -> list[DriveResult]:
    """Fan out drive() across multiple issues under per-pane serialization.

    Returns one DriveResult per issue, in the same order as `issues`.
    A drive() that raises (unexpected error) yields DriveResult([], 'error', None)
    — other issues are unaffected and run to completion.
    """
    effective_workers = min(len(issues), 3)  # cap = pane count; no idle threads
    if effective_workers == 0:
        return []

    pane_gates: dict[int, PaneGate] = {1: PaneGate(), 2: PaneGate(), 3: PaneGate()}
    gated = GatedDispatcher(dispatcher, pane_gates)

    def _run_one(issue: int) -> DriveResult:
        """Capture exceptions inside the worker thread — fut.result() never raises."""
        try:
            return drive(
                issue,
                reader=reader,
                dispatcher=gated,
                max_iterations=max_iterations,
                dry_run=dry_run,
            )
        except Exception:  # noqa: BLE001
            return DriveResult(actions=[], halt="error", pr=None)

    results: dict[int, DriveResult] = {}
    with ThreadPoolExecutor(max_workers=effective_workers) as pool:
        future_to_issue = {pool.submit(_run_one, issue): issue for issue in issues}
        for future in as_completed(future_to_issue):
            results[future_to_issue[future]] = future.result()
    # Pool.__exit__ ensures all futures complete before we collect — order by input.
    return [results[issue] for issue in issues]
```

#### `dry_run` propagation

`dry_run=dry_run` is threaded through `pool.submit` to every `drive()` call.
Each thread's `drive()` runs in dry-run mode or live mode independently.

#### `max_workers` bound

`effective_workers = min(len(issues), 3)`:

- **Lower bound — `len(issues)`**: never spawn more workers than issues; excess
  workers idle and waste thread overhead.
- **Upper bound — 3**: matches the physical pane count (ARCHI/ENGIN/REV). Raising
  above 3 adds near-zero throughput: `PaneGate` serializes same-pane dispatches
  regardless of how many threads are waiting; a 4th thread for 3 panes would only
  queue behind an existing pane holder, adding context-switch overhead with
  negligible parallelism gain.

#### `_run_one` pattern — exception capture inside worker thread

Exception isolation is structural: `_run_one` catches all exceptions **inside** the
worker thread and returns `DriveResult(halt='error')`. This means `future.result()`
in the collector loop never raises — no try/except needed at the call site. A raised
exception from within `drive()` (programming fault or severe env failure) becomes a
`'error'` halt in the result list; other issues proceed unaffected.

#### Return type

`list[DriveResult]` in the same order as the input `issues` sequence. Callers
index by position: `results[i]` is the outcome for `issues[i]`. Error outcomes
are `DriveResult(actions=[], halt='error', pr=None)`.

The new `halt='error'` reason joins the existing vocabulary (`await_approval`,
`await_merge`, `done`, `network`, `stalled`, `halted`, `exhausted`) and signals
that this issue's `drive()` raised an unhandled exception — a programming fault
or severe environment failure, not a normal operational outcome. Document in
CHANGELOG and the `DriveResult` docstring.

### Components unchanged

| Component | Change |
|---|---|
| `Reader` / `GitHubReader.fetch` | None — already stateless per call |
| `MawState` | None — already a pure frozen dataclass |
| `drive()` signature | None — unchanged |
| `.maw/HALT` sentinel | None — global kill-switch is intentional |
| `TmuxDispatcher` | None — `GatedDispatcher` wraps it without modifying it |

---

## Implementation surface

| File | Change |
|---|---|
| `src/bst_coffee/maw/concurrency.py` | Add `GatedDispatcher`; implement `drive_many` (replace `NotImplementedError` stub) |
| `tests/test_maw_concurrency.py` | Add: `test_drive_many_returns_results_in_issue_order`, `test_drive_many_isolates_per_issue_failure`, `test_drive_many_propagates_dry_run`, `test_gated_dispatcher_acquires_per_pane_gate` |
| `tests/test_contributors.py` | Scope guard update |
| `CHANGELOG.md` / `pyproject.toml` | Minor bump — new public API (`drive_many`, `GatedDispatcher`); document `halt='error'` in DriveResult vocab |
| `src/bst_coffee/maw/orchestrator.py` | Add `'error'` to `DriveResult.halt` docstring — new vocabulary joining `await_approval`, `await_merge`, `done`, `network`, `stalled`, `halted`, `exhausted` |

---

## Consequences

### Positive

- `drive()` is completely unchanged — zero migration cost.
- `GatedDispatcher` is the clean injection point: tests substitute a
  `FakeDispatcher` without needing real tmux.
- `PaneGate` is the strongest possible tmux safety guarantee: no interleaved
  keystrokes, regardless of issue count.
- Failure isolation: one `drive()` raising never aborts siblings
  (captured in Future, re-raised only in the caller's result loop).

### Negative / risks

- Throughput bounded by pane availability. True per-issue pane parallelism
  requires Option A (future ADR).
- Test doubles for `GatedDispatcher` must be safe for concurrent calls.
- If one issue's `drive()` stalls, it holds its pane gate — blocking any
  other issue needing that pane. Mitigation: `max_iterations` already bounds
  loop depth.

### Out of scope

- Per-issue pane triples (Option A)
- `async def drive()` (Option C)
- Per-issue rate-limit budgeting
- Dynamic `max_workers` scaling
