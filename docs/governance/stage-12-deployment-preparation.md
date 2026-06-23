# Stage 12 — Deployment Preparation (bstSA)

> **Status: RECORD-AND-DEFER — Release/Deploy Already Exists and Runs; Hosted-App Infra Deferred / N-A.**
> Decision: `DEC-STAGE-012`. Follows Stage 1 (`DEC-STAGE-001`) … Stage 11 (`DEC-STAGE-011`). Maps to
> DEV Glossary **Stage 8 — DevOps, CI/CD & Release Management**. The headline finding: **bstSA's
> deployment/release already exists and runs.** It is the **`release.yml`** GitHub Actions workflow
> (builds wheel + sdist and publishes a **private GitHub Release** on a `vX.Y.Z` tag), **SemVer
> version tags** (now **v0.35.0**), **`CHANGELOG.md`**, the **wheel / `uvx`-from-release**
> distribution, the **CI pipeline** (ruff + ruff-format + mypy + pytest in `ci.yml`), the **token
> broker + refresh cron + L0 manifest TTL + `refresh-manifests.py`** (operational readiness), and
> **git-revert + re-tag** as rollback. This records the deployment/release **standard** (the
> release-package / environment / CI-CD / migration / rollback / smoke / monitoring method for
> *if/when* a hosted app is built, and as the portable kit) and **maps bstSA's real release/deploy**.
> It deliberately does **not** build a staging/pre-prod/prod web-server infra checklist, DB
> migration+rollback scripts (**no database** — `DEC-STAGE-005`), a container/k8s/cloud plan, or a
> deployment-runbook for servers that **do not exist** (the 12-module app is deferred —
> `DEC-STAGE-002` / `DEC-STAGE-009`).

## 1. Definition

> Stage 8 / Deployment Preparation fixes **how a build becomes a running release** — the
> **build → artifact**, the **environments** (dev / staging / pre-prod / prod), the **CI/CD
> pipeline**, **versioning + release notes**, **deploy strategy** (blue-green / canary), **migration**
> + **rollback**, **smoke** verification, and the handoff to **monitoring** — *if and when* the system
> is **hosted** for users. For a hosted web app it produces an infra + deploy runbook; for a packaged
> tool whose release **already runs** it **records the method** and **maps the live pipeline**, and
> marks hosted-server infra **N-A until a hosted app exists**.

## 2. bstSA reconciliation — release is a **tag-driven private GitHub Release of a wheel**, deploy is **`uvx`/`pip` from that release** (the value-add)

bstSA is **not** pre-release; it **ships**. It is a **packaged CLI tool**, not a hosted service — so
its "deployment" is **distribution of a versioned artifact**, not a server rollout. Don't bolt a
staging/prod web-infra runbook onto a tool that has no server to deploy to.

| Stage-8 / DevOps concept | bstSA's existing realization |
|---|---|
| **CI/CD pipeline** | **`ci.yml`** (lint + format + types + tests on every PR) **+ `release.yml`** (build + publish on a tag) — a real two-stage pipeline; **merging to main does NOT release; only a `vX.Y.Z` tag does** |
| **Build → Artifact** | **`uv build`** → a **wheel + sdist** in `dist/` (the artifact) |
| **Release management** | **`release.yml`** — on a `vX.Y.Z` tag: **test gate** (`pytest`) → **version-consistency guard** (`bst_coffee.release --check-tag` matches `__version__`/pyproject) → **build** → **extract notes** (`bst_coffee.release --notes` from `CHANGELOG.md`) → **`gh release create`** a **private** Release (no PyPI / no external registry / built-in `GITHUB_TOKEN` only) |
| **Semantic Versioning** | **SemVer tags** `vX.Y.Z` (now **v0.35.0**), guarded against drift from `pyproject` / `__version__` |
| **Release Note** | **`CHANGELOG.md`** → release notes extracted by `bst_coffee.release` at publish |
| **Deploy / install** | **distribution, not a server deploy** — `gh release download` the wheel, then **`uvx --from ./<wheel> bst-coffee …`** or **`pip install ./<wheel>`** (authenticated download from the private Release) |
| **Environment(s)** | **dev = localhost + `uv`**; **"prod" = the user's machine running the installed wheel** — no hosted staging/prod tiers (nothing is hosted) |
| **Environment variables / secrets** | `BST_*` env (manifest path, sink URL/secret) + the **token broker** — no app `DB_URL`/`API_KEY` (no app) |
| **Operational readiness** | the **token broker + refresh cron** (OS-1), the **L0 manifest TTL + `refresh-manifests.py`** (deliberate human re-authorization), the **L0 `sink_server`** audit |
| **Rollback** | **git revert + re-tag** (and `release.yml`'s **`workflow_dispatch`** re-release of an existing tag) — no blue-green/canary needed for a packaged artifact |
| **Smoke / post-release check** | the in-pipeline **test gate** + the **version guard** before publish; `bst-coffee --help` / a sample run as the install smoke |

**So bstSA's "deployment preparation" is a tag-driven, test-gated, version-guarded private GitHub
Release of a wheel, installed via `uvx`/`pip`.** A staging/prod web-infra checklist, container/k8s/cloud
manifests, DB migrations, and a server runbook are **not** created for it.

## 3. The deployment/release standard (conventions for if/when a hosted app is built — and the portable kit)

When a genuine **hosted** app is triggered (in bstSA or a repo bstSA bootstraps), build deployment to
these conventions — until then they are a shelf standard, not a work item:

- **Release packaging:** a reproducible **build → versioned artifact**; **SemVer**; a **CHANGELOG /
  release notes**; the artifact is **immutable** once published.
- **Environments:** explicit **dev → staging → pre-prod → prod** tiers; config via **environment
  variables / a secret manager** (never baked into the artifact); parity between staging and prod.
- **CI/CD (HARD INVARIANT):** **green CI gates the release**; the release pipeline **re-runs the test
  gate** (tag pushes can skip branch CI); promotion is **automated + audited**, not hand-copied.
- **Migration + rollback:** every schema/data change ships a **forward migration + a rollback path**
  (`DEC-STAGE-005`); every deploy has a **rollback plan** (re-tag / previous artifact / **blue-green**
  or **canary** where uptime warrants); **hotfix** path defined.
- **Smoke + monitoring handoff:** a **post-deploy smoke** check; wire **logs / metrics / alerts** and
  a **runbook** before production traffic (Glossary Stage 10 — Operations).
- **Safety:** least-privilege deploy credentials; no third-party publish action holding secrets it
  doesn't need; private-by-default release visibility.
- **Glossary vocabulary:** name work from the source (Build / Deploy / CI-CD / Pipeline / Artifact /
  Environment Variable / Blue-Green / Canary / Hotfix / Rollback Plan / Semantic Versioning) — never
  invent vocabulary.

## 4. FUTURE / N-A — hosted-app deployment infra (standard only; NOT built)

There is **no hosted app and no database**. The deferred 12-module app's deployment infra is **NOT**
built here — `DEC-STAGE-002` deferred the app, `DEC-STAGE-009` reaffirmed it, and `DEC-STAGE-005`
established there is no database.

| Deferred / N-A surface | Status | Why not now |
|---|---|---|
| A **staging / pre-prod / prod web-server infra checklist** | **FUTURE** | no hosted server exists to stage or deploy to |
| **DB migration + rollback scripts** | **N-A** | **no database** (`DEC-STAGE-005`) — nothing to migrate |
| A **container / k8s / cloud** deploy plan | **FUTURE** | no hosted service to containerize/orchestrate |
| A **server deployment-runbook** | **FUTURE** | runbook for servers that do not exist would mislead |

Building any of these now — or scaffolding a staging/prod runbook "to be ready" — would manufacture
deployment infra for a phantom hosted app, contradict `DEC-STAGE-002/009`, and trip the Lean Gate.
The trigger is a **real hosted app + an operator greenlight**, not stage sequence. Such infra arrives
**with** an operator-greenlit, Stage-gated vertical slice.

## 5. The Stage-12 gate (when a NEW release/deploy capability is built)

Before deployment work proceeds: it serves a **real release/host need** (not speculative) · the
**artifact is versioned + reproducible** · the **release re-runs the test gate** + a **version guard**
· config via **env/secret manager** · a **rollback plan** exists (and a **migration + rollback** if
there is a schema) · a **smoke** check + **monitoring** handoff for anything hosted · **least-privilege
deploy creds** · **Lean** (no staging/k8s/runbook without a hosted surface) · evidence is the **CI/
release run + REV verdict + `rrr`** · ARCHI-reviewed · human **+1**. This *is* the existing Loop —
Stage 12 just names the release/deploy bar.

## 6. Stage 12 must NOT do

- ❌ **REJECT a `v0.12.0` (deployment-preparation) tag** — **bstSA is at v0.35.0**; a `v0.12.0` tag is
  a fresh-repo artifact that would **regress / mislead** the version line. **NO-BUMP; no tag.**
- ❌ Build a **staging / pre-prod / prod web-server infra checklist** for servers that do not exist
  (contradicts `DEC-STAGE-002` / `DEC-STAGE-009`).
- ❌ Write **DB migration + rollback scripts** — **there is no database** (`DEC-STAGE-005`).
- ❌ Author a **container / k8s / cloud plan** or a **server deployment-runbook** for a phantom hosted
  app.
- ❌ Add a **PyPI / external-registry publish** or any deploy step holding secrets it doesn't need
  (the release is **private, `GITHUB_TOKEN`-only** by design).

## 7. Folder reconciliation (reuse bstSA homes; do not fork)

Reject the template's `docs/12_deployment_preparation/` numbered tree and any top-level `evidence/`
or `evidence/releases/` tree (fork / L0 `sink_server` collision; release evidence is the **GitHub
Releases + the CI/release runs + `CHANGELOG.md` + `rrr`**). This Stage-12 standard lives here;
release/deploy decisions stay `DEC-STAGE` / ADR-native (`docs/adr/`); the decision is
`docs/governance/decisions/DEC-STAGE-012-deployment-preparation.md`. **No `v0.12.0` tag** (see §6) —
bstSA is at v0.35.0. **NO-BUMP docs.**

## 8. Status & next

- **Stage 12: RECORD-AND-DEFER — release/deploy already exists and runs.** The **`release.yml`**
  workflow (tag → test gate → version guard → wheel+sdist → **private GitHub Release**), **SemVer
  tags** (v0.35.0), **`CHANGELOG.md`**, the **wheel / `uvx`-from-release** distribution, the **CI
  pipeline**, the **token broker + refresh cron + manifest TTL + `refresh-manifests.py`**, and
  **git-revert + re-tag** rollback ship bstSA today; the release-package / environment / CI-CD /
  migration / rollback / smoke / monitoring **method is recorded** as the portable kit; the
  staging/prod web-infra checklist, container/k8s/cloud plan, and server runbook are **FUTURE**, and
  DB migration/rollback is **N-A** (no database). **A `v0.12.0` tag is explicitly rejected** (bstSA is
  v0.35.0).
- **Next:** the remaining DEV-Glossary lifecycle stage — **Operations, Monitoring & Maintenance**
  (Glossary Stage 10) — as its own `DEC-STAGE` record. bstSA already runs the relevant controls (the
  **L0 `sink_server`** audit, the **token/manifest cron**, the **`status.py`** board); that stage
  should **formalize that bar, not invent new machinery**.
