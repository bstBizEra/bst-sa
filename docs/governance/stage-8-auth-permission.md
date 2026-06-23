# Stage 8 — Authentication & Permission (bstSA)

> **Status: Auth Mapped + RBAC/Permission Standard Recorded (no app-user auth).** Decision:
> `DEC-STAGE-008`. Follows Stage 1 (`DEC-STAGE-001`) … Stage 7 (`DEC-STAGE-007`). Maps to DEV
> Glossary **Stage 6 — Authentication, Authorization & Security**. The headline finding: **bstSA has
> no app-user authentication — no JWT login, no user RBAC.** Its real model is **per-role GitHub App
> identities** (`bst-sa-archi`/`engin`/`rev` + the agent broker) for **identity**; the **L0 fence**
> (Ed25519-signed manifests granting per-agent `file_write` paths + `bash_exec` prefixes,
> fail-closed) for **authorization**; the **human +1 and merge gates + identity-gated `build_state`**
> (#205, no self-approval) for **approval**; and the **L0 `sink_server` HMAC hash-chain + `rrr` +
> git history** for **audit**. This records the auth/RBAC **standard** (JWT/roles/permissions for
> *if/when* the app is built, and as the portable kit) and **maps bstSA's real auth**. It
> deliberately does **not** design the JWT/refresh-token system, a human RBAC matrix, or a per-module
> permission matrix — that is the **deferred 12-module app** (`DEC-STAGE-002`), and building it here
> would contradict that decision and trip the Lean Gate.

## 1. Definition

> Stage 6 / Security fixes **who you are** (authentication), **what you may do** (authorization), and
> **the proof you did it** (audit) — identity, least-privilege permissions, and a tamper-evident
> trail — *if and when* the system has users and a surface to protect. For a web app it produces a
> login/token (JWT) flow + an **RBAC** matrix + audit logging; for a single-author CLI/agent system
> it records the **actual** identity / authz / approval / audit model and keeps the user-RBAC
> conventions on the shelf. This is a **regulation-level, blocking** stage (readiness checklist
> §D: *authn/authz, least-privilege, secret handling, audit trail*).

## 2. bstSA reconciliation — auth is **GitHub-App identity + the L0 fence + human gates + a hash-chain**, not app login (the value-add)

bstSA *has* authentication, authorization, approval, and audit — but for **agents and an operator**,
not app end-users. Don't bolt a JWT login + user RBAC onto a single-author CLI/agent system that has
no app users and no app backend (`DEC-STAGE-006`) to protect.

| Stage-6 / Security concept | bstSA's existing realization |
|---|---|
| **Authentication** (who) | **per-role GitHub App identities** — `bst-sa-archi` / `bst-sa-engin` / `bst-sa-rev` bots + the agent **broker token**; plus the **OS-user fence** (Claude runs as `bst-agent`; tmux/keys owned by `vily`) |
| **Authorization** (what) | the **L0 fence** — **Ed25519-signed** mission manifests granting **per-agent `file_write` paths + `bash_exec` prefixes**; **deny-by-default**, **fail-closed** (`HALT_HARD`/`DENY`, never fail-open) — the real "permission engine" |
| **Role / RBAC** | the **seat→role map** (`_ROLE_OF`: 1=ARCHI, 2=ENGIN, 3=REV) — roles are **agent seats**, not human user roles; each role's authority is **identity-gated** (`ROLE_BOTS`) |
| **Permission / Least Privilege** | manifest **capabilities** *are* the permission grants — narrow path/prefix allowlists scoped per agent (e.g. `file_write: /opt/bst-sa/agents/<n>/*`); Least Privilege is **already enforced**, not aspirational |
| **Approval / no self-approval** | **human +1** (`OPERATOR_LOGIN = BizEraERP`) + **merge gates** (`HUMAN_GATES = {await_approval, await_merge}`) + **identity-gated `build_state`** (#205): a forged marker by the wrong actor **does not count**, and the ENGIN that opens a PR is **structurally unable to approve it** (engineer has no authority marker) |
| **Access / Refresh / Session Token** | **short-lived GitHub App installation tokens** (`ghs_`, hourly **refresh cron**) — **no JWT**, no user sessions, no login screen |
| **Audit Trail** | the **L0 `sink_server` HMAC-SHA256 hash-chain** (`entry_hmac = HMAC(secret, prev_hmac‖entry)`, tamper-evident) + **`rrr`** stage notes + **git history** (co-authored commits + PR trail) |
| **Secret handling** | `broker-token` **fail-closed** resolver; tokens `640 vily:bst-agent`, **never logged**; manifests **signed + pubkey-verified** before any grant |
| **Zero Trust** | **every** agent tool-call is re-checked at the L0 gate (no implicit trust between calls); identity is **re-verified per authority signal** (#205) |

**So bstSA's "auth" is GitHub-App identity + the L0 capability fence + the human +1/merge gates + the
audit hash-chain.** A JWT login flow, a user RBAC matrix, sessions, SSO, and MFA are **not** created
for it.

## 3. The auth / RBAC / permission standard (conventions for if/when an app is built — and the portable kit)

When a genuine app with **users** is triggered (in bstSA or a repo bstSA bootstraps), build auth to
these conventions — until then they are a shelf standard, not a work item:

- **Authentication:** a real authn mechanism (OIDC/OAuth or a managed identity provider) — **never
  homegrown crypto**; **hash + salt** any stored secret; no passwords/secrets in code.
- **Authorization (HARD INVARIANT):** **RBAC** (roles → permissions), **least-privilege** and
  **deny-by-default**; enforce permission checks **at the API edge** (`DEC-STAGE-006`) — never trust
  the client; keep authz out of the domain modules (`DEC-STAGE-004` seams).
- **Tokens / session:** signed, **short-TTL access tokens** (JWT acceptable), **rotating refresh
  tokens**, an explicit **revocation** path; no long-lived bearer secrets.
- **Audit:** a **tamper-evident audit trail** (who / what / when), access + activity logs, a
  **retention** policy; **PII** minimized and **masked** where shown.
- **Secret handling:** secrets in a **manager** (not the repo), **rotated**, **least-privilege
  scopes**.
- **MFA / SSO / Zero-Trust:** support **MFA/2FA/SSO** where the user population warrants; assume a
  **Zero-Trust** posture (re-verify, don't implicitly trust).
- **Vocabulary + gate:** use the Glossary **Stage 6** terms; satisfy the readiness checklist's
  **Stage-6 blocking row** (*authn/authz, least-privilege, secret handling, audit trail*).

## 4. FUTURE (standard + readiness hooks only — defined, not built)

These are **future** auth surfaces. Record the standard and note the existing hook; **do not build**
the auth engine now (Lean Gate; tied to the `DEC-STAGE-002` app deferral):

| Future surface | Existing readiness hook | NOT built |
|---|---|---|
| **User RBAC matrix / human roles** | `DEC-STAGE-002` deferred app; the agent seat→role pattern | the **human RBAC + per-module permission matrix** |
| **JWT login + refresh-token system** | `DEC-STAGE-006` API standard (edge for authz) | the **auth service / login flow / session middleware** |
| **SSO / MFA / 2FA / OTP** | — (no user population yet) | identity-provider integration |
| **bstAH / MCP / Skills permission models** | `bst-memory` MCP + `.claude/` skills + the **L0 fence** as the existing gate | per-surface permission engines |

All stay behind the `DEC-STAGE-002` app trigger + a **real user population**. Standing any up now is
premature later-stage over-engineering.

## 5. The Stage-8 gate (when a real auth surface is being built)

Before an auth surface proceeds: the **surface actually has users to authenticate** (not the
operator-on-CLI) · an **authn mechanism chosen** (no homegrown crypto) · **RBAC least-privilege,
deny-by-default** · tokens **short-TTL + refresh/revocation** · **secrets in a manager** · **audit
trail tamper-evident** · **PII** handled · over-engineering checked (REV) · ARCHI-reviewed · human
**+1**. This *is* the existing Loop **plus** the regulation-level Stage-6 **blocking** row — Stage 8
just names the auth-quality bar.

## 6. Stage 8 must NOT do

- ❌ **Design the JWT/refresh-token system, login flow, or session middleware** for the deferred
  12-module app (contradicts `DEC-STAGE-002`; auth for users who don't exist).
- ❌ Build the **12-role human RBAC matrix** or a **per-module permission matrix** for that app.
- ❌ Add **SSO / MFA / OTP** integration with no user population.
- ❌ **Weaken or bypass the L0 fence / #205 identity-gating** to shortcut auth (the fence *is* the
  authorization model — nothing routes around it).
- ❌ Leak **auth concerns into the domain modules**, or replace the working agent-identity model with
  a heavier one that has no users.

## 7. Folder reconciliation (reuse bstSA homes; do not fork)

Reject the template's `docs/08_auth_permission/` numbered tree and any top-level `evidence/` (fork /
L0 `sink_server` collision). This Stage-8 standard lives here; security/identity **architecture**
decisions stay ADR-native (`docs/adr/`, `DEC-STAGE-004`); the decision is
`docs/governance/decisions/DEC-STAGE-008-auth-permission.md` (the bstSA `DEC-STAGE` series). **No
`v0.8.0` tag** — bstSA is at v0.35.0; a fresh-repo artifact would mislead. **NO-BUMP docs.**

## 8. Status & next

- **Stage 8: Auth Mapped + RBAC/Permission Standard Recorded (no app-user auth).** Identity = the
  **per-role GitHub App bots + OS-user fence**; authorization = the **L0 capability fence**
  (signed manifests, least-privilege, fail-closed); approval = the **human +1 / merge gates + #205
  identity-gating** (no self-approval); audit = the **`sink_server` HMAC hash-chain + `rrr` + git
  history**. User-RBAC / JWT / SSO / MFA and the bstAH / MCP / Skills permission models are
  **future** (standard + hooks only).
- **Next:** the remaining DEV-Glossary lifecycle stages as their own `DEC-STAGE` records — e.g.
  **DevOps / CI-CD** (Glossary Stage 8), **Testing & QA** (Stage 9), **Operations** (Stage 10).
  bstSA already runs the relevant controls (**CI + pytest + scope guards + the REV seat**; the
  **token/manifest refresh cron**; the **L0 sink** for ops audit); those stages should **formalize
  that bar, not invent new machinery**.
