# DEC-STAGE-014 — Stage 14 Monitoring & Support (record-and-defer)

- **Date:** 2026-06-24
- **Status:** Accepted (operator-directed)
- **Responsible agent:** ARCHI
- **Follows:** `DEC-STAGE-013` (Production Launch) … `DEC-STAGE-001` (Foundation Ready)

## Decision

Record the **Stage 14 monitoring & support standard** at
`docs/governance/stage-14-monitoring-support.md` as **RECORD-AND-DEFER**: the definition, the honest
finding that **bstSA's monitoring/support/ops already exist and run**, a **map of the live ops**, and
the **observability / alerting / incident-lifecycle / support-workflow / SLA-SLO / runbook /
postmortem conventions** to apply *if/when* a hosted app runs (and as the portable kit for new repos).

bstSA's real, running ops, mapped: the **`RuntimeMonitor`** (the L0 watcher — revoke/cluster-halt
poll, sink-health probe, manifest-expiry early-warning, lease reaping); the **`sink_server` HMAC
hash-chain** (the live append-only, fsync-durable audit log); **`maw/status.py`** (the read-only ops
board); the **`rrr` retro discipline** (RCA/postmortem in `memory.md`, with **#139** fail-open and
security **#136** as the real postmortems); the **L0 halt** (incident control / soft-halt); **GitHub
issues** (support + defect + improvement-backlog intake); the **CI gates + scope guards** (continuous
health); the **token cron + manifest TTL + `refresh-manifests.py`** (scheduled ops jobs); and the
**Pattern Bridge** (error-signature → recurrence-trigger) as the incident-learning doctrine.

**Deliberately do NOT build an APM/uptime/SLA-dashboard stack, an on-call/ticketing system,
queue/worker monitoring, or runbooks for hosted infra** — there is **no hosted app, no database, and
no worker fleet** (`DEC-STAGE-002` / `DEC-STAGE-005` / `DEC-STAGE-009`). Those are classified
**FUTURE** (hosted-ops infra) or **N-A** (queue/worker monitoring + DB runbooks — none exist). **A
`v0.14.0` monitoring-support tag is explicitly REJECTED**: bstSA is at **v0.35.0**, so a `v0.14.0` tag
is a fresh-repo artifact that would regress/mislead the version line.

## Reason

DEV Glossary **Stage 10 (Operations, Monitoring & Maintenance)** frames ops as watching and keeping a
running system healthy. For bstSA that **already runs**: the `RuntimeMonitor` supervises the fenced
operation, the sink hash-chain is the live audit log, the `status.py` board is the read-only
dashboard, the L0 halt is the incident kill-switch, GitHub issues are the support/defect intake, CI +
scope guards prove continuous health, the token/manifest cron is the scheduled maintenance, and `rrr`
+ the Pattern Bridge are the postmortem + recurrence-guard discipline (with #139 and #136 as real
logged incidents). Building an APM/SLA-dashboard stack, an on-call/ticketing system, queue/worker
monitoring, or hosted-infra runbooks would manufacture ops for a hosted app, a database, and a worker
fleet that **do not exist**, **directly contradict `DEC-STAGE-002/005/009`**, and trip the Lean Gate
(#253) and the Stage-Gate (#263). A `v0.14.0` tag would additionally **regress** a project already at
v0.35.0 — a fresh-repo/template artifact the bstSA `DEC-STAGE` series exists to reject. Stage 14's
intent is met by **mapping the live ops** and **recording the monitoring/support method as a shelf
standard** (golden-signal observability; SLO-tied, owned, actionable alerts; the detect → triage →
mitigate → postmortem incident lifecycle with a recurrence guard; an intake → triage → fix support
workflow; background-job retry/dead-letter/monitoring; runbooks + maintenance). The hosted-ops infra
keeps its hook (a future hosted, user-serving surface) but stays **trigger-gated**: it arrives **with**
an operator-greenlit, Stage-gated vertical slice.

## Scope

The Stage-14 monitoring/support *standard + recorded baseline* for bstSA, and the ops standard for new
repos bstSA bootstraps (the portable kit — `regulation.md` §10): map the live ops; add monitoring/
support capability only on a real running surface; build hosted-ops infra only **with** a greenlit
vertical-slice spike. No `v0.14.0` tag; NO-BUMP.

## Included

- `docs/governance/stage-14-monitoring-support.md` (definition + the live-ops map: the `RuntimeMonitor`
  + the sink hash-chain + the `status.py` board + the L0 halt + GitHub-issue intake + CI/scope-guard
  health + the cron/TTL jobs + `rrr` + the Pattern Bridge + the monitoring/support conventions + the
  FUTURE/N-A classification + the gate + must-not-do (incl. the `v0.14.0` rejection) + folder
  reconciliation).
- `docs/governance/README.md` updated (navigation only — Stages 1–14 recorded; add Stage 14 +
  `DEC-STAGE-014`).
- This decision record. Status: **RECORD-AND-DEFER — Monitoring/Support/Ops Already Runs; Hosted-App
  Ops Deferred / N-A**.

## Excluded (deferred / rejected)

- A **`v0.14.0` monitoring-support tag** — **REJECTED** (bstSA is v0.35.0; it would regress/mislead).
- An **APM / uptime / SLA-dashboard** stack for a hosted service that does not exist.
- An **on-call / ticketing** system (intake is GitHub issues).
- **Queue / worker monitoring** — **N-A** (no queue/worker fleet; `DEC-STAGE-005`).
- **Runbooks for hosted infra** (servers / DB / proxy) that does not exist (contradicts
  `DEC-STAGE-002` / `DEC-STAGE-009`).
- The template's `docs/14_monitoring_support/` numbered tree and a top-level `evidence/` /
  `evidence/reviews/` tree (fork / L0 `sink_server` collision) — reuse `docs/governance/` +
  `docs/adr/`; ops evidence is the sink hash-chain + the `status.py` board + the CI runs + the
  `knowledge/playbooks/` runbooks + `rrr`.

## Impact

Stage 14 has an honest, recorded ops function — the `RuntimeMonitor` + the sink hash-chain + the
`status.py` board + the L0 halt + GitHub-issue intake + CI/scope-guard health + the cron/TTL jobs +
`rrr` + the Pattern Bridge — plus a reusable monitoring/support standard on the shelf, without
manufacturing hosted-ops infra the project does not need or regressing the version line. The "ops
already runs" finding is **verifiable** (`l0/monitor` `RuntimeMonitor`; `l0/sink_server`;
`maw/status.py`; `l0/halt`; the `ci.yml` gates + the `test_no_unrelated_modifications` guard;
`refresh-role-tokens.sh` + `refresh-manifests.py`; the `rrr` notes in `memory.md`; #139 / #136). The
hosted-ops infra is named FUTURE/N-A with its gated path, defending against a speculative
APM/dashboard/on-call build and a regressive `v0.14.0` tag. NO-BUMP docs; zero code.

## Risks

Reading "record-and-defer" as "bstSA has no monitoring/support" (mitigated: §2 maps the live ops with
its modules + the real postmortems); reading the standard as a build mandate for an APM/on-call stack
(mitigated: §4 + this record state FUTURE/N-A + reaffirm `DEC-STAGE-002/005/009`, slice-gated); a
regressive `v0.14.0` tag (mitigated: §6 + this record explicitly reject it — bstSA is v0.35.0,
NO-BUMP); reading "no queue/worker monitoring" as a gap (mitigated: N-A — no worker fleet exists); doc
bloat (mitigated: one consolidated doc + a navigation-only index line, references `l0/monitor`,
`l0/sink_server`, `maw/status`, `knowledge/playbooks/`, `DEC-STAGE-002/005/009/013` rather than
restating them).

## Provenance

Operator-directed Stage-14 (record-and-defer): "bstSA monitoring/support/ops ALREADY EXISTS — the
watcher / `RuntimeMonitor` (L0 monitor), the `sink_server` hash-chain (live append-only audit log),
`maw/status.py` (the read-only ops board), the `rrr` retro discipline (RCA/postmortem), the L0 halt
(incident control / soft-halt), GitHub issues (support + defect + improvement-backlog intake), the CI
gates + scope guards (continuous health), the token cron + manifest TTL + `refresh-manifests.py`
(scheduled ops jobs), and the Pattern Bridge (error_signatures/recurrence_triggers) as the
incident-learning doctrine; logged incidents like #139 (fail-open) and security #136 are the real
postmortems. Record the monitoring/support standard (observability / alerting / incident-lifecycle /
support-workflow / SLA-SLO / runbook / postmortem method, the portable kit) + map the real ops; do not
build an APM/uptime/SLA-dashboard stack, an on-call/ticketing system, queue/worker monitoring for
workers that do not exist, or runbooks for hosted infra that does not exist (`DEC-STAGE-002/005/009`);
classify those FUTURE/N-A. REJECT the `v0.14.0`-monitoring-support tag (bstSA is v0.35.0)." Verified
live: `l0/monitor` `RuntimeMonitor`; `l0/sink_server` hash-chain; `maw/status.py`; `l0/halt`; the
`ci.yml` gates + `test_no_unrelated_modifications`; `refresh-role-tokens.sh` + `refresh-manifests.py`;
the `rrr` notes (`memory.md`) + the `knowledge/playbooks/` runbooks; #139 / #136. Derived from the DEV
Glossary **Stage 10** vocabulary (`glossary-source-v1.0.md`) + the established `DEC-STAGE` pattern,
2026-06-24. Builds on `DEC-STAGE-013`…`DEC-STAGE-001` and `DEC-DEV-GLOSSARY-001`.
