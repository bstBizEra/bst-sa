# DEC-STAGE-012 — Stage 12 Deployment Preparation (record-and-defer)

- **Date:** 2026-06-24
- **Status:** Accepted (operator-directed)
- **Responsible agent:** ARCHI
- **Follows:** `DEC-STAGE-011` (Integration & Automation) … `DEC-STAGE-001` (Foundation Ready)

## Decision

Record the **Stage 12 deployment-preparation standard** at
`docs/governance/stage-12-deployment-preparation.md` as **RECORD-AND-DEFER**: the definition, the
honest finding that **bstSA's release/deploy already exists and runs**, a **map of the live release
pipeline**, and the **release-package / environment / CI-CD / migration / rollback / smoke /
monitoring conventions** to apply *if/when* a hosted app is built (and as the portable kit for new
repos).

bstSA's real, running release/deploy, mapped: the **`release.yml`** GitHub Actions workflow (on a
`vX.Y.Z` tag: test gate → version-consistency guard → `uv build` wheel+sdist → notes from
`CHANGELOG.md` → **`gh release create`** a **private** Release, `GITHUB_TOKEN`-only, no PyPI/external);
**SemVer tags** (now **v0.35.0**); **`CHANGELOG.md`**; the **wheel / `uvx`-from-release** distribution
(`gh release download` → `uvx`/`pip` from the wheel); the **CI pipeline** (`ci.yml`: ruff +
ruff-format + mypy + pytest); the **token broker + refresh cron + L0 manifest TTL +
`refresh-manifests.py`** (operational readiness); and **git-revert + re-tag** (plus
`workflow_dispatch` re-release) as rollback.

**Deliberately do NOT build a staging/pre-prod/prod web-server infra checklist, DB migration+rollback
scripts, a container/k8s/cloud plan, or a server deployment-runbook** — there is **no hosted app and
no database** (`DEC-STAGE-002` / `DEC-STAGE-005` / `DEC-STAGE-009`). Those are classified **FUTURE**
(hosted-app infra) or **N-A** (DB migrations — no database). **A `v0.12.0` deployment-preparation tag
is explicitly REJECTED**: bstSA is at **v0.35.0**, so a `v0.12.0` tag is a fresh-repo artifact that
would regress/mislead the version line.

## Reason

DEV Glossary **Stage 8 (DevOps, CI/CD & Release Management)** frames deployment as turning a build
into a running release across environments. For bstSA that **already runs**, but as **distribution of
a packaged CLI**, not a server rollout: a tag-driven, test-gated, version-guarded private GitHub
Release of a wheel, installed via `uvx`/`pip`. Building a staging/prod infra checklist, container/k8s
manifests, DB migrations, or a server runbook would manufacture deployment infra for a hosted app and
a database that **do not exist**, **directly contradict `DEC-STAGE-002/005/009`**, and trip the Lean
Gate (#253) and the Stage-Gate (#263). A `v0.12.0` tag would additionally **regress** a project
already at v0.35.0 — a textbook fresh-repo/template artifact the bstSA `DEC-STAGE` series exists to
reject. Stage 12's intent is met by **mapping the live release pipeline** and **recording the
deployment method as a shelf standard** (reproducible versioned artifacts; explicit environments +
secret-manager config; CI-as-the-release-gate; migration + rollback; smoke + monitoring handoff;
least-privilege deploy creds). The hosted-app infra keeps its hook (a future hosted surface) but
stays **trigger-gated**: it arrives **with** an operator-greenlit, Stage-gated vertical slice.

## Scope

The Stage-12 deployment/release *standard + recorded baseline* for bstSA, and the deployment standard
for new repos bstSA bootstraps (the portable kit — `regulation.md` §10): map the live release
pipeline; add release/deploy capability only on a real release/host need; build hosted-server infra
only **with** a greenlit vertical-slice spike. No `v0.12.0` tag; NO-BUMP.

## Included

- `docs/governance/stage-12-deployment-preparation.md` (definition + the live-pipeline map:
  `release.yml` + SemVer tags + `CHANGELOG.md` + the wheel/`uvx` distribution + the CI pipeline + the
  token broker/cron/manifest TTL + git-revert/re-tag rollback + the deployment conventions + the
  FUTURE/N-A classification + the gate + must-not-do (incl. the `v0.12.0` rejection) + folder
  reconciliation).
- `docs/governance/README.md` updated (navigation only — Stages 1–12 recorded; add Stage 12 +
  `DEC-STAGE-012`).
- This decision record. Status: **RECORD-AND-DEFER — Release/Deploy Already Runs; Hosted-App Infra
  Deferred / N-A**.

## Excluded (deferred / rejected)

- A **`v0.12.0` deployment-preparation tag** — **REJECTED** (bstSA is v0.35.0; it would regress/mislead).
- A **staging / pre-prod / prod web-server infra checklist** for servers that do not exist
  (contradicts `DEC-STAGE-002` / `DEC-STAGE-009`).
- **DB migration + rollback scripts** — **N-A** (no database; `DEC-STAGE-005`).
- A **container / k8s / cloud** deploy plan or a **server deployment-runbook** for a phantom hosted app.
- A **PyPI / external-registry publish** or any deploy step holding secrets it doesn't need (the
  release is private, `GITHUB_TOKEN`-only by design).
- The template's `docs/12_deployment_preparation/` numbered tree and a top-level `evidence/` /
  `evidence/releases/` tree (fork / L0 `sink_server` collision) — reuse `docs/governance/` +
  `docs/adr/`; release evidence is the GitHub Releases + CI/release runs + `CHANGELOG.md` + `rrr`.

## Impact

Stage 12 has an honest, recorded release/deploy function — the `release.yml` tag-driven private GitHub
Release of a test-gated, version-guarded wheel, installed via `uvx`/`pip`, with the CI pipeline, the
operational token/manifest machinery, and git-revert/re-tag rollback — plus a reusable deployment
standard on the shelf, without manufacturing hosted-server infra the project does not need or
regressing the version line. The "already ships" finding is **verifiable** (`.github/workflows/
release.yml`; `bst_coffee.release`; `CHANGELOG.md`; the v0.35.0 version; the `ci.yml` gates;
`refresh-manifests.py` + the token cron). The hosted-app infra is named FUTURE/N-A with its gated
path, defending against a speculative staging/k8s/runbook build and a regressive `v0.12.0` tag.
NO-BUMP docs; zero code.

## Risks

Reading "record-and-defer" as "bstSA can't ship" (mitigated: §2 maps the live, tested release
pipeline with its files); reading the standard as a build mandate for hosted infra (mitigated: §4 +
this record state FUTURE/N-A + reaffirm `DEC-STAGE-002/005/009`, slice-gated); a regressive `v0.12.0`
tag (mitigated: §6 + this record explicitly reject it — bstSA is v0.35.0, NO-BUMP); reading "no DB
migrations" as a gap (mitigated: N-A is correct — `DEC-STAGE-005` established no database); doc bloat
(mitigated: one consolidated doc + a navigation-only index line, references `release.yml`,
`bst_coffee.release`, `DEC-STAGE-002/005/009` rather than restating them).

## Provenance

Operator-directed Stage-12 (record-and-defer): "bstSA deployment/release ALREADY EXISTS — the
`release.yml` GH Actions workflow (builds wheel + publishes GH Release on tag), SemVer version tags
(now v0.35.0), `CHANGELOG.md`, the wheel/`uvx`-from-release distribution, the CI pipeline (ruff +
ruff-format + mypy + pytest in `ci.yml`), the token broker + refresh cron + L0 manifest TTL +
`refresh-manifests.py` (operational readiness), and git-revert + re-tag as rollback. Record the
deployment/release standard (the release-package / env / CI-CD / migration / rollback / smoke /
monitoring method, the portable kit) + map the real release/deploy; do not build a staging/pre-prod/
prod web-server infra checklist, DB migration+rollback scripts (no database — `DEC-STAGE-005`), a
container/k8s/cloud plan, or a deployment-runbook for servers that do not exist (`DEC-STAGE-002/009`);
classify those FUTURE/N-A. REJECT the `v0.12.0`-deployment-preparation tag — bstSA is v0.35.0; a
`v0.12.0` tag is a fresh-repo artifact that would regress/mislead." Verified live:
`.github/workflows/release.yml` (tag → test gate → `bst_coffee.release --check-tag` → `uv build` →
`gh release create` private); `CHANGELOG.md`; `src/bst_coffee/release.py`; README `uvx`/`pip`-from-
wheel install; v0.35.0; `ci.yml` gates; `refresh-manifests.py` + the token cron. Derived from the DEV
Glossary **Stage 8** vocabulary (`glossary-source-v1.0.md`) + the established `DEC-STAGE` pattern,
2026-06-24. Builds on `DEC-STAGE-011`…`DEC-STAGE-001` and `DEC-DEV-GLOSSARY-001`.
