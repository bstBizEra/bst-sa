# Stage 13 — Production Launch (bstSA)

> **Status: RECORD-AND-DEFER — bstSA is Effectively Already in Production; Hosted-App Launch Deferred / N-A.**
> Decision: `DEC-STAGE-013`. Follows Stage 1 (`DEC-STAGE-001`) … Stage 12 (`DEC-STAGE-012`). Draws on
> DEV Glossary **Stage 8 (Deploy / Blue-Green / Canary / Hotfix / Rollback Plan)** + **Stage 10
> (Operations, Monitoring & Maintenance)** + **Stage 1 (Production Environment / Pre-Production)**.
> The headline finding: **bstSA is effectively already in production — the live fenced operation.**
> The 3-agent loop runs under **`BST_L0_ENFORCE=1`** with **signed manifests** (valid TTL),
> **self-refreshing tokens** (broker + cron), the **`sink_server` hash-chain** recording **live
> audit**, the **shipped fenced pilots** (PR #134 / #130), and **v0.35.0** published via `release.yml`
> + a GitHub Release. **Go-live approval = the human +1 / merge gates**; **cutover / rollback = git
> revert + re-tag**; **smoke test = CI + the loop running green**; **stabilization watch = the
> `RuntimeMonitor` + the loop's re-poll / REV review**. This records the production-launch **standard**
> (the go-live / cutover / smoke / rollback / comms / stabilization method for *if/when* a hosted app
> launches, and as the portable kit) and **maps bstSA's real production**. It deliberately does
> **not** build a DNS/SSL/reverse-proxy cutover, a production DB migration execution (**no database**
> — `DEC-STAGE-005`), a hosted-app deployment, or a launch-runbook for infra that **does not exist**
> (the 12-module app is deferred — `DEC-STAGE-002` / `DEC-STAGE-009`).

## 1. Definition

> Stage 13 / Production Launch is the **go-live moment**: cutting a verified release over to the
> **production environment**, running **smoke** checks, holding a **rollback** ready, sending
> **launch comms**, and **watching stabilization** (incidents / monitoring) through the early window —
> *if and when* the system is **hosted** for users. For a hosted web app it produces a cutover +
> launch runbook; for a system whose **operation is already live and fenced** it **records the
> launch method** and **maps the running production**, marking hosted-cutover infra **N-A until a
> hosted app exists**.

## 2. bstSA reconciliation — production is the **live fenced operation**, launch is the **enforced loop + a tag release** (the value-add)

bstSA is **not** pre-launch; it is **running in production now** — but its "production" is a **live
fenced agent operation + a published CLI**, not a hosted web service. Don't bolt a DNS/SSL cutover and
a server launch-runbook onto a system whose production is an enforced loop and a release artifact.

| Stage-13 / Launch concept | bstSA's existing realization |
|---|---|
| **Production environment** | the **live fenced operation** — the 3-agent loop running under **`BST_L0_ENFORCE=1`** (the L0 gate enforcing every tool-call), the production posture today |
| **Go-live readiness** | **signed manifests** with a **valid TTL** + **self-refreshing tokens** (the broker + the refresh cron) — production credentials/authorization are live and renewed |
| **The launched release** | **v0.35.0** published via **`release.yml`** → a private **GitHub Release** of the wheel (`DEC-STAGE-012`) — the shipped production artifact |
| **Shipped to real use** | the **fenced pilots** (PR #134 / #130) — real fenced runs in production, not a demo |
| **Go-live approval** | the **human +1 + merge gates** (`HUMAN_GATES`, #205 identity-gating) — a human authorizes go-live; automation never self-launches |
| **Cutover** | **merge → tag `vX.Y.Z` → `release.yml`** publishes — the cutover is a tag, not a server swap |
| **Rollback** | **git revert + re-tag** (and `release.yml` `workflow_dispatch` re-release of a prior tag) — no blue-green/canary needed for a packaged artifact |
| **Smoke test** | **CI green** (`ci.yml`: ruff + ruff-format + mypy + pytest) **+ the loop running green** + `bst-coffee --help` / a sample run on the installed wheel |
| **Stabilization watch / monitoring** | the **L0 `RuntimeMonitor`** (G6.B, #51) — revoke / cluster-halt polling, **sink-health** probe, **manifest-expiry early-warning**, lease reaping — **plus** the loop's **re-poll each cycle** + the **REV** review (the second look) |
| **Live audit / incident trail** | the **`sink_server` HMAC hash-chain** (append-only, fsync-durable) recording **live audit** + GitHub **issues** for incidents + **`rrr`** postmortem notes |
| **Launch comms** | the **PR / Release notes** + the **MAW mailbox** (coordination-only) — the launch is communicated in-band on GitHub |

**So bstSA's "production launch" is the enforced fenced loop + a tag-driven private Release, approved
by a human +1, watched by the `RuntimeMonitor` + REV, audited by the sink hash-chain.** A DNS/SSL
cutover, a production DB migration run, a hosted deploy, and a server launch-runbook are **not**
created for it.

## 3. The production-launch standard (conventions for if/when a hosted app launches — and the portable kit)

When a genuine **hosted** app launches (in bstSA or a repo bstSA bootstraps), run go-live to these
conventions — until then they are a shelf standard, not a work item:

- **Pre-launch gate:** a release that **passed CI + staging UAT**; a **go/no-go** decision with a
  named **approver**; **rollback rehearsed**; on-call + comms ready.
- **Cutover:** a planned **cutover window**; **DNS/SSL/reverse-proxy** flip (or **blue-green / canary**
  for zero-downtime); **production migrations** run **forward-only with a tested rollback**
  (`DEC-STAGE-005`); feature-flag the risky paths.
- **Smoke (HARD INVARIANT):** an immediate **post-launch smoke** suite on production (health, a key
  user flow, auth) **before** announcing GA; a **hotfix** path on standby.
- **Stabilization watch:** **monitor logs / metrics / alerts** through the early window; an **incident
  → rollback / hotfix** trigger; a **postmortem / root-cause** for anything that fires; track
  **uptime / error-rate** against the SLO.
- **Comms:** **launch notice + release notes** to stakeholders; a status channel; a known
  **rollback-announced** path.
- **Safety:** least-privilege launch creds; private-by-default; nothing bypasses the auth/audit gates
  at go-live.
- **Glossary vocabulary:** name work from the source (Production Environment / Deploy / Blue-Green /
  Canary / Hotfix / Rollback Plan / Monitoring / Alert / Incident / Uptime / Runbook) — never invent
  vocabulary.

## 4. FUTURE / N-A — hosted-app production launch (standard only; NOT built)

There is **no hosted app and no database**. The deferred 12-module app's launch is **NOT** executed
here — `DEC-STAGE-002` deferred the app, `DEC-STAGE-009` reaffirmed it, and `DEC-STAGE-005`
established there is no database.

| Deferred / N-A surface | Status | Why not now |
|---|---|---|
| A **DNS / SSL / reverse-proxy cutover** | **FUTURE** | no hosted domain/server to cut over |
| A **production DB migration execution** | **N-A** | **no database** (`DEC-STAGE-005`) — nothing to migrate |
| A **hosted-app deployment / go-live** | **FUTURE** | no hosted app exists to launch |
| A **server launch-runbook** | **FUTURE** | a runbook for infra that does not exist would mislead |

Executing any of these now — or writing a launch runbook "to be ready" — would manufacture a launch
for a phantom hosted app, contradict `DEC-STAGE-002/009`, and trip the Lean Gate. The trigger is a
**real hosted app + an operator go/no-go**, not stage sequence. Such a launch arrives **with** an
operator-greenlit, Stage-gated vertical slice.

## 5. The Stage-13 gate (when a NEW production launch is run)

Before a launch proceeds: it launches a **real hosted surface** (not speculative) · the release
**passed CI + (staging) UAT** · a named **approver** gave **go** (human +1) · **rollback rehearsed**
(and a **migration + rollback** if there is a schema) · a **post-launch smoke** runs on production ·
**monitoring + incident** path live (the `RuntimeMonitor` analog) · **launch comms** sent · **Lean**
(no DNS/SSL/runbook without a hosted surface) · evidence is the **release run + the sink trail + REV
verdict + `rrr`** · ARCHI-reviewed · human **+1**. This *is* the existing Loop — Stage 13 just names
the go-live bar.

## 6. Stage 13 must NOT do

- ❌ **REJECT a `v0.13.0` (production-launch) tag** — **bstSA is at v0.35.0**; a `v0.13.0` tag is a
  fresh-repo artifact that would **regress / mislead** the version line. **NO-BUMP; no tag.**
- ❌ Build a **DNS / SSL / reverse-proxy cutover** for a hosted surface that does not exist.
- ❌ Execute a **production DB migration** — **there is no database** (`DEC-STAGE-005`).
- ❌ Perform a **hosted-app deployment / go-live** or write a **server launch-runbook** for the
  deferred 12-module app (contradicts `DEC-STAGE-002` / `DEC-STAGE-009`).
- ❌ Add a launch step that **bypasses the +1 / merge gates or the L0 audit** at go-live.

## 7. Folder reconciliation (reuse bstSA homes; do not fork)

Reject the template's `docs/13_production_launch/` numbered tree and any top-level `evidence/` /
`evidence/releases/` tree (fork / L0 `sink_server` collision; launch evidence is the **GitHub Releases
+ the sink hash-chain + the CI/release runs + `rrr`**). This Stage-13 standard lives here;
launch/operations decisions stay `DEC-STAGE` / ADR-native (`docs/adr/`); the decision is
`docs/governance/decisions/DEC-STAGE-013-production-launch.md`. **No `v0.13.0` tag** (see §6) — bstSA
is at v0.35.0. **NO-BUMP docs.**

## 8. Status & next

- **Stage 13: RECORD-AND-DEFER — bstSA is effectively already in production.** The **live fenced
  operation** (the 3-agent loop under **`BST_L0_ENFORCE=1`**, signed manifests with valid TTL,
  self-refreshing tokens, the **`sink_server` hash-chain** live audit, the fenced pilots PR #134/#130,
  **v0.35.0** released) **is** bstSA's production; go-live approval is the **human +1 / merge gates**,
  cutover/rollback is **git revert + re-tag**, smoke is **CI + the loop green**, and stabilization is
  the **`RuntimeMonitor` + the loop re-poll / REV**; the go-live / cutover / smoke / rollback / comms /
  stabilization **method is recorded** as the portable kit; the DNS/SSL/reverse-proxy cutover, hosted
  deployment, and server launch-runbook are **FUTURE**, and the production DB migration is **N-A** (no
  database). **A `v0.13.0` tag is explicitly rejected** (bstSA is v0.35.0).
- **Next:** the DEV-Glossary lifecycle is now mapped end-to-end (Foundation → Production). The
  remaining glossary stages are the **conditional** ones (SaaS / Multi-Tenant — Stage 11; Payment &
  Finance — Stage 12; AI / RAG / Agent — Stage 13; Integration — Stage 14, recorded as
  `DEC-STAGE-011`), invoked **only** if/when bstSA becomes that kind of system. Ongoing **Operations,
  Monitoring & Maintenance** (Glossary Stage 10) runs today via the `RuntimeMonitor`, the token/
  manifest cron, the sink audit, and the `status.py` board — **formalize that bar, don't invent new
  machinery**.
