# Stage 14 — Monitoring & Support (bstSA)

> **Status: RECORD-AND-DEFER — Monitoring/Support/Ops Already Exists and Runs; Hosted-App Ops Deferred / N-A.**
> Decision: `DEC-STAGE-014`. Follows Stage 1 (`DEC-STAGE-001`) … Stage 13 (`DEC-STAGE-013`). Maps to
> DEV Glossary **Stage 10 — Operations, Monitoring & Maintenance**. The headline finding: **bstSA's
> monitoring, support, and operations already exist and run.** They are the **`RuntimeMonitor`** (the
> L0 watcher), the **`sink_server` hash-chain** (the live append-only audit log), **`maw/status.py`**
> (the read-only ops board), the **`rrr` retro discipline** (RCA / postmortem), the **L0 halt**
> (incident control / soft-halt), **GitHub issues** (support + defect + improvement-backlog intake),
> the **CI gates + scope guards** (continuous health), the **token cron + manifest TTL +
> `refresh-manifests.py`** (scheduled ops jobs), and the **Pattern Bridge** (error-signature →
> recurrence-trigger) as the **incident-learning doctrine** — with logged incidents like **#139**
> (fail-open) and security **#136** as the real postmortems. This records the monitoring/support
> **standard** (the observability / alerting / incident-lifecycle / support-workflow / SLA-SLO /
> runbook / postmortem method for *if/when* a hosted app runs, and as the portable kit) and **maps
> bstSA's real ops**. It deliberately does **not** build an APM/uptime/SLA-dashboard stack, an
> on-call/ticketing system, queue/worker monitoring for workers that **do not exist**, or runbooks
> for hosted infra that **does not exist** (the deferred app — `DEC-STAGE-002` / `DEC-STAGE-005` /
> `DEC-STAGE-009`).

## 1. Definition

> Stage 10 / Monitoring & Support fixes **how the running system is watched and kept healthy** — the
> **logs / metrics / alerts**, the **incident lifecycle** (detect → triage → mitigate → postmortem),
> the **support workflow** (intake → defect → fix), the **SLA / SLO / uptime** targets, the
> **runbooks**, and the **background-processing** ops (queue / worker / scheduler / retry) — *if and
> when* the system is **running for users**. For a hosted app it produces an observability stack + an
> on-call rotation + runbooks; for a system whose **operation is already live and watched** it
> **records the ops method** and **maps the running monitoring/support**, marking hosted-ops infra
> **N-A until a hosted app runs**.

## 2. bstSA reconciliation — ops is the **watcher + audit chain + status board + rrr + halt + issues**, already running (the value-add)

bstSA is **not** pre-ops; its production (`DEC-STAGE-013`) is **already watched, audited, and
supported**. Its "monitoring & support" is **live** for its actual scope — a fenced agent operation,
not a hosted service. Don't bolt an APM/SLA-dashboard stack and an on-call rotation onto a system
whose ops are a runtime monitor, an audit chain, and the GitHub issue loop.

| Stage-10 / Ops concept | bstSA's existing realization |
|---|---|
| **Monitoring** | the **L0 `RuntimeMonitor`** (G6.B, #51) — revoke / cluster-halt polling, **sink-health** probe, **manifest-expiry early-warning** (60 s before TTL), lease reaping — a real persistent supervisor |
| **Logs / audit** | the **`sink_server` HMAC hash-chain** — append-only, **fsync-durable**, tamper-evident — the live operational log every L0 gate writes to |
| **Dashboard / status board** | **`maw/status.py`** (`render_board`, P4 #169) — the **read-only ops board** showing where each issue sits in the loop |
| **Alert** | the `RuntimeMonitor`'s **early-warning + force-halt** signals + the **`sink` health** state; a degraded/expired condition surfaces, not silently passes |
| **Incident control** | the **L0 halt** (`l0/halt`) — **soft-halt** drops the agent to read-only; **hard-halt** aborts; `force_halt_*` from the monitor — the incident kill-switch |
| **Support / defect / backlog intake** | **GitHub issues** — support requests, defects, and the improvement backlog all enter as issues (and run the same plan → +1 → build → review loop) |
| **Continuous health** | the **CI gates** (`ci.yml`: ruff + ruff-format + mypy + pytest) **+ the scope guards** (`test_no_unrelated_modifications`) — health proven on every PR |
| **Scheduled ops jobs (cron / background)** | the **token refresh cron** (OS-1, `refresh-role-tokens.sh`) + the **L0 manifest TTL + `refresh-manifests.py`** (deliberate human re-authorization) — the scheduler/maintenance jobs |
| **Postmortem / RCA** | the **`rrr` retro discipline** (RCA notes captured in `memory.md`, run as a coach stage) + **logged incidents** — **#139** (fail-open) and security **#136** are the real postmortems |
| **Incident-learning doctrine** | the **Pattern Bridge** — **error-signature → recurrence-trigger** — turns a fixed incident into a guard so the class can't silently recur (the no-red-CI rule + the soft-lesson ledger) |
| **Runbook** | the **`knowledge/playbooks/`** suite (e.g. `self-driving-loop-operations`, `fenced-pane-operations`, `verifying-enforcement-changes`) — the operational runbooks |

**So bstSA's "monitoring & support" is the `RuntimeMonitor` + the sink hash-chain + the `status.py`
board + the L0 halt + GitHub issues + the CI/scope-guard health + the cron/TTL jobs + `rrr` + the
Pattern Bridge.** An APM stack, an SLA dashboard, an on-call/ticketing system, and worker-queue
monitoring are **not** created for it.

## 3. The monitoring/support standard (conventions for if/when a hosted app runs — and the portable kit)

When a genuine **hosted** app runs (in bstSA or a repo bstSA bootstraps), build ops to these
conventions — until then they are a shelf standard, not a work item:

- **Observability:** structured **logs** + **metrics** (latency / throughput / error-rate) + **traces**;
  a **dashboard** for the golden signals; logs are queryable and retained per policy.
- **Alerting (HARD INVARIANT):** alerts tied to **SLOs**, **actionable** and **routed** (no alert
  without an owner + a runbook link); page on symptoms users feel, not noise; **error-budget** burn
  drives response.
- **SLA / SLO / reliability:** define **SLO** (and external **SLA**), **uptime**, **RTO/RPO**; track
  against an **error budget**.
- **Incident lifecycle:** **detect → triage → mitigate → resolve → postmortem**; an **on-call** owner;
  a **blameless postmortem + root-cause** for anything that fires; a fix carries a **regression test +
  a recurrence guard** (the Pattern Bridge analog).
- **Support workflow:** a single **intake** (ticket / issue) → **triage** → **defect or
  improvement-backlog** → fix → close; a known **status/comms** path to the reporter.
- **Background-processing ops:** monitor **queue depth / worker health / job status**; **retry with
  backoff** + a **dead-letter** path; alert on stuck/poison jobs.
- **Runbooks + maintenance:** a **runbook** per failure mode; scheduled **maintenance / cron** jobs
  monitored; **backup/restore + data-retention** exercised (`DEC-STAGE-005`).
- **Glossary vocabulary:** name work from the source (Log / Monitoring / Alert / Metric / Latency /
  Error Rate; Uptime / SLA / SLO / RTO / RPO / Incident / Postmortem / Root Cause Analysis / Runbook;
  Queue / Worker / Scheduler / Cron Job / Retry Policy / Dead Letter Queue) — never invent vocabulary.

## 4. FUTURE / N-A — hosted-app monitoring/support infra (standard only; NOT built)

There is **no hosted app, no database, and no worker fleet**. The deferred 12-module app's ops infra
is **NOT** built here — `DEC-STAGE-002` deferred the app, `DEC-STAGE-009` reaffirmed it, and
`DEC-STAGE-005` established there is no database.

| Deferred / N-A surface | Status | Why not now |
|---|---|---|
| An **APM / uptime / SLA-dashboard** stack | **FUTURE** | no hosted service emitting metrics/uptime to observe |
| An **on-call / ticketing** system | **FUTURE** | no user-support volume; intake is GitHub issues |
| **Queue / worker** monitoring | **N-A** | **no queue/worker fleet** exists to monitor |
| **Runbooks for hosted infra** (servers / DB / proxy) | **FUTURE / N-A** | runbooks for infra that does not exist would mislead; **no database** (`DEC-STAGE-005`) |

Building any of these now — or standing up an APM/dashboard "to be ready" — would manufacture ops for
a phantom hosted app, contradict `DEC-STAGE-002/005/009`, and trip the Lean Gate. The trigger is a
**real hosted, user-serving system**, not stage sequence. Such infra arrives **with** an
operator-greenlit, Stage-gated vertical slice.

## 5. The Stage-14 gate (when NEW monitoring/support capability is built)

Before ops work proceeds: it watches/supports a **real running surface** (not speculative) ·
**alerts are SLO-tied + actionable + owned** (no noise) · an **incident → postmortem + recurrence
guard** path exists · **support intake → triage → fix** is defined · **background jobs** have
**retry + dead-letter + monitoring** · **Lean** (no APM/SLA-dashboard/on-call without a hosted,
user-serving surface) · evidence is the **sink trail + the status board + the CI run + REV verdict +
`rrr`** · ARCHI-reviewed · human **+1**. This *is* the existing Loop — Stage 14 just names the ops bar.

## 6. Stage 14 must NOT do

- ❌ **REJECT a `v0.14.0` (monitoring-support) tag** — **bstSA is at v0.35.0**; a `v0.14.0` tag is a
  fresh-repo artifact that would **regress / mislead** the version line. **NO-BUMP; no tag.**
- ❌ Build an **APM / uptime / SLA-dashboard** stack for a hosted service that does not exist.
- ❌ Stand up an **on-call / ticketing** system — support intake is **GitHub issues**.
- ❌ Add **queue / worker monitoring** for **workers that do not exist** (`DEC-STAGE-005`).
- ❌ Write **runbooks for hosted infra** (servers / DB / proxy) that does not exist (contradicts
  `DEC-STAGE-002` / `DEC-STAGE-009`).

## 7. Folder reconciliation (reuse bstSA homes; do not fork)

Reject the template's `docs/14_monitoring_support/` numbered tree and any top-level `evidence/` /
`evidence/reviews/` tree (fork / L0 `sink_server` collision; ops evidence is the **sink hash-chain +
the `status.py` board + the CI runs + the `knowledge/playbooks/` runbooks + `rrr`**). This Stage-14
standard lives here; ops/monitoring decisions stay `DEC-STAGE` / ADR-native (`docs/adr/`); the
decision is `docs/governance/decisions/DEC-STAGE-014-monitoring-support.md`. **No `v0.14.0` tag** (see
§6) — bstSA is at v0.35.0. **NO-BUMP docs.**

## 8. Status & next

- **Stage 14: RECORD-AND-DEFER — monitoring/support/ops already exists and runs.** The
  **`RuntimeMonitor`** (the L0 watcher), the **`sink_server` hash-chain** (live audit log),
  **`maw/status.py`** (the read-only ops board), the **`rrr` retro discipline** (RCA/postmortem —
  #139 / #136 the real ones), the **L0 halt** (incident control), **GitHub issues** (support/defect/
  backlog intake), the **CI gates + scope guards** (continuous health), the **token cron + manifest
  TTL + `refresh-manifests.py`** (scheduled jobs), and the **Pattern Bridge** (incident-learning
  doctrine) run bstSA's ops today; the observability / alerting / incident-lifecycle / support /
  SLA-SLO / runbook / postmortem **method is recorded** as the portable kit; the APM/SLA-dashboard
  stack, the on-call/ticketing system, queue/worker monitoring, and hosted-infra runbooks are
  **FUTURE / N-A**. **A `v0.14.0` tag is explicitly rejected** (bstSA is v0.35.0).
- **Next:** the DEV-Glossary lifecycle is now mapped end-to-end (Foundation → Production →
  Operations). The remaining glossary stages are the **conditional** ones — **SaaS / Multi-Tenant**
  (Stage 11), **Payment & Finance** (Stage 12), **AI / RAG / Agent** (Stage 13) — invoked **only**
  if/when bstSA becomes that kind of system; **Integration & External Systems** (Stage 14) is already
  recorded as `DEC-STAGE-011`. Ongoing operations runs today via the controls above —
  **formalize the bar, don't invent new machinery**.
