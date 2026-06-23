# DEC-STAGE-013 — Stage 13 Production Launch (record-and-defer)

- **Date:** 2026-06-24
- **Status:** Accepted (operator-directed)
- **Responsible agent:** ARCHI
- **Follows:** `DEC-STAGE-012` (Deployment Preparation) … `DEC-STAGE-001` (Foundation Ready)

## Decision

Record the **Stage 13 production-launch standard** at
`docs/governance/stage-13-production-launch.md` as **RECORD-AND-DEFER**: the definition, the honest
finding that **bstSA is effectively already in production** (the live fenced operation), a **map of
the running production**, and the **go-live / cutover / smoke / rollback / comms / stabilization
conventions** to apply *if/when* a hosted app launches (and as the portable kit for new repos).

bstSA's real, running production, mapped: the 3-agent loop running under **`BST_L0_ENFORCE=1`** with
**signed manifests** (valid TTL) + **self-refreshing tokens** (the broker + the refresh cron); the
**`sink_server` HMAC hash-chain** recording **live audit**; the **shipped fenced pilots** (PR #134 /
#130); **v0.35.0** published via `release.yml` → a private GitHub Release. Go-live approval = the
**human +1 / merge gates** (`HUMAN_GATES`, #205); cutover/rollback = **git revert + re-tag** (+
`workflow_dispatch` re-release); smoke = **CI + the loop running green**; stabilization watch = the
**L0 `RuntimeMonitor`** (revoke/cluster-halt poll, sink-health probe, manifest-expiry early-warning,
lease reaping) + the loop's **re-poll** + the **REV** review.

**Deliberately do NOT build a DNS/SSL/reverse-proxy cutover, execute a production DB migration, run a
hosted-app deployment, or write a server launch-runbook** — there is **no hosted app and no database**
(`DEC-STAGE-002` / `DEC-STAGE-005` / `DEC-STAGE-009`). Those are classified **FUTURE** (hosted launch
infra) or **N-A** (production DB migration — no database). **A `v0.13.0` production-launch tag is
explicitly REJECTED**: bstSA is at **v0.35.0**, so a `v0.13.0` tag is a fresh-repo artifact that would
regress/mislead the version line.

## Reason

Production Launch (DEV Glossary **Stage 8** cutover + **Stage 10** operations/monitoring + **Stage 1**
production environment) is the go-live moment. For bstSA that moment has **already happened and is
sustained**: the fenced loop runs under enforcement with live manifests, tokens, and a tamper-evident
audit chain; the fenced pilots shipped; v0.35.0 is released. Building a DNS/SSL cutover, executing a
production DB migration, running a hosted deployment, or writing a server launch-runbook would
manufacture a launch for a hosted app and a database that **do not exist**, **directly contradict
`DEC-STAGE-002/005/009`**, and trip the Lean Gate (#253) and the Stage-Gate (#263). A `v0.13.0` tag
would additionally **regress** a project already at v0.35.0 — a textbook fresh-repo/template artifact
the bstSA `DEC-STAGE` series exists to reject. Stage 13's intent is met by **mapping the running
fenced production** and **recording the launch method as a shelf standard** (pre-launch go/no-go;
planned cutover with blue-green/canary + forward-only migrations; mandatory post-launch smoke;
stabilization monitoring with an incident→rollback trigger; launch comms; least-privilege creds). The
hosted-app launch keeps its hook (a future hosted surface) but stays **trigger-gated**: it arrives
**with** an operator-greenlit, Stage-gated vertical slice and a go/no-go.

## Scope

The Stage-13 production-launch *standard + recorded baseline* for bstSA, and the launch standard for
new repos bstSA bootstraps (the portable kit — `regulation.md` §10): map the running fenced
production; run a hosted launch only on a real hosted app + a go/no-go; build hosted-launch infra only
**with** a greenlit vertical-slice spike. No `v0.13.0` tag; NO-BUMP.

## Included

- `docs/governance/stage-13-production-launch.md` (definition + the live-production map: the enforced
  loop + manifests/tokens + the sink hash-chain + the fenced pilots + the v0.35.0 release + the +1
  go-live gate + git-revert/re-tag cutover + CI/loop smoke + the `RuntimeMonitor`/REV stabilization +
  the launch conventions + the FUTURE/N-A classification + the gate + must-not-do (incl. the `v0.13.0`
  rejection) + folder reconciliation).
- `docs/governance/README.md` updated (navigation only — Stages 1–13 recorded; add Stage 13 +
  `DEC-STAGE-013`).
- This decision record. Status: **RECORD-AND-DEFER — Already in Production (Fenced Operation);
  Hosted-App Launch Deferred / N-A**.

## Excluded (deferred / rejected)

- A **`v0.13.0` production-launch tag** — **REJECTED** (bstSA is v0.35.0; it would regress/mislead).
- A **DNS / SSL / reverse-proxy cutover** for a hosted surface that does not exist.
- A **production DB migration execution** — **N-A** (no database; `DEC-STAGE-005`).
- A **hosted-app deployment / go-live** or a **server launch-runbook** for the deferred 12-module app
  (contradicts `DEC-STAGE-002` / `DEC-STAGE-009`).
- A launch step that **bypasses the +1 / merge gates or the L0 audit** at go-live.
- The template's `docs/13_production_launch/` numbered tree and a top-level `evidence/` /
  `evidence/releases/` tree (fork / L0 `sink_server` collision) — reuse `docs/governance/` +
  `docs/adr/`; launch evidence is the GitHub Releases + the sink hash-chain + the CI/release runs +
  `rrr`.

## Impact

Stage 13 has an honest, recorded production posture — the live, enforced fenced operation + the
released v0.35.0 artifact, approved by a human +1, watched by the `RuntimeMonitor` + REV, audited by
the sink hash-chain — plus a reusable launch standard on the shelf, without manufacturing hosted-launch
infra the project does not need or regressing the version line. The "already in production" finding is
**verifiable** (`BST_L0_ENFORCE=1`; the signed manifest TTL; `refresh-role-tokens.sh` + the cron;
`l0/sink_server`; `l0/monitor` `RuntimeMonitor`; the v0.35.0 release; the #134/#130 pilots). The
hosted launch is named FUTURE/N-A with its gated path, defending against a speculative DNS/SSL/runbook
build and a regressive `v0.13.0` tag. NO-BUMP docs; zero code.

## Risks

Reading "record-and-defer" as "bstSA never launched" (mitigated: §2 maps the live, enforced production
with its modules + the shipped pilots + the v0.35.0 release); reading the standard as a build mandate
for hosted launch infra (mitigated: §4 + this record state FUTURE/N-A + reaffirm `DEC-STAGE-002/005/
009`, slice-gated); a regressive `v0.13.0` tag (mitigated: §6 + this record explicitly reject it —
bstSA is v0.35.0, NO-BUMP); reading "no production DB migration" as a gap (mitigated: N-A is correct —
`DEC-STAGE-005` established no database); doc bloat (mitigated: one consolidated doc + a
navigation-only index line, references `l0/monitor`, `l0/sink_server`, `release.yml`,
`DEC-STAGE-002/005/009/012` rather than restating them).

## Provenance

Operator-directed Stage-13 (record-and-defer): "bstSA is effectively ALREADY in production — the live
fenced operation: the 3-agent loop running under `BST_L0_ENFORCE=1`, signed manifests (valid TTL),
self-refreshing tokens (broker + cron), the `sink_server` hash-chain recording live audit, the shipped
fenced pilots (PR #134/#130), v0.35.0 published via `release.yml` + GH Release; go-live approval = the
human +1/merge gates; cutover/rollback = git revert + re-tag; smoke test = CI + the loop running green;
stabilization watch = the watcher + REV second-poll. Record the production-launch standard (go-live /
cutover / smoke / rollback / comms / stabilization method, the portable kit) + map the real
production; do not build a DNS/SSL/reverse-proxy cutover, a production DB migration execution (no
database — `DEC-STAGE-005`), a hosted-app deployment, or a launch-runbook for infra that does not
exist (`DEC-STAGE-002/009`); classify those FUTURE/N-A. REJECT the `v0.13.0`-production-launch tag
(bstSA is v0.35.0)." Verified live: `BST_L0_ENFORCE=1` (keys/env.sh); signed manifest with valid TTL;
`refresh-role-tokens.sh` + the token cron; `l0/sink_server` hash-chain; `l0/monitor` `RuntimeMonitor`;
`release.yml` + v0.35.0. Derived from the DEV Glossary **Stage 8 + Stage 10 + Stage 1** vocabulary
(`glossary-source-v1.0.md`) + the established `DEC-STAGE` pattern, 2026-06-24. Builds on
`DEC-STAGE-012`…`DEC-STAGE-001` and `DEC-DEV-GLOSSARY-001`.
