# DEC-STAGE-008 — Stage 8 Authentication & Permission

- **Date:** 2026-06-24
- **Status:** Accepted (operator-directed)
- **Responsible agent:** ARCHI
- **Follows:** `DEC-STAGE-007` (UI/UX & Frontend) … `DEC-STAGE-001` (Foundation Ready)

## Decision

Record the **Stage 8 authentication & permission standard** at
`docs/governance/stage-8-auth-permission.md`: the definition, the honest finding that **bstSA has no
app-user authentication (no JWT login, no user RBAC)**, a **map of bstSA's real auth model**, and the
**auth/RBAC/permission conventions** to apply *if/when* an app with users is built (and as the
portable kit for new repos).

bstSA's real model, mapped: **identity** = per-role **GitHub App identities** (`bst-sa-archi` /
`engin` / `rev` + the agent broker) over the **OS-user fence**; **authorization** = the **L0 fence**
(Ed25519-signed manifests granting per-agent `file_write` paths + `bash_exec` prefixes, deny-by-
default, **fail-closed**); **approval** = the **human +1 and merge gates** + **identity-gated
`build_state`** (#205 — **no self-approval**); **audit** = the **L0 `sink_server` HMAC-SHA256
hash-chain + `rrr` + git history**.

**Deliberately do NOT design the JWT/refresh-token system, a 12-role human RBAC matrix, or a
per-module permission matrix** for the **deferred 12-module app** — `DEC-STAGE-002` deferred that
app, so building its auth here would contradict that decision. **User-RBAC, SSO, MFA/2FA, and the
bstAH / MCP / Skills permission models** are classified **FUTURE** — standard + readiness hooks only.

## Reason

DEV Glossary **Stage 6 (Authentication, Authorization & Security)** assumes **users** to
authenticate and a programmatic surface to protect. bstSA has neither a user population nor an app
backend (`DEC-STAGE-006`): its actors are **agents + one operator**, its identity is **per-role
GitHub App bots**, its authorization is the **L0 capability fence** (the real permission engine —
signed manifests, least-privilege path/prefix grants, fail-closed), its approval is the **human +1 /
merge gates with #205 identity-gating** (a forged marker by the wrong actor does not count; the ENGIN
that opens a PR cannot approve it), and its audit is the **tamper-evident sink hash-chain + `rrr` +
git**. Designing a JWT/refresh-token flow, a human RBAC matrix, and per-module permissions for the
deferred 12-module app would manufacture auth for users who do not exist **and** directly contradict
`DEC-STAGE-002` — the over-engineering the Lean Gate (#253) and the Stage-Gate (#263) exist to
prevent. Stage 8's intent (a **regulation-level, blocking** security stage) is met by **mapping the
real auth model** and **recording the user-auth conventions as a shelf standard** (real authn — no
homegrown crypto; RBAC least-privilege deny-by-default; short-TTL access + refresh/revocation;
secrets in a manager; tamper-evident audit; PII handling; MFA/SSO/Zero-Trust where warranted). The
future auth surfaces have readiness hooks today (the agent seat→role pattern, the L0 fence as the
existing gate, the API edge for authz) but stay **trigger-gated** to the `DEC-STAGE-002` app + a real
user population.

## Scope

The Stage-8 auth/permission *standard + recorded baseline* for bstSA, and the auth standard for new
repos bstSA bootstraps (the portable kit — `regulation.md` §10): map the real identity / authz /
approval / audit model; build a user-auth system only when real app users + a surface to protect
actually exist.

## Included

- `docs/governance/stage-8-auth-permission.md` (definition + the real-auth map + the
  auth/RBAC/permission conventions + the FUTURE classification with readiness hooks + the gate +
  must-not-do + folder reconciliation).
- `docs/governance/README.md` updated (navigation only — mark Stage 7 recorded, add Stage 8, add
  `DEC-STAGE-007`/`-008`).
- This decision record. Status: **Auth Mapped + RBAC/Permission Standard Recorded (no app-user
  auth)**.

## Excluded (deferred / rejected)

- A **JWT/refresh-token system**, login flow, or **session middleware** for the deferred 12-module
  app (contradicts `DEC-STAGE-002`).
- A **12-role human RBAC matrix** or a **per-module permission matrix** for that app.
- **SSO / MFA / 2FA / OTP** integration with no user population.
- Any change that **weakens or bypasses the L0 fence / #205 identity-gating** (the fence is the
  authorization model).
- Building the **bstAH / MCP / Skills permission models** (FUTURE — standard + hooks only; trigger-
  gated to `DEC-STAGE-002`).
- The template's `docs/08_auth_permission/` numbered tree and top-level `evidence/` (fork / L0
  `sink_server` collision) — reuse `docs/governance/` + `docs/adr/`.
- A `v0.8.0` auth-baseline tag (bstSA is v0.35.0; a fresh-repo artifact that would mislead).

## Impact

Stage 8 has an honest, recorded auth model — GitHub-App identity + the L0 capability fence + the
human +1/merge gates (with #205 no-self-approval) + the sink hash-chain audit — plus a reusable
user-auth standard on the shelf, without manufacturing auth the project does not need or
contradicting the Stage-2 app deferral. The no-self-approval property is **already enforced** (#205 +
the `await_approval`/`await_merge` gates), not a future promise. The future auth surfaces are named
with their hooks, defending against a speculative build of JWT/RBAC/SSO machinery. NO-BUMP docs; zero
code.

## Risks

Reading this as "bstSA has no auth/security" (mitigated: §2 maps identity + the L0 fence + the human
gates + the audit chain as the real, enforced model); reading the standard as a build mandate
(mitigated: §3/§4 + this record state shelf-standard + hooks-only, trigger-gated); reading
no-self-approval as aspirational (mitigated: cited to #205 + `HUMAN_GATES` + `OPERATOR_LOGIN` /
`ROLE_BOTS`, live-verified); doc bloat (mitigated: one consolidated doc + a navigation-only index
line, references `DEC-STAGE-002/004/006`, #205, the L0 `shim`/`sink_server` rather than restating
them).

## Provenance

Operator-directed Stage-8: "bstSA has NO app-user auth (no JWT login, no user RBAC). Real model =
per-role GitHub App identities for identity; the L0 fence (signed manifests granting per-agent
`file_write` paths + `bash_exec` prefixes, fail-closed) for authorization; the human +1 and merge
gates + identity-gated `build_state` (#205, no self-approval) for approval; and the L0 `sink_server`
hash-chain + `rrr` + git history for audit. Record the auth/RBAC standard + map the real auth; do not
design the JWT/refresh-token system, the human RBAC matrix, or the per-module permission matrix for
the deferred app; classify user-RBAC, SSO, MFA, and bstAH/MCP/Skills permission models as future;
cite that no-self-approval already exists (#205 + +1/merge gates)." Derived from the DEV Glossary
**Stage 6** vocabulary (`glossary-source-v1.0.md`) + the existing bstSA L0/maw surfaces + the
established `DEC-STAGE` pattern, 2026-06-24. Builds on `DEC-STAGE-007`…`DEC-STAGE-001` and
`DEC-DEV-GLOSSARY-001`.
