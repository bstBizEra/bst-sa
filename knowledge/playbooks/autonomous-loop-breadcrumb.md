# Playbook: Autonomous Loop Breadcrumb Protocol

**Knowledge ID:** SK-003  
**Status:** Approved  
**Owner:** SARCHI  
**Version:** 1.0  
**Last updated:** 2026-06-26

> Companion to `self-driving-loop-operations.md` (the loop mechanics) and
> `fenced-pane-operations.md` (pane setup). The loop can run for tens of minutes
> and dispatch across three seats; without breadcrumbs, the operator lands mid-run
> with no record of what was dispatched, what was skipped, or why the loop stopped.
> This protocol defines the four events that produce a GitHub comment and the exact
> format for each, so any observer can reconstruct the loop's state from the issue
> thread alone.

---

## Why breadcrumbs

The autonomous `drive()` loop is opaque between ticks: it dispatches missions to
tmux panes, polls GitHub, and returns a halt. If the operator walks away, a network
timeout kills the process, or an agent rejects the mission, the loop stops silently.
The issue thread has no record of what happened.

Breadcrumbs fix that: the **drive process** (not an agent) posts a lightweight
comment at four events. Those comments are the loop's audit trail and the operator's
resume map.

**What breadcrumbs are NOT:**
- Not a replacement for ARCHI's plan comment or REV's verdict comment (agents post
  those themselves — scope-signed with their role markers).
- Not a polling heartbeat (don't post every 30 seconds; post at structural events).
- Not a progress bar (breadcrumbs record what the loop *decided*, not that it is
  still alive).

---

## The four breadcrumb events

| Event | When to post | Comment type |
|---|---|---|
| `session_start` | Immediately before the first `drive()` tick | Issue comment |
| `mid_session` | After each successful agent dispatch (plan / build / review) | Issue comment |
| `stall` | When `drive()` returns `halt=stalled` or `halt=network` after retries | Issue comment |
| `resume` | Immediately before re-kicking a stalled or interrupted session | Issue comment |

---

## 1. session_start checkpoint

Post **before the first tick** — this anchors the session so any later event is
traceable to a specific drive invocation.

### What to record

- The issue number being driven
- The operator who kicked the drive (GitHub identity)
- The start timestamp (ISO-8601)
- A hash or tag identifying the drive process invocation (e.g. a short git SHA of
  the current `bst_coffee` version or the operator key fingerprint)
- Expected seat sequence: ARCHI→ENGIN→REV

### GH comment format

```
🍞 **BREADCRUMB** `session_start` — #<issue>

**Kicked by:** @<operator>  
**Time:** <YYYY-MM-DDTHH:MM:SSZ>  
**bst_coffee:** v<version> (`<short-sha>`)  
**Operator key:** `sha256:<pubkey-fingerprint>` (first 16 chars)  
**Seat sequence:** ARCHI (pane 1) → ENGIN (pane 2) → REV (pane 3)  
**Dry-run:** no

Next action will be posted as `mid_session` after each dispatch.

<!-- breadcrumb: session_start -->
```

### CLI recipe

```bash
gh issue comment <ISSUE> -R BizEraERP/bst-sa --body-file - <<'EOF'
🍞 **BREADCRUMB** `session_start` — #<ISSUE>

**Kicked by:** @BizEraERP
**Time:** 2026-06-26T00:00:00Z
**bst_coffee:** v0.37.0 (c649387)
**Operator key:** `sha256:abcdef0123456789` (first 16 chars)
**Seat sequence:** ARCHI (pane 1) → ENGIN (pane 2) → REV (pane 3)
**Dry-run:** no

Next action will be posted as `mid_session` after each dispatch.

<!-- breadcrumb: session_start -->
EOF
```

---

## 2. mid-session update

Post **after each successful agent dispatch** — once for the plan dispatch, once for
the build dispatch, once for the review dispatch. This gives the operator a real-time
view of the loop's progress and confirms each mission reached its seat.

### What to record

- Which seat was dispatched (role + pane)
- The issue/PR the mission covers
- The action kind (`route_plan`, `route_build`, `route_review`)
- The dispatch timestamp
- What the loop will do next (poll-wait for agent pickup or advance to the next gate)

### GH comment format

```
🍞 **BREADCRUMB** `mid_session` — #<issue>

**Dispatched:** <ROLE> (pane <N>)  
**Action:** `<action_kind>`  
**PR:** #<pr> *(if a PR exists at this point)*  
**Time:** <YYYY-MM-DDTHH:MM:SSZ>  
**State:** polling for agent pickup (`routing_poll_interval` = <Ns>, cap = <M> polls)

<!-- breadcrumb: mid_session -->
```

### Example — after plan dispatch

```
🍞 **BREADCRUMB** `mid_session` — #349

**Dispatched:** ARCHI (pane 1)
**Action:** `route_plan`
**PR:** none yet
**Time:** 2026-06-26T00:05:12Z
**State:** polling for agent pickup (routing_poll_interval = 30s, cap = 20 polls)

<!-- breadcrumb: mid_session -->
```

### Example — after build dispatch (PR known)

```
🍞 **BREADCRUMB** `mid_session` — #349

**Dispatched:** ENGIN (pane 2)
**Action:** `route_build`
**PR:** #350
**Time:** 2026-06-26T00:18:44Z
**State:** polling for agent pickup (routing_poll_interval = 30s, cap = 20 polls)

<!-- breadcrumb: mid_session -->
```

---

## 3. stall-detection

A stall is declared when `drive()` returns `halt=stalled` (routing polls exhausted
without the agent advancing state) or `halt=network` (network retries exhausted).

### Trigger conditions

| Condition | `drive()` halt | Root cause |
|---|---|---|
| Agent never picked up the mission | `stalled` | Pane not alive, mission in scrollback, or verify `ok False` |
| Agent picked up but never posted output | `stalled` | Agent blocked on a denied capability or fence error |
| CI never resolved | `stalled` | CI runner down, or PR branch deleted mid-run |
| `gh` API unreachable after retries | `network` | Network partition, GitHub outage |

### Stall breadcrumb format

```
🍞 **BREADCRUMB** `stall` — #<issue>

**Halt:** `<halt_reason>`  
**At action:** `<last_action_kind>`  
**PR:** #<pr>  
**Polls exhausted:** <N> × <interval>s = <total>s  
**Time:** <YYYY-MM-DDTHH:MM:SSZ>  

**Diagnostic checklist:**
- [ ] Is pane <N> alive? (`tmux list-panes`)
- [ ] Did the agent post `ok False`? (check pane scrollback)
- [ ] Is the mission in scrollback vs current prompt? (may need re-dispatch)
- [ ] Is CI runner healthy? (check GitHub Actions)

Do NOT re-kick until the root cause is resolved. Post a `resume` breadcrumb when
ready to retry.

<!-- breadcrumb: stall -->
```

### Example

```
🍞 **BREADCRUMB** `stall` — #349

**Halt:** `stalled`
**At action:** `route_build`
**PR:** #350
**Polls exhausted:** 20 × 30s = 600s
**Time:** 2026-06-26T00:28:44Z

**Diagnostic checklist:**
- [ ] Is pane 2 alive? (`tmux list-panes`)
- [ ] Did the agent post `ok False`? (check pane scrollback)
- [ ] Is the mission in scrollback vs current prompt? (may need re-dispatch)
- [ ] Is CI runner healthy? (check GitHub Actions)

Do NOT re-kick until the root cause is resolved. Post a `resume` breadcrumb when
ready to retry.

<!-- breadcrumb: stall -->
```

---

## 4. resume patterns

A resume breadcrumb is posted **immediately before re-kicking** a stalled or
interrupted session. It closes the diagnostic gap (records what was fixed) and marks
the start of a new drive invocation so later events are attributable to the retry.

### Resume decision tree

```
stall or interrupted?
├── halt=network → just re-kick (no fix needed; drive is idempotent on network halt)
├── halt=stalled, cause=agent-rejection (ok False)
│   ├── verify the operator key is correct
│   ├── re-sign the mission if the key changed
│   └── re-kick
├── halt=stalled, cause=agent-never-picked-up
│   ├── confirm the pane is alive (ps -ef | grep bst-agent)
│   ├── confirm the mission landed in the prompt (not scrollback)
│   ├── if scrollback: re-dispatch manually, then re-kick
│   └── re-kick
└── halt=stalled, cause=CI-never-resolved
    ├── check GitHub Actions for the PR
    ├── re-run the failed job if transient
    └── re-kick once CI is green
```

### Resume breadcrumb format

```
🍞 **BREADCRUMB** `resume` — #<issue>

**Resuming from:** `<stall|interrupted>` at `<last_action_kind>`  
**Root cause identified:** <one-line diagnosis>  
**Fix applied:** <what was done to unblock>  
**Re-kick time:** <YYYY-MM-DDTHH:MM:SSZ>  
**PR:** #<pr>

<!-- breadcrumb: resume -->
```

### Example — resuming after a network stall

```
🍞 **BREADCRUMB** `resume` — #349

**Resuming from:** `network` at `route_build`
**Root cause identified:** GitHub API transient outage (429 rate-limit)
**Fix applied:** waited 5 minutes; API is responsive again
**Re-kick time:** 2026-06-26T00:35:00Z
**PR:** #350

<!-- breadcrumb: resume -->
```

### Example — resuming after agent rejection

```
🍞 **BREADCRUMB** `resume` — #349

**Resuming from:** `stalled` at `route_plan`
**Root cause identified:** agent posted `ok False` — operator key rotated but
  `BST_OPERATOR_PUBKEY_PATH` in pane 1 still pointed at the old key
**Fix applied:** updated `BST_OPERATOR_PUBKEY_PATH` in pane 1 to new key path
**Re-kick time:** 2026-06-26T00:42:10Z
**PR:** none yet

<!-- breadcrumb: resume -->
```

---

## Integration with `bst-maw-drive`

These breadcrumbs are currently posted **manually** by the operator. When SARCHI
approves automated posting as a future enhancement, the integration point is the
`DriveResult.halt` return value:

```python
result = drive(issue, reader=..., dispatcher=..., max_iterations=1)
if result.halt in ("stalled", "network"):
    # post stall breadcrumb here
    ...
elif result.actions and result.actions[-1].kind.startswith("route_"):
    # post mid_session breadcrumb here
    ...
```

Until that enhancement lands, the operator runs the comment recipe manually after
each tick, using the formats in §§ 2–4 above.

---

## Fail-to-Skill mapping

| Failure pattern | Breadcrumb mitigation |
|---|---|
| Operator re-kicks on a stalled agent that never picked up → double-dispatch | `stall` breadcrumb forces diagnosis before re-kick |
| Operator loses track of which seat was last dispatched after a long absence | `mid_session` breadcrumb records the last dispatch |
| Resume re-kicks at the wrong issue number (confusion after parallel drives) | `session_start` and `resume` both include the issue number |
| No record of why the loop stopped (network vs stalled vs operator abort) | `stall` breadcrumb records `halt_reason` + diagnostic checklist |
