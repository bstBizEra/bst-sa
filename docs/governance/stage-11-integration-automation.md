# Stage 11 — Integration & Automation (bstSA)

> **Status: RECORD-AND-DEFER — Integration/Automation Already Exists and Runs; App Connectors
> Deferred.** Decision: `DEC-STAGE-011`. Follows Stage 1 (`DEC-STAGE-001`) … Stage 10
> (`DEC-STAGE-010`). Maps to DEV Glossary **Stage 14 — Integration & External Systems** + **Stage
> 13-C — Agent Tools** (Tool Calling / MCP / Agent Workflow / Trigger / Action / Automation
> Workflow). The headline finding: **bstSA's integration & automation already exist.** It is
> **GitHub-native** (`gh`/`git` via per-role GitHub App identities + the broker), the **L0
> `sink_server` hash-chain** (audit + evidence automation), the **token-refresh cron** (OS-1), the
> **`drive()` orchestrator + `bst-maw-drive`** (the trigger → route → action automation engine,
> human-gated), the **MAW mailbox** (agent comms over GitHub comments), and the **+1 / merge gates**
> as approval-control. This records the integration/automation **standard** (connector / webhook /
> notification / retry / rollback method for *if/when* an app is built, and as the portable kit) and
> **maps bstSA's real integration/automation**. It deliberately does **not** build integration
> tables, a webhook receiver, a notification system, MCP execution, or external connectors
> (Drive / Slack / Telegram / Figma) — there is **no app** to integrate (`DEC-STAGE-002` /
> `DEC-STAGE-009`).

## 1. Definition

> Stage 14 / Integration & Automation fixes **how the system talks to other systems and what runs
> without a human** — connectors / third-party & partner APIs / SDKs / OAuth, **webhooks** and
> **external callbacks**, **data sync**, plus the automation primitives (**trigger → action**,
> **workflow**, **retry**, **rollback**, notifications) — *if and when* the system has external
> systems to reach. For a web app it produces an integration layer + a webhook receiver + a
> notification/automation engine; for a system whose integration/automation **already runs** it
> **records the method** and **maps the live engine**, adding connectors only on a real, gated need.

## 2. bstSA reconciliation — integration is **GitHub-native**, automation is the **human-gated `drive()` engine** (the value-add)

bstSA is **not** pre-integration; it already integrates with one external system (**GitHub**) and
already runs an **automation engine** (the fenced loop) — both with identity and a human gate. Don't
bolt a webhook receiver + connector tables onto a system whose only integration target is GitHub and
whose automation is deliberately human-gated.

| Stage-14 / Stage-13-C concept | bstSA's existing realization |
|---|---|
| **Integration** (external system) | **GitHub-native** — `gh` / `git` over **per-role GitHub App identities** (`bst-sa-archi`/`engin`/`rev`) + the **broker** token; GitHub is the one external system, reached with each identity's own scopes (`DEC-STAGE-008`) |
| **Automation engine** (trigger → route → action) | **`drive()` / `orchestrator` + `bst-maw-drive`** — reads loop state, **routes** to the next seat (ARCHI → ENGIN → REV), **acts** (dispatch) — a real **Automation Workflow**, **human-gated** at +1/merge |
| **Trigger / Action** | a GitHub **issue/PR state** (the trigger) → `build_state` → `next_action` (the action) — the loop's trigger→action pair |
| **Agent comms / message bus** | the **MAW mailbox** (`maw/mailbox`) — agent-to-agent messages over **GitHub comments** (`MAW-MSG`), **coordination only — carries NO authority**, never bypasses a human gate |
| **Audit / evidence automation** | the **L0 `sink_server` HMAC hash-chain** — append-only, **fsync-durable** evidence written by every gate (the automated, tamper-evident evidence trail) |
| **Scheduled job / cron** | the **token-refresh cron** (OS-1, `refresh-role-tokens.sh` + `install-role-token-cron.sh`) — re-mints the App/broker tokens on a schedule (a deliberate **human re-authorization checkpoint**, not unattended privilege) |
| **Retry / rollback** | the **L0 lease/halt** (`l0/lease`, `l0/halt`) single-flight + fail-closed posture; **git revert / PR-close** as the rollback path |
| **Approval-control on automation** | the **human +1 + merge gates** (`HUMAN_GATES`, #205 identity-gating) — automation **proposes**, a human **authorizes** |
| **MCP (tool integration)** | the `bst-memory` **MCP** server is the one machine-callable tool surface (`DEC-STAGE-006`) — schema-typed, fence-gated |

**So bstSA's "integration" is GitHub-native (gh/git over per-role App identities) and its
"automation" is the human-gated `drive()` engine + the audit hash-chain + the token cron.** A webhook
receiver, connector tables, a notification system, and external SaaS connectors are **not** created
for it.

## 3. The integration/automation standard (conventions for if/when an app is built — and the portable kit)

When a genuine app with external systems is triggered (in bstSA or a repo bstSA bootstraps), build
integration/automation to these conventions — until then they are a shelf standard, not a work item:

- **Connectors:** integrate via **versioned, documented APIs** (OpenAPI/SDK), **OAuth** or scoped
  **API keys** in a secret manager — never embedded; one adapter per external system, isolated behind
  an interface (don't leak a vendor SDK into the domain).
- **Webhooks / callbacks (HARD INVARIANT):** **verify the signature** on every inbound webhook;
  treat external callbacks as **untrusted input**; make handlers **idempotent** (an
  **idempotency key**, `DEC-STAGE-006`) — webhooks retry.
- **Automation (trigger → action):** an explicit **trigger → action** model; long-running work on a
  **queue + worker** (Glossary Stage 10); **human-in-the-loop** approval for anything money/writes or
  irreversible.
- **Retry / rollback:** bounded **retry with backoff**, a **dead-letter** path for poison messages, a
  **rollback plan** for every automated change; **fail-closed** on auth/verification failure.
- **Notifications:** a single notification path with templating + rate-limit; never a notification in
  a tight loop.
- **Data sync:** idempotent, **incremental** sync with a watermark; reconcile, don't duplicate;
  audit every sync.
- **Audit:** every integration call + automated action is **logged to a tamper-evident trail** (mirror
  the `sink_server` hash-chain).
- **Glossary vocabulary:** name work from the source (Integration / Third-Party API / Webhook /
  Callback URL / OAuth / Data Sync; Trigger / Action / Automation Workflow / MCP) — never invent
  vocabulary.

## 4. FUTURE / DEFERRED — app integrations & automation (standard only; NOT built)

There is **no app** to integrate. The deferred 12-module app's integration/automation is **NOT**
built here — `DEC-STAGE-002` deferred the app and `DEC-STAGE-009` reaffirmed it.

| Deferred surface | Status | Gated next step |
|---|---|---|
| `integration_*` tables / an integration registry | **FUTURE** (no app / no DB — `DEC-STAGE-005`) | arrives with a greenlit slice that needs it |
| A **webhook receiver** | **FUTURE** | only with a real inbound external event + a surface to receive it |
| A **notification system** | **FUTURE** | only with users to notify |
| **MCP execution** (beyond `bst-memory`) / tool-running engine | **FUTURE** | only on a proven agent-tool need, fence-gated |
| External **connectors** (Drive / Slack / Telegram / Figma / …) | **FUTURE** | one adapter, **only if greenlit**, behind a Stage-gated vertical-slice spike |

Building any of these now — or scaffolding `integration_*` tables "to be ready" — would manufacture
integration for a phantom app, contradict `DEC-STAGE-002/009`, and trip the Lean Gate. The trigger is
a **real external system to reach + an operator greenlight**, not stage sequence.

## 5. The Stage-11 gate (when a NEW integration / automation is built)

Before integration/automation work proceeds: a **real external system / event** (not speculative) ·
connector behind an **interface** with secrets in a **manager** · inbound webhooks **signature-
verified + idempotent** · automation is **trigger → action** with **bounded retry + a rollback path**
· anything irreversible is **human-gated** · every call **audited** · **Lean** (no webhook receiver /
notification engine without a real event/user) · evidence is the **CI run + REV verdict + `rrr` + the
sink trail** · ARCHI-reviewed · human **+1**. This *is* the existing Loop — Stage 11 just names the
integration/automation bar. **For the deferred app:** connectors arrive only with an operator-greenlit,
Stage-gated slice.

## 6. Stage 11 must NOT do

- ❌ **Build `integration_*` tables, a webhook receiver, a notification system, MCP execution, or
  external connectors** (Drive / Slack / Telegram / Figma) for the deferred 12-module app (no app
  exists; contradicts `DEC-STAGE-002` / `DEC-STAGE-009`).
- ❌ **Scaffold an integration registry / connector tables** ahead of a real external system.
- ❌ Add an **unattended** automation that takes an irreversible/money action **without a human gate**
  (the loop is human-gated by design — #205 + +1/merge).
- ❌ Turn the **MAW mailbox into a trust/authority channel** (it is coordination-only — carries no
  authority).
- ❌ Add a connector with an **embedded secret**, an **unverified webhook**, or **no retry/rollback**.

## 7. Folder reconciliation (reuse bstSA homes; do not fork)

Reject the template's `docs/11_integration_automation/` numbered tree and any top-level `evidence/`
(fork / L0 `sink_server` collision; integration/automation evidence is the **sink hash-chain + CI
runs + REV verdicts + `rrr`**). This Stage-11 standard lives here; integration-architecture decisions
stay `DEC-STAGE` / ADR-native (`docs/adr/`); the decision is
`docs/governance/decisions/DEC-STAGE-011-integration-automation.md`. **No `v0.11.0` tag** — bstSA is
at v0.35.0; a fresh-repo artifact would mislead. **NO-BUMP docs.**

## 8. Status & next

- **Stage 11: RECORD-AND-DEFER — integration/automation already exists and runs.** Integration is
  **GitHub-native** (`gh`/`git` over per-role App identities + broker); automation is the
  **human-gated `drive()` engine + `bst-maw-drive`** (trigger → route → action), with the **MAW
  mailbox** (GitHub-comment agent comms, no authority), the **L0 `sink_server` hash-chain** (evidence
  automation), the **token-refresh cron** (OS-1), and **L0 lease/halt** for single-flight/retry/
  rollback; the connector / webhook / notification / retry / rollback **method is recorded** as the
  portable kit; `integration_*` tables, a webhook receiver, a notification system, MCP execution, and
  external connectors (Drive / Slack / Telegram / Figma) stay **FUTURE** (no app; `DEC-STAGE-002` /
  `DEC-STAGE-009`).
- **Next:** the remaining DEV-Glossary lifecycle stages as their own `DEC-STAGE` records — e.g.
  **DevOps / CI-CD** (Glossary Stage 8) and **Operations / Monitoring** (Stage 10). bstSA already
  runs the relevant controls (**`ci.yml` + `release.yml`**; the **token/manifest cron**; the **L0
  sink** audit); those stages should **formalize that bar, not invent new machinery**.
