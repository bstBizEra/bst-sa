<!--
ADR convention (MADR-lite — Markdown Any Decision Records, trimmed).
File: docs/adr/NNNN-kebab-title.md, with NNNN a zero-padded sequential number.
-->

# ADR-0005: P7 — Agent-Side Step-0 HMAC Verify Embedded in render_signed

**Status:** Proposed  
**Date:** 2026-06-26  
**Deciders:** SARCHI  
**Issue:** [#360](https://github.com/bstBizEra/bst-sa/issues/360)

---

## Context

P6 (ADR-0004, v0.38.0) wires `X-BST-Sig` into `TmuxDispatcher.dispatch`: every dispatched
mission body is prepended with an HMAC-SHA256 header computed over `canonical_bytes(env)`.
The receiving pane agent can see the header as plaintext, but verification is currently manual —
the agent must know to check it and must know the shared secret.

Without automated Step-0 verification, the `X-BST-Sig` header is an audit record but not an
enforcement boundary. A forged or replayed mission body (without a matching sig) would be
accepted silently.

## Decision

Embed a machine-readable **Step-0 verify instruction** inside `render_signed`'s output so that
every dispatched mission carries the verification procedure as part of its text. The receiving
pane agent executes Step-0 before acting on any subsequent step.

## Design

### 1. `render_signed` output format (current → P7)

**Current** (`render_signed` after P6):

```
X-BST-Sig: <64-hex>

--- MAW-SIGNED ---
issue: N
agent: N
ts: ISO8601
nonce: HEX

<mission steps>
```

**P7 addition** — prepend a Step-0 block before the mission steps:

```
X-BST-Sig: <64-hex>

--- MAW-SIGNED ---
issue: N
agent: N
ts: ISO8601
nonce: HEX

## Step 0 — Verify mission signature before acting

Run in your pane shell:
  python3 -c "
from bst_coffee.maw.signing import verify_dispatch, MissionEnvelope
import os, json
env = MissionEnvelope(issue=N, agent=N, steps='''<steps-verbatim>''', ts='ISO8601', nonce='HEX', sig='')
secret = open(os.environ['BST_OPERATOR_KEY'], 'rb').read()
ok = verify_dispatch(env, '<64-hex>', secret)
print('VERIFY:', 'OK' if ok else 'FAIL — DO NOT PROCEED')
"

If output is FAIL or BST_OPERATOR_KEY is unset, stop and post:
  gh issue comment N --body "STEP0_FAIL: signature mismatch — mission rejected, awaiting operator."

Proceed to Step 1 only after VERIFY: OK.

---

<mission steps starting at Step 1>
```

### 2. `verify_dispatch` reuse

`signing.verify_dispatch(env, sig_hex, secret)` already exists (P5). It reconstructs
`canonical_bytes(env)` and compares `hmac.compare_digest`. No new code needed in
`signing.py`.

### 3. Verification contract for empty sig

When `sig=''` (key was unset at dispatch time per P6 graceful degradation):

- The Step-0 block is **present** in `render_signed` output — it is **not** omitted.
- The Step-0 verify recipe runs and returns `ok False` (fail-closed behavior).
- Agent sees `ok False` → treats the mission as unauthenticated → STOP.

This is the **fail-closed** invariant: **empty sig → Step-0 present, verify fails.**
An empty signature is not a "no-verify" signal — it is a failed-verification signal.
The agent is never silently passed through on an unsigned mission.

> **Note (v0.38.1 correction):** An earlier draft of this section stated "Step-0
> block is omitted from `render_signed` output entirely" when `sig=''`. That
> wording described an unimplemented intent. The actual implementation always emits
> the Step-0 block, which is the safer (fail-closed) behavior. Corrected here.

### 4. Implementation scope

Changes are confined to `bst_coffee/maw/templates.py`:
- `render_signed(env: MissionEnvelope) -> str` gains a `step0_block` conditional on
  `env.sig != ""`
- The step0_block inlines `env.issue`, `env.agent`, `env.ts`, `env.nonce`, `env.sig`, and
  `env.steps` (verbatim, inside the Python string) so the agent can copy-paste one command

No changes to `orchestrator.py`, `signing.py`, `mission.py`, or the controller.

### 5. Test additions (`tests/test_maw_templates.py`)

- `test_render_signed_includes_step0_block` — sig present → Step-0 block in output
- `test_render_signed_empty_sig_includes_step0_block` — sig="" → Step-0 block IS present
- `test_render_signed_empty_sig_fails_verification` — sig="" → recipe returns `ok False`
- `test_step0_block_contains_verify_dispatch_call` — output contains `verify_mission`
- `test_step0_block_contains_correct_issue_agent` — values interpolated correctly

## Consequences

### Positive

- Closes the gap between "audit record" and "enforcement boundary" without new deps
- Verification is human-readable — the agent understands what to do from the mission text
- Reuses `verify_dispatch` already shipped in P5 — no new signing code
- Fail-closed: empty/missing sig triggers verify which returns `ok False`, not silent pass

### Negative / Risks

- Step-0 adds ~15 lines to every dispatched mission body (minor token cost)
- The inline Python snippet embeds `env.steps` verbatim — if steps contain triple-quotes,
  the snippet breaks. Mitigation: escape or base64-encode `steps` inside the snippet.
  **This is a build-time concern for ENGIN, not a design-blocker.**
- Shared-secret exposure risk: agent must have `BST_OPERATOR_KEY` set in its environment.
  P3 env-hardening (respawn-agent.sh) already exports this path. No new exposure.

## Alternatives Considered

**A. Automated cryptographic enforcement in the dispatch loop** — the controller checks the
sig before calling `next_action`. Rejected: the controller is pure (no IO); adding a
crypto check couples it to the key-loading path, breaking the purity invariant (ADR-0001).

**B. No agent-side verify (audit-only)** — the current P6 state. Rejected for P7: the sig
header is visible in the body anyway; embedding the verify instruction costs almost nothing
and upgrades the audit record to an active gate.

**C. Separate `verify` slash-command** — a new `/bst-verify` command the agent calls.
Rejected: adds a custom slash-command dependency; the inline Python is simpler and
self-contained.

---

## Implementation Checklist

- [ ] ENGIN: modify `render_signed` in `templates.py` — conditional Step-0 block
- [ ] ENGIN: handle triple-quote escaping in inline steps snippet
- [ ] ENGIN: add tests to `test_maw_templates.py`
- [x] ENGIN: correct §3 wording (empty-sig → fail-closed, not omit) — v0.38.1
- [ ] REV: verify Step-0 block text is unambiguous for a pane agent
- [x] REV: verify empty sig → Step-0 present + ok False (confirmed v0.38.1)
