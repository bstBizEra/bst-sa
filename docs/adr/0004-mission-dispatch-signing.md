<!--
ADR convention (MADR-lite — Markdown Any Decision Records, trimmed).
File: docs/adr/NNNN-kebab-title.md, with NNNN a zero-padded sequential number.
Sections: Title · Status · Context · Decision · Consequences (plus any
decision-specific sections, e.g. trigger criteria). Status vocabulary:
Proposed / Accepted / Superseded by ADR-NNNN. This preamble is the
self-documenting format spec for ADR-0002+; the index lives in README.md.
-->

# ADR-0004: Mission Dispatch Signing

## Status

Accepted

## Context

### The dispatch security gap

The MAW send-keys dispatch channel (`TmuxDispatcher`) is unauthenticated by
default: any process that can write to an agent's pane can impersonate the
operator and inject arbitrary steps. P-BRAIN v2 (#166) addressed this for the
primary signing path with Ed25519 operator-key signing in
`src/bst_coffee/maw/mission.py` — the operator holds an Ed25519 private key,
each dispatched `MissionEnvelope` is signed, and the receiving agent verifies
the signature before acting (fail-closed).

### Why a second signing primitive

Ed25519 is asymmetric: the private key signs; the public key verifies. This
provides non-repudiation (only the private-key holder can produce a valid
signature) and is the right choice for production operator dispatch.

Two gaps remain:

1. **Setup cost.** Ed25519 requires generating and securely distributing a key
   pair. In ephemeral environments (CI pipelines, sandboxed testing, new agent
   bootstrap) where PKI management is impractical, a simpler secret-based
   alternative is needed.

2. **Shared-secret dispatch.** Some dispatch contexts — particularly automated
   pipeline dispatch where both sides are controlled by the same trusted
   process — benefit from a symmetric primitive that has zero external
   dependencies (pure stdlib) and is trivial to provision via an environment
   variable or mounted secret file.

### HMAC-SHA256 properties

HMAC-SHA256 (RFC 2104 + FIPS 198-1) is a keyed message-authentication code
built on SHA-256. Given the same key and message, it always produces the same
fixed-length digest. Key properties:

| Property | Ed25519 | HMAC-SHA256 |
|---|---|---|
| Algorithm class | Asymmetric | Symmetric |
| Key material | Private key (signing) + public key (verify) | Single shared secret |
| Non-repudiation | Yes | No — verifier also knows the key |
| Dependencies | `cryptography` (already in deps) | stdlib only (`hmac`, `hashlib`) |
| Setup cost | Key pair generation + distribution | Single secret provision |
| Constant-time verify | Via `cryptography` | Via `hmac.compare_digest` |

### Existing art in the codebase

`canonical_bytes()` in `mission.py` already provides the deterministic payload
serialization that any signing layer needs. The new primitive re-uses it
directly — the signed bytes are identical regardless of which algorithm is used
to sign them, so both algorithms cover the same mission envelope fields.

## Decision

Add `src/bst_coffee/maw/signing.py` — a **pure, stdlib-only** HMAC-SHA256
signing module that exposes two functions:

- `sign_dispatch(env, secret) → str` — returns the HMAC-SHA256 hex digest of
  `canonical_bytes(env)`.
- `verify_dispatch(env, secret) → MissionVerdict` — verifies `env.sig` against
  `secret`; fail-closed (any error → `ok=False`, never raises into a pass);
  uses `hmac.compare_digest` for constant-time comparison.

The module reuses `MissionEnvelope`, `MissionVerdict`, and `canonical_bytes`
from `mission.py`. It does **not** replace Ed25519 — both primitives are
available. Ed25519 remains the operator-dispatch standard; HMAC-SHA256 is the
lightweight alternative for automated/bootstrapped contexts.

### Options considered

**Option A — HMAC-SHA256 only (replace Ed25519):** Rejected. Loses
non-repudiation; the verifying agent holds the signing secret (a compromised
agent could sign missions). Ed25519's asymmetry is a meaningful security
property for production operator dispatch.

**Option B — HMAC-SHA256 as complement (this decision):** Accepted. Additive,
zero new dependencies, and occupies the "simpler path" slot without displacing
the stronger primitive.

**Option C — Defer, no new signing primitive:** Rejected. The gap is real —
CI/bootstrap environments have no good path to Ed25519 key material today.

## Implementation — P6 (#346)

`sign_dispatch` is wired into `TmuxDispatcher.dispatch()` in
`src/bst_coffee/maw/orchestrator.py` as a second, independent authentication
layer alongside the existing Ed25519 path.

**Wire-in point:** between `render_signed(self.signer(unsigned))` (Ed25519) and
the tmux send-keys sequence. A single block reads the HMAC secret, prepends the
`X-BST-Sig` header if the secret is available, and falls through to the existing
dispatch sequence unchanged.

**Key loading:** `BST_OPERATOR_KEY` env var holds the path to a file containing
raw HMAC secret bytes (any length). Distinct from `BST_OPERATOR_KEY_PATH` (the
Ed25519 PEM path). The loader is injectable via
`TmuxDispatcher(hmac_secret_loader=...)` for tests — mirrors the `signer`
injection pattern.

**Graceful degradation:** if `BST_OPERATOR_KEY` is absent or the file is
unreadable, `_load_hmac_secret()` returns `None`, a WARNING is logged, and
dispatch proceeds without the header. Dispatch is never blocked.

**Signed bytes:** `canonical_bytes(unsigned)` — the same five-field payload
(issue, agent, steps, ts, nonce; sig excluded) as the Ed25519 layer. Both
algorithms authenticate the same payload bytes independently.

**`X-BST-Sig` format:** the first line of the dispatched body, before the
`MAW-SIGNED` envelope:

```
X-BST-Sig: <64-char lowercase hex>
--- MAW-SIGNED ---
...
```

**Receiving-agent verification (v3 scope):** automated Step-0 verification of
`X-BST-Sig` by the receiving agent is deferred until per-role identities are
fully hardened. The header is an audit trail in v2; manual verification is
possible using `verify_dispatch(env, secret)` from `signing.py`.

## Consequences

### Positive

- Pure stdlib — zero new dependencies added to `pyproject.toml`.
- `signing.py` is pure (no IO, no clock, no network) — easy to test
  deterministically.
- `verify_dispatch` is fail-closed (same invariant as `verify_mission`).
- Both signing primitives share `canonical_bytes` — the signed payload is
  byte-identical regardless of algorithm, preventing divergence.

### Negative / risks

- Symmetric means the verifier holds the signing key — a compromised agent
  could forge missions. Only use HMAC-SHA256 where the threat model accepts
  this (e.g., single-operator CI, sandboxed testing). Production multi-agent
  dispatch should use Ed25519.
- Secret management (provisioning the shared secret securely) is the caller's
  responsibility; `signing.py` does not handle it.

### Not changed

- `mission.py` (Ed25519) is unchanged.
- The primary dispatch path in `orchestrator.py` continues to use Ed25519.
- No new runtime dependencies.
