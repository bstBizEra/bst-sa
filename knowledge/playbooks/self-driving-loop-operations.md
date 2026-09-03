# Playbook: running the self-driving loop end-to-end (the operator "Teach One")

> Distilled from the #137 self-driving capstone — the first hands-off `drive()`
> run, which drove #197 plan→+1→build→CI→review→merge→done (full detail in the
> `memory.md` capstone rrr, *"#137 self-driving capstone"*, 2026-06-13).
> Companion to `fenced-pane-operations.md` (the panes), `worktree-freshness.md`
> (the pre-drive refresh), and `mission-authoring.md` (the mission format).
>
> Goal: an operator can run the autonomous loop **without hand-holding**. The
> controller drives every *agent* dispatch from GitHub state; the human acts only
> at the two irreducible gates — **+1** and **merge**.

---

## 0. The loop in one breath

`drive(issue)` reads GitHub state → decides the next action → if that action is an
agent step (plan / build / review) it **signs and dispatches** the mission to the
seat's pane; if it is a human gate (`await_approval` / `await_merge`) or `done` it
**stops**. The operator ticks it one stage at a time, approves the plan once,
merges once. Everything between is autonomous.

```
issue ─▶ plan(auto) ─▶ +1 (HUMAN) ─▶ build(auto) ─▶ CI ─▶ review(auto) ─▶ merge (HUMAN) ─▶ done
         ARCHI/pane1                  ENGIN/pane2          REV/pane3
```

---

## 1. Pre-drive preconditions (do ALL of these first)

A hands-off run only stays hands-off if the environment is set up before the first
tick. Each of these maps to a seam the capstone hit when it was missing.

### 1a. P3 token-shim adopted (no hourly respawns)

The fenced seats refresh `GH_TOKEN` per-`gh`-call from the broker file, kept fresh
by a vily user-cron — so a token minted after an agent started is picked up on its
next `gh` call (no `--continue` respawn). Confirm the three adoption switches are
live (see `fenced-pane-operations.md` for install detail):

```bash
# shim is on the fenced PATH and resolves before /usr/bin/gh
which gh                      # → …/scripts/shim/gh
# broker file exists, non-empty, group-readable by bst-agent
ls -l /opt/bst-sa/keys/.gh-token
# vily cron re-mints it (look for the agent-token line)
crontab -l -u vily
```

> ⚠️ If `which gh` is `/usr/bin/gh`, the shim is **not** adopted — agents will hit
> 401 mid-run and fail-closed. Fix PATH before driving, don't drive and hope.

### 1b. All three agent worktrees refreshed to origin/main

A seat on a stale branch resolves a stale `bst_coffee` and the Step-0 verify import
fails *before any git op* (capstone seam 3 — `agents/2` was 47 commits behind). Run
the idempotent refresh from `worktree-freshness.md` — **operator-run, from the root
repo, not a seat command** (see that playbook; `git -C` is denied for seats):

<!-- context: operator -->
```bash
for N in 1 2 3; do
  git -C /opt/bst-sa/agents/$N fetch origin
  git -C /opt/bst-sa/agents/$N reset --hard origin/main
done
```

> ⚠️ `reset --hard` discards uncommitted scratch in the seat — intended for a drive
> precondition (every real artifact lands via a pushed branch + PR), never run over
> a worktree holding unpushed work you mean to keep.

### 1c. Operator key present and pointed-at for the drive process

The dispatcher **signs** each mission with the operator private key; agents verify
against the matching public key. Two distinct env vars:

```bash
# the DRIVE/SIGN process (operator side) — private key, default operator.key.pem
export BST_OPERATOR_KEY_PATH=/opt/bst-sa/keys/operator.key.pem
ls -l "$BST_OPERATOR_KEY_PATH"

# the AGENT verify recipe (fenced side) — public key
echo "$BST_OPERATOR_PUBKEY_PATH"   # must be set in each seat's env
```

### 1d. (recommended) gh GraphQL PR-resolution smoke check

`GitHubReader` resolves the linked PR over `gh api graphql` (capstone seam 6 — the
old `--json closedByPullRequestsReferences` died on host `gh` 2.4.0). Confirm the
host can run it before driving — the one-liner is in `worktree-freshness.md` §5.

---

## 2. The drive loop — tick one stage at a time

The supervised entry is the **`bst-maw-drive <issue>`** console script (OS-2 #234)
— the coach kicks it from the operator/vily seat (it holds the tmux socket the
dispatcher targets); it drives the issue to its next gate, prints ONE structured
halt line, and exits with a code you can branch on (§8). Or call `drive()` directly
with `max_iterations=1` to advance exactly one stage per tick and inspect the trace:

```bash
uv run --project /opt/bst-sa python - <<'PY'
from bst_coffee.maw import drive, GitHubReader, TmuxDispatcher

result = drive(                            # -> DriveResult(actions, halt, pr)
    197,                                   # the issue to drive
    reader=GitHubReader(),
    dispatcher=TmuxDispatcher(window="ai-bst-sa:0", clear_settle=0.6),
    max_iterations=1,                      # ONE stage per tick — re-run to advance
    dry_run=False,                         # live: actually signs + dispatches
)
print(result.halt, result.actions[-1].kind)   # the halt reason + stage reached
PY
```

- `drive()` now returns a **`DriveResult`** NamedTuple — `result.actions` is the
  trace (the old return value), `result.halt` is the structured stop reason
  (`await_approval`/`await_merge`/`done`/`network`/`stalled`/`halted`/`exhausted`),
  and `result.pr` is the linked PR number (for the `await_merge` line). Index the
  trace via `result.actions[-1]`, **not** `result[-1]` (that's `pr`).
- `dry_run=False` is what makes it live — `dry_run=True` decides + prints without
  dispatching (use it to preview the next action safely).
- The returned trace's last action tells you where the loop stopped: an agent
  dispatch (`route_plan`/`route_build`/`route_review`), a gate
  (`await_approval`/`await_merge`), or `done`.
- `clear_settle=0.6` is the post-`/clear` settle that keeps the mission out of
  scrollback (capstone seam 1). The window is the tmux window holding the seats.
- **Kill-switch:** `drive()` checks `halt_path` at the top of every iteration —
  drop the HALT file and the loop stops cleanly before any further dispatch.

After a tick dispatches an agent, wait for that agent to post its result
(plan comment / PR / review), then tick again — `build_state` will see the new
state and route the next stage.

---

## 3. The two human gates

The controller **never** approves and **never** merges — those are the only
authority surface, and they stay human (the constitution).

### +1 (plan approval) — `await_approval`

After ARCHI posts the plan, the operator approves by posting an issue comment whose
body contains the literal marker `build_state` looks for:

```bash
gh issue comment 197 -R BizEraERP/bst-sa \
  --body-file - <<'EOF'
+1 — plan approved, proceed to build.
<!-- founder/operator approval -->
EOF
```

`build_state.human_approved` flips `True` only when a comment body contains
`<!-- founder/operator approval -->`. The next tick then routes build.

### merge — `await_merge`

After REV's LGTM and green CI, the operator merges:

```bash
gh pr merge <PR#> -R BizEraERP/bst-sa --squash --delete-branch
```

> ⚠️ **#199 seam (OPEN):** REV posts its LGTM as a `--comment`, **not**
> `gh pr review --approve` (structural approval is the operator gate). So
> `_verdict_of` reads the verdict as `none` and `drive()` does **not** yet surface
> a distinct `await_merge` halt. That's fine — `await_merge` is a human gate
> anyway: the operator merges on REV's **posted LGTM comment**. When #199 lands
> (consume REV's `<!-- agent: reviewer -->` comment-marker verdict), `drive()` will
> surface `await_merge` on its own.

---

## 4. What each agent does on receipt (so you know it's healthy)

Every dispatched seat does the same two things before its real work — watch for both
in the pane:

1. **Verify-first.** It saves the `MAW-SIGNED` block to `mission.txt` and runs the
   canonical Step-0 recipe pinned to the canonical repo, proceeding **only** on
   `ok True`:

   ```bash
   uv run --project /opt/bst-sa python - <<'PY'
   import os, pathlib
   from bst_coffee.maw import MissionEnvelope, verify_mission
   raw = pathlib.Path("mission.txt").read_text()
   # …reconstruct envelope from the MAW-SIGNED header + verbatim BEGIN/END body…
   pubkey = pathlib.Path(os.environ["BST_OPERATOR_PUBKEY_PATH"]).read_bytes()
   print("ok", verify_mission(envelope, pubkey).ok)
   PY
   ```

   `--project /opt/bst-sa` resolves the verifier from the operator-controlled main
   checkout — staleness-proof and tamper-resistant (capstone seam 3). On `ok False`
   the agent posts `MISSION-REJECTED: bad signature` and stops — a healthy refusal,
   not a failure to fix by weakening the check.

2. **Emit its role marker.** The agent ends its plan/verdict comment with its own
   `<!-- agent: ROLE -->` marker (`architect` / `reviewer`). `build_state` keys off
   that marker to advance — without it, the loop re-routes the same stage forever
   (capstone seam 4). (Engineer is the exception: a build is detected structurally
   via the PR, not a marker.)

Seat ↔ pane ↔ role: pane 1 = ARCHI (`agents/1`), pane 2 = ENGIN (`agents/2`),
pane 3 = REV (`agents/3`); the envelope's `agent` field is the pane number.

---

## 5. Operating rules (the hard-won ones)

> ⚠️ **BARE `uv run` — never a `PATH=` prefix.** Post-P3-adoption the L0 manifest
> **denies a `PATH=…:$PATH` command prefix** and **denies shell pipes**. Every
> mission recipe and operator command must be flush, bare-prefixed
> (`uv run …`, `git …`, `gh …`) — no `PATH=… cmd`, no `cmd | other`. A recipe that
> deviates from this is the spoof signal, not a convenience.

> ⚠️ **Coach git via `sg bst-agent`.** The `.git` is shared across the fenced
> seats. A coach/operator `git fetch` run as plain `vily` leaves `vily:vily`-owned
> objects the bst-agent seats can't write (capstone seam 5). Run coach git under
> `sg bst-agent` (or root-normalize ownership after) so objects land
> group-writable from the start.

> ⚠️ **`TmuxDispatcher` is the real dispatch path.** The live-validated hardening
> (settle-after-`/clear` + bracketed `load-buffer`/`paste-buffer`) is now *inside*
> `TmuxDispatcher.dispatch`; the prototype `scripts/_demo_drive.py` is **retired**.
> Don't resurrect it — drive through `TmuxDispatcher`.

Plus the standing fence rules: no leading `cd`, and **`git -C` is denied too** — a
seat runs git from the worktree its pane was launched in, with no path prefix at
all. (`_default_seat_cwd` fixes that cwd for `SubprocessDispatcher`, the Windows
default; `TmuxDispatcher` — the Linux/WSL2 default — inherits whatever created the
pane, so this is a property of pane setup, not something the code guarantees.); `--body-file` for any URL/multi-line body; `git grep`, never bare
`grep`.

---

## 6. The 7 integration seams — quick reference

The capstone surfaced 7 seams between components that all passed unit tests but had
never carried a live mission. Recognize a recurrence fast here; full
symptom→root-cause→fix detail is in the `memory.md` capstone rrr.

| # | Seam | Status |
|---|------|--------|
| 1 | `TmuxDispatcher` raced `/clear` → mission in scrollback; flaky multiline submit | ✅ FIXED (#192/#193 — settle + paste-buffer) |
| 2 | Step-0 verify named `python3` (L0-denied; can't import `bst_coffee`) | ✅ FIXED (#189/#190 — `uv run python`) |
| 3 | Verify built from the agent's stale/tamperable worktree | ✅ FIXED (#192/#193 — `uv run --project /opt/bst-sa`) |
| 4 | Role templates didn't emit `<!-- agent: ROLE -->` → loop re-routed forever | ✅ FIXED (#192/#193 — templates emit the marker) |
| 5 | Shared-`.git` ownership drift (coach git as `vily`) | ⚠️ operational — coach git via `sg bst-agent` (not yet code-enforced) |
| 6 | `GitHubReader` used a `gh` 2.4.0-unsupported field → loop never saw the PR | ✅ FIXED (#195/#196 — `gh api graphql`) |
| 7 | Verdict read from `APPROVED` state, but REV posts `--comment` LGTM | 🔧 OPEN (#199 — operator merges on the posted LGTM meanwhile) |

---

## 7. "Healthy" baseline — what a good run looks like

Compare any run against the capstone's #197 run, the known-good reference:

- **Sequence:** `plan → +1 → build → CI → review → merge → done`; the final action
  is `done` (the capstone trace ended `('done', None)`).
- **Every agent verified `ok True`** at Step 0 before acting (and refused honestly
  if it couldn't — never fabricated a verification).
- **Zero L0 denies on the happy path** — every command an agent ran was within its
  granted prefixes. A deny on the happy path means a recipe drifted from the bare-
  `uv run` / no-pipe contract (rule §5), not that the fence is wrong.
- **Humans touched only +1 and merge.** Any other human intervention is a seam to
  log and file as an issue — that is exactly how the 7 above were found.

---

## 8. OS-2 (#234) — the hardened `bst-maw-drive` entry (governance model B)

OS-2 Phase A graduates the loop from "the coach hand-ticks `drive()` in a heredoc"
to a **single resilient kick** that survives a flaky network and refuses to spin
forever. It is deliberately **model B**: the coach is the **legitimate `BizEraERP`
delegate**, so there is **no credential separation and no "refuse if
login==BizEraERP" pre-flight** (those are model-A only and were dropped). The
quality gate stays exactly where it was — the coach reviews the plan/PR and posts
the +1 / merges **as the delegate**, then re-kicks. Only the mechanical
seat-routing is automated.

### The kick + the halt table

```bash
bst-maw-drive 234        # drives #234 to its next gate, prints one halt line, exits
```

| `result.halt` | line printed | exit | what the coach does next |
|---------------|--------------|------|--------------------------|
| `await_approval` | `HALTED: await_approval — founder/delegate posts the +1 on #<n>` | `0` | review the plan, post the +1 (§3), re-kick |
| `await_merge` | `HALTED: await_merge — merge PR #<m>` | `0` | review the PR + green CI, merge (§3), re-kick |
| `done` | `DONE: #<n>` | `0` | nothing — the issue wound down |
| `network` | `HALTED: network — transient gh failure after N retries; safe to re-run` | **≠0** | just re-run the same kick (idempotent — no partial action was taken) |
| `stalled` | `HALTED: stalled at <kind> on #<n> — likely operator-push needed` | **≠0** | the bots can't advance it (e.g. ENGIN can't push `.github/`); the coach pushes by hand, then re-kicks |

A `0` exit is a **clean human gate or terminal**; a non-zero exit is **"a human
must do something before the next kick"**. That split is what lets a wrapper cron
re-kick on `0`-gates after the human acts, and surface non-zero halts for
attention.

### The three resilience hardenings (all fail-SAFE)

1. **Bounded network retry** (`_with_retry`): `GitHubReader.fetch` retries on a
   **network-shaped** `gh` failure only — `could not resolve host` / `connection
   timed out` / `temporary failure in name resolution` — with capped exponential
   backoff (1s, 2s, 4s). A **404 / auth / parse** failure is FATAL: no retry, it
   propagates immediately (retrying a 404 just wastes time and hides the real
   error). The `tmux` dispatch path gets a lighter 2-attempt retry.
2. **Fail-safe network halt**: if `fetch` still fails after its retries, `drive()`
   takes **no dispatch and no partial action** — it returns the `network` halt, so
   re-running is always safe.
3. **Bounded CI poll + routing poll-wait**: `await_ci` sleeps an injected interval
   (default 30s) between re-fetches and is **capped** (`max_ci_polls`) — never a
   tight `gh`-hammering loop; if CI never resolves it halts `stalled`. Likewise a
   **routing** action (#239, v0.35.0): a dispatched agent takes **minutes** to
   advance the state, so when the controller returns the **same** routing action
   over an unchanged state the loop **poll-waits** (`routing_poll_interval`, default
   30s; injected) and re-reads **without re-dispatching** — capped at
   `max_routing_polls` (default 20), after which the no-progress case halts
   `stalled` (the operator-push / stuck case). This replaced the original
   `stall_limit` guard, which re-read immediately and re-dispatched the mission ~3×
   in milliseconds — false-stalling before a live agent could ever finish. A routing
   need is now dispatched **once**; everything after is a bounded poll for the
   agent's pickup.

> The retry/poll **sleep is dependency-injected** (and the reader/dispatcher/`drive`
> in the CLI are injectable) precisely so all of this is unit-tested with **no live
> `gh`, no real `tmux`, and no real wall-clock** — see `tests/test_drive_cli.py` and
> the OS-2 cases in `tests/test_maw_orchestrator.py`.

> ⚠️ **`stalled` ≠ a bug to silence.** It is the loop telling you a human step is
> needed (most often an operator push for a path the bots lack scope on, e.g.
> `.github/` workflows). Don't raise `max_routing_polls` to paper over it — do the
> push. If a *healthy* agent legitimately needs longer than `max_routing_polls ×
> routing_poll_interval` (~10 min by default), raise the interval, not just the cap.

This builds on, and does not replace, §2's per-tick `drive()` — `bst-maw-drive` is
the supervised wrapper around it for the common "drive to the next gate" kick.

---

## 9. #239 (v0.35.0) — the routing poll-wait: the last gap to *live* self-driving

OS-2 Phase A (#234) proved `drive()` end-to-end in **dry-run** — `GitHubReader` +
controller routing + the bounded CI poll all worked against real GitHub state. But
a **live** kick still false-stalled, and #239 named exactly why: `drive()` only
poll-waited on `await_ci`. For a **routing** action it re-read immediately, saw the
unchanged state (the agent was still working — agents take *minutes*), and
**re-dispatched** the mission — firing it ~3× in milliseconds and halting `stalled`
long before the agent could post its plan/PR/review.

v0.35.0 closes that: a routing need is **dispatched once**, then `drive()`
**poll-waits** for the dispatched agent to advance the state — the routing analogue
of the `await_ci` poll (see §8.3). This is the single engineering change that moves
`drive()` from "validated in dry-run" to "self-routes a *live* cycle."

**What is the true MAW now (and what still isn't automatic — by design):**

- ✅ **Self-routing between gates** — `drive()` dispatches each agent step and waits
  for it, advancing `plan → build → CI → review` from GitHub state with no human
  hand-routing.
- 🔒 **The two human gates stay human, forever** — `await_approval` (+1) and
  `await_merge` are structurally un-bypassable (the constitution). The "true MAW"
  ceiling is **operator-as-gate-keeper, not operator-removed.** Don't try to
  automate the +1/merge; that is a feature, not a gap.
- 🧰 **Operator legs that remain** (outside the loop's code): for a fully hands-off
  live run the **+1 must be authored by the human `BizEraERP`** (the identity gate),
  and a real **backlog volume** is what justifies turning unattended driving on
  (until then, the supervised `bst-maw-drive` kick per §8 is the operating mode).
- 🔎 **Likely next live seam** (per #239): after poll-wait, watch that the dispatched
  mission actually **lands in the pane** and the agent **picks it up** — the same
  class of integration seam the #137 capstone surfaced (§6). Find it by *running it
  live*, then file it as an issue (don't pre-build for it).
