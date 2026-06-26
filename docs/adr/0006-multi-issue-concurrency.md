<!--
ADR convention (MADR-lite — Markdown Any Decision Records, trimmed).
File: docs/adr/NNNN-kebab-title.md, with NNNN a zero-padded sequential number.
Sections: Title · Status · Context · Decision · Consequences (plus any
decision-specific sections, e.g. trigger criteria). Status vocabulary:
Proposed / Accepted / Superseded by ADR-NNNN. This preamble is the
self-documenting format spec for ADR-0002+; the index lives in README.md.
-->

# ADR-0006: Multi-issue Concurrency Isolation (`PaneGate` + `drive_many`)

**Status:** Proposed  
**Date:** 2026-06-26  
**Deciders:** SARCHI  
**Issue:** [#361](https://github.com/bstBizEra/bst-sa/issues/361)

## Context

### Current constraint: `drive()` is constitutionally serial

`drive()` executes one issue at a time. This is the v1 contract:

> "Out of scope (v2+): multi-issue concurrency, rate-limit budgeting."
> — CHANGELOG v0.17.0 (#151)

A single `drive()` call loops through `run_once(issue)` → `dispatch()` → wait
→ poll until the MAW loop reaches a terminal state or `.maw/HALT`. There is no
mechanism to interleave two issues.

### Why concurrency matters

In real operation, SARCHI may dispatch three or more issues simultaneously
(e.g., three independent P-series missions). With serial `drive()`, a stall on
issue N blocks issues N+1, N+2 indefinitely. Concurrency removes this coupling.

### Isolation boundary analysis

Before changing anything, we need to identify what is actually shared and what
is already per-call:

| Resource | Shared? | Isolation needed? |
|---|---|---|
| `Reader.fetch(issue)` | Stateless shell-out per call | No — per-issue by construction |
| `MawState` | Pure frozen dataclass, constructed per `run_once` call | No — isolated by Python call stack |
| `drive()` local vars (`dispatched_state`, `routing_polls`, `ci_polls`, `last_pr`) | Local vars per call | No — isolated by Python call stack |
| `.maw/HALT` sentinel | Intentionally global (kill-switch) | No — global kill is a feature, not a bug |
| GitHub API rate limit | Shared | Soft limit; `Reader` already respects it; no structural change needed |
| `Dispatcher.dispatch(pane, text, issue=issue)` | **Pane is shared across all issues** | **Yes — the real isolation boundary** |

**The tmux pane is the only isolation boundary.** Two concurrent `drive()`
calls dispatching to `pane=2` (ENGIN) at the same moment will interleave tmux
keystrokes — garbled commands, catastrophic state corruption. Everything else
(`Reader`, `MawState`, `drive()` locals) is already safe for concurrent use.

### Current pane assignment

`run_once()` calls `role_of(action.agent)` → maps `action.agent` (1/2/3) to a
fixed pane. Panes are hard-coded per seat: 1→ARCHI, 2→ENGIN, 3→REV. No pane-
per-issue concept exists.

## Decision

### Chosen option: Option B — pane-level serialization (this ADR)

See “Options considered” below for the full three-option analysis. Option B is
adopted as the v2 starting point.

**Core principle:** the `drive()` function is not changed. A new `PaneGate`
primitive serializes concurrent dispatchers at the pane level, and a new
`drive_many()` function wraps N parallel `drive()` calls behind it.

### New primitive: `PaneGate` (in `orchestrator.py`)

```python
class PaneGate:
    """Per-pane mutex. No two dispatches to the same pane run concurrently."""

    def __init__(self) -> None:
        self._locks: dict[int, threading.Lock] = defaultdict(threading.Lock)

    @contextmanager
    def hold(self, pane: int) -> Iterator[None]:
        with self._locks[pane]:
            yield
```

`PaneGate` has no opinion about issues — it only knows panes. It is a pure
concurrency primitive with no coupling to MAW business logic.

### New wrapper: `GatedDispatcher` (in `orchestrator.py`)

```python
class GatedDispatcher:
    """Wraps TmuxDispatcher; acquires PaneGate before each dispatch."""

    def __init__(self, inner: TmuxDispatcher, gate: PaneGate) -> None:
        self._inner = inner
        self._gate = gate

    def dispatch(self, pane: int, text: str, *, issue: int) -> None:
        with self._gate.hold(pane):
            self._inner.dispatch(pane, text, issue=issue)
```

`GatedDispatcher` satisfies the `Dispatcher` protocol, so it can replace
`TmuxDispatcher` wherever that protocol is accepted.

### New entry point: `drive_many(issues, ...)` (in `orchestrator.py`)

```python
def drive_many(
    issues: Sequence[int],
    *,
    reader: Reader,
    dispatcher: TmuxDispatcher,
    max_iterations: int,
    dry_run: bool = True,
    halt_path: Path = HALT_PATH,
    max_workers: int = 3,
) -> dict[int, DriveResult]:
    """Drive multiple issues concurrently under pane-level serialization.

    drive() itself is unchanged; PaneGate + GatedDispatcher are the only
    new concurrency primitives. Pane-level serialization guarantees that
    no two concurrent dispatches target the same tmux pane simultaneously.
    """
    gate = PaneGate()
    gated = GatedDispatcher(dispatcher, gate)
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {
            issue: pool.submit(
                drive, issue,
                reader=reader, dispatcher=gated,
                max_iterations=max_iterations, dry_run=dry_run,
                halt_path=halt_path,
            )
            for issue in issues
        }
    return {issue: fut.result() for issue, fut in futures.items()}
```

`drive_many` is **additive**: existing `drive()` callers (`drive_cli.py`,
unit tests) are completely unaffected.

### Components unchanged

| Component | Change |
|---|---|
| `Reader` / `GitHubReader.fetch` | None — already stateless per call |
| `MawState` | None — already a pure frozen dataclass |
| `drive()` signature | None — `drive(issue, *, reader, dispatcher, ...)` unchanged |
| `.maw/HALT` sentinel | None — global kill-switch is intentional |
| `TmuxDispatcher` | None — `GatedDispatcher` wraps it without modifying it |

## Options considered

### Option A — Per-issue pane triple

Each issue gets its own dedicated ARCHI/ENGIN/REV pane set. With N concurrent
issues, 3N panes must exist.

- **`drive()` change:** `drive(issue, *, pane_offset: int = 0, ...)` — panes
  are `1+pane_offset`, `2+pane_offset`, `3+pane_offset`.
- **`Reader` / `MawState`:** No change.
- **Pros:** True parallelism at the pane level; no locking.
- **Cons:** Pane sprawl (3N panes required upfront); operator must provision
  pane triples before invoking `drive_many`; operational complexity; each
  pane must have an agent loaded and awake. Disproportionate infrastructure
  cost for the v2 use case.

**Rejected:** Pane provisioning is an infrastructure-level commitment that v2
should not impose. Option B unlocks multi-issue orchestration without changing
the physical pane layout.

### Option B — Pane-level serialization / scheduler gate (this ADR)

Issues share the existing 3-pane set. A `PaneGate` ensures no two concurrent
issues dispatch to the same pane simultaneously. Issues queue at the pane;
within one pane’s queue, dispatch is serial.

- **`drive()` change:** None — signature unchanged.
- **`Reader` / `MawState`:** No change.
- **Pros:** No infrastructure change; `drive()` stays simple; matches current
  hardware reality.
- **Cons:** Throughput bounded by pane availability — only one issue can be
  in active dispatch to ENGIN at a time. Not true pane-level parallelism.

**Accepted** as the v2 starting point.

### Option C — Async `drive()`

Convert `drive()` to `async def drive(...)`. Concurrency via `asyncio.gather`.
`Reader` and `Dispatcher` become async protocols.

- **`drive()` change:** Full rewrite to `async def`. All callers updated.
- **`Reader` / `Dispatcher`:** Async protocol variants required.
- **Pros:** True async concurrency; idiomatic Python for IO-bound tasks.
- **Cons:** `TmuxDispatcher` shells `subprocess` (blocking by nature) — async
  provides no throughput benefit without a threadpool bridge. Large refactor
  infects every callsite. Disproportionate complexity.

**Rejected:** High refactor cost, low benefit for the actual bottleneck
(tmux dispatch is always blocking subprocess IO).

## Implementation surface

| File | Change |
|---|---|
| `src/bst_coffee/maw/orchestrator.py` | Add `PaneGate`, `GatedDispatcher`, `drive_many` |
| `tests/test_maw_orchestrator.py` | 4 new tests: `test_pane_gate_serializes`, `test_drive_many_returns_per_issue_results`, `test_drive_many_halts_on_halt_sentinel`, `test_gated_dispatcher_passes_pane_arg` |
| `tests/test_contributors.py` | Scope guard update |
| `CHANGELOG.md` / `pyproject.toml` | BUMP — new public API (`drive_many`, `PaneGate`, `GatedDispatcher`) |

## Consequences

### Positive

- `drive()` API is completely unchanged — zero migration cost, zero test
  updates needed for existing `drive()` tests.
- `Reader`, `MawState`, the pure cores — untouched.
- `PaneGate` is the strongest possible tmux safety guarantee: no interleaved
  keystrokes, regardless of issue count.
- `drive_many` is additive — the CLI, existing unit tests, and any future
  callers of `drive()` need no changes.
- `GatedDispatcher` satisfies the `Dispatcher` protocol — injectable into
  tests with a `RecordingDispatcher`-style double without real tmux.

### Failure isolation

`ThreadPoolExecutor` captures each `drive()` exception inside its `Future`.
One issue’s `drive()` raising an unhandled exception does **not** cancel, abort,
or interrupt the remaining issues’ threads — they run to completion. This
satisfies the requirement: one issue failure must not abort others.

The result aggregation `{issue: fut.result() for issue, fut in futures.items()}`
re-raises the first captured exception. For `drive()` — which is designed to
return `DriveResult` rather than raise — this line should only encounter
exceptions in genuinely abnormal circumstances (programming bugs, not normal
operational outcomes). In those cases the exception propagates to the
`drive_many` caller, which is the appropriate escalation path.

### `max_workers` bound

`max_workers=3` matches the current physical pane count (one per seat: ARCHI,
ENGIN, REV). This ensures at most one active `drive()` per pane at any moment
when `max_workers == pane count`. Callers may lower the bound; raising it above
the physical pane count provides no additional throughput due to `PaneGate`
serialization.

### Negative / risks

- Throughput is still bounded by pane availability: at most one active
  dispatch per pane at any moment. True parallel pane throughput requires
  Option A (future ADR).
- `PaneGate` + `ThreadPoolExecutor` introduce threading into the impure
  shell. `TmuxDispatcher` has no mutable state after construction (low risk),
  but test doubles (`RecordingDispatcher`, `FakeDispatcher`) must handle
  concurrent calls safely.
- If one issue’s `drive()` stalls (e.g., infinite poll loop under `dry_run`),
  it holds its pane lock — blocking any other issue that needs the same pane.
  Mitigation: `max_iterations` budget on `drive()` already bounds loop depth.

### Out of scope (ADR-0006)

- Pane provisioning for Option A (per-issue pane triples)
- `async def drive()` (Option C)
- Per-issue rate-limit budgeting across concurrent GitHub readers
- Per-issue `.maw/HALT` sentinel (the global kill-switch is intentional)
- Dynamic `max_workers` scaling based on active pane count
