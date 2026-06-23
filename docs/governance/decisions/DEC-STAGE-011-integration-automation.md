# DEC-STAGE-011 — Stage 11 Integration & Automation (record-and-defer)

- **Date:** 2026-06-24
- **Status:** Accepted (operator-directed)
- **Responsible agent:** ARCHI
- **Follows:** `DEC-STAGE-010` (Testing & QA) … `DEC-STAGE-001` (Foundation Ready)

## Decision

Record the **Stage 11 integration & automation standard** at
`docs/governance/stage-11-integration-automation.md` as **RECORD-AND-DEFER**: the definition, the
honest finding that **bstSA's integration & automation already exist and run**, a **map of the live
engine**, and the **connector / webhook / notification / retry / rollback conventions** to apply
*if/when* an app is built (and as the portable kit for new repos).

bstSA's real, running integration/automation, mapped: **GitHub-native integration** (`gh`/`git` over
per-role GitHub App identities + the broker); the **`drive()` orchestrator + `bst-maw-drive`** as the
**trigger → route → action** automation engine (human-gated); the **MAW mailbox** (agent comms over
GitHub comments, coordination-only — carries **no authority**); the **L0 `sink_server` HMAC
hash-chain** (append-only, fsync-durable audit/evidence automation); the **token-refresh cron**
(OS-1); the **L0 lease/halt** for single-flight / retry / rollback; and the **+1 / merge gates**
(`HUMAN_GATES`, #205) as approval-control over the automation.

**Deliberately do NOT build integration tables, a webhook receiver, a notification system, MCP
execution, or external connectors** (Drive / Slack / Telegram / Figma) — there is **no app** to
integrate (`DEC-STAGE-002` / `DEC-STAGE-009`). Those surfaces **and** the `integration_*` tables are
classified **FUTURE**.

## Reason

DEV Glossary **Stage 14 (Integration & External Systems)** + **Stage 13-C (Agent Tools: Tool Calling /
MCP / Agent Workflow / Trigger / Action / Automation Workflow)** frame this stage as connecting to
external systems and running work without a human. For bstSA both **already run**: integration is
GitHub-native over per-role App identities, and automation is the fenced `drive()` loop — a real
trigger → action engine, deliberately **human-gated** at +1/merge, with a tamper-evident sink trail,
a scheduled token cron, and lease/halt for single-flight and rollback. Building a webhook receiver,
`integration_*` tables, a notification system, MCP execution, or SaaS connectors (Drive/Slack/
Telegram/Figma) would manufacture integration for an app that does not exist, **directly contradict
`DEC-STAGE-002` / `DEC-STAGE-009`**, and trip the Lean Gate (#253) and the Stage-Gate (#263). Stage
11's intent is met by **mapping the live engine** and **recording the integration/automation method
as a shelf standard** (versioned connectors behind an interface; signature-verified, idempotent
webhooks; trigger → action with queue/worker; bounded retry + dead-letter + rollback; rate-limited
notifications; incremental data sync; audited calls). The deferred connectors keep their hook (a
future external system) but stay **trigger-gated**: one adapter arrives only with an operator-greenlit,
Stage-gated vertical slice — never an integration layer scaffolded ahead of need.

## Scope

The Stage-11 integration/automation *standard + recorded baseline* for bstSA, and the
integration/automation standard for new repos bstSA bootstraps (the portable kit — `regulation.md`
§10): map the live GitHub-native integration + the `drive()` automation engine; add a connector /
webhook / automation only on a real external system + a gated need; build the deferred app's
integrations only **with** a greenlit vertical-slice spike.

## Included

- `docs/governance/stage-11-integration-automation.md` (definition + the live-engine map: GitHub-
  native integration + the `drive()` automation engine + the MAW mailbox + the sink hash-chain + the
  token cron + lease/halt + the approval gates + the integration/automation conventions + the FUTURE
  classification + the gate + must-not-do + folder reconciliation).
- `docs/governance/README.md` updated (navigation only — Stages 1–11 recorded; add Stage 11 +
  `DEC-STAGE-011`).
- This decision record. Status: **RECORD-AND-DEFER — Integration/Automation Already Runs; App
  Connectors Deferred**.

## Excluded (deferred / rejected)

- **Integration tables (`integration_*`), a webhook receiver, a notification system, MCP execution,
  or external connectors** (Drive / Slack / Telegram / Figma) for the deferred 12-module app (no app
  exists; contradicts `DEC-STAGE-002` / `DEC-STAGE-009`).
- **Scaffolding an integration registry / connector tables** ahead of a real external system.
- Any **unattended automation** taking an irreversible/money action **without a human gate**.
- Turning the **MAW mailbox into a trust/authority channel** (coordination-only by design).
- The template's `docs/11_integration_automation/` numbered tree and top-level `evidence/` (fork / L0
  `sink_server` collision) — reuse `docs/governance/` + `docs/adr/`.
- A `v0.11.0` integration-baseline tag (bstSA is v0.35.0; a fresh-repo artifact that would mislead).

## Impact

Stage 11 has an honest, recorded integration/automation function — GitHub-native integration + the
human-gated `drive()` engine + the MAW mailbox + the sink hash-chain + the token cron + lease/halt +
the +1/merge gates — plus a reusable connector/automation standard on the shelf, without
manufacturing an integration layer the project does not need or contradicting the app deferral. The
"already runs" finding is **verifiable** (`maw/orchestrator` `drive()`; `bst-maw-drive`;
`maw/mailbox` over GitHub comments; `l0/sink_server`; `refresh-role-tokens.sh` + the cron installers;
`l0/lease` + `l0/halt`), not aspirational. The future connectors are named with their gated path,
defending against a speculative webhook/notification/connector build. NO-BUMP docs; zero code.

## Risks

Reading "record-and-defer" as "bstSA has no integration/automation" (mitigated: §2 maps the live,
human-gated engine with its modules); reading the standard as a build mandate for connectors
(mitigated: §4 + this record state FUTURE + reaffirm `DEC-STAGE-002/009`, slice-gated); scope creep
via "just scaffold `integration_*` tables" (mitigated: §6 must-not-do forbids it); mistaking the MAW
mailbox for an authority channel (mitigated: §2/§6 state coordination-only, no authority, bounded by
L0 + the human gates); doc bloat (mitigated: one consolidated doc + a navigation-only index line,
references the `maw`/`l0` modules, the cron, `DEC-STAGE-002/005/006/008/009` rather than restating
them).

## Provenance

Operator-directed Stage-11 (record-and-defer): "bstSA integration/automation ALREADY EXISTS —
GitHub-native (`gh`/`git` via per-role App identities + broker), the L0 `sink_server` hash-chain
(audit + evidence automation), the token-refresh cron (OS-1), the `drive()` orchestrator +
`bst-maw-drive` (the trigger → route → action automation engine, human-gated), the MAW mailbox (agent
comms over GH comments), and the +1/merge gates as approval-control. Record the integration/automation
standard (connector / webhook / notification / retry / rollback method, the portable kit) + map the
real integration/automation; do not build integration tables, a webhook receiver, a notification
system, MCP execution, or external connectors (Drive / Slack / Telegram / Figma) for the deferred app
(`DEC-STAGE-002/009`); classify those + the `integration_*` tables as FUTURE." Verified live:
`maw/orchestrator` `drive()` + `bst-maw-drive`; `maw/mailbox` over GitHub comments (no authority);
`l0/sink_server` HMAC hash-chain; `refresh-role-tokens.sh` + `install-role-token-cron.sh`; `l0/lease`
+ `l0/halt`. Derived from the DEV Glossary **Stage 14 + Stage 13-C** vocabulary
(`glossary-source-v1.0.md`) + the established `DEC-STAGE` pattern, 2026-06-24. Builds on
`DEC-STAGE-010`…`DEC-STAGE-001` and `DEC-DEV-GLOSSARY-001`.
