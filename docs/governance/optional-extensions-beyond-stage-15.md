# Optional Extensions beyond Stage 15 (bstSA) — RECORD-AND-DEFER (none entered)

> **Status: PROPOSED / OPTIONAL — DEFERRED, NOT ENTERED.** Decisions: `DEC-STAGE-017-019`,
> `DEC-STAGE-020`. This is the **running register of optional extensions *beyond* the core 1–15
> lifecycle** (`DEC-STAGE-001` … `DEC-STAGE-015`) — **not** new lifecycle stages. It collects the
> **Stage 17+** optional extensions in one place; **Stage 16** (Institutionalization & Ecosystem
> Scaling) lives in its **own** doc (`stage-16-institutionalization-scaling.md`,
> `DEC-STAGE-016`) and is the first gate the rest sit behind. The operator **batches** the optional
> post-15 extensions here because they share one verdict: their entry-triggers have **not fired** for
> bstSA, so each is **recorded as a portable-kit standard and DEFER-ENTRY** (not built, not entered).
> Each is **gated behind** the prior: **17 behind 16**, **18 behind 16/17**, **19 behind 16/17/18**,
> **20 behind 16–19**. bstSA remains a **single-project MAW OS** at **v0.35.0**. No
> scaling/assurance/partner/commercial/portfolio infra is built; the **`v0.17`–`v0.20` tags are
> explicitly REJECTED** (fresh-repo artifacts that would regress/mislead). **NO-BUMP docs.**

> **Why one doc (stage-agnostic name).** Stages 16–20 are the optional post-15 extension band. Their
> standards are worth recording (the portable kit), but none is **entered**, and entering any requires
> Stage 16 to fire first (real multi-project demand + a track record). This doc carries **Stage 17 and
> up** under a **stage-agnostic filename** so future optional stages **append without renaming** —
> `map-do-not-fork`. Each section below is a concise standard + a bstSA reality map + a DEFER-ENTRY
> verdict.

---

## Stage 17 — Enterprise Assurance & Governance Certification

### Definition (concise)
The phase a **scaled** system enters to **prove** its governance to external auditors/customers — an
**assurance maturity ladder** and a set of **control domains** evidenced for certification.

### The standard (portable kit) — the L1–L5 assurance maturity ladder
- **L1 — Ad hoc:** controls exist informally; no consistent evidence.
- **L2 — Internal Audit Ready:** controls are **defined + operating + self-evidenced**; an internal
  audit could pass.
- **L3 — Independently Reviewable:** controls + evidence packaged for a **third-party review**.
- **L4 — Externally Reviewed/Attested:** an external assessor **attests** (e.g. a readiness/Type-I).
- **L5 — Certified:** a **formal certification** (e.g. SOC 2 Type II / ISO 27001) is held + maintained.

**Control domains** (and bstSA's existing project-scope mechanism — *map, do not fork*):

| Assurance control domain | bstSA's existing mechanism (project scope) |
|---|---|
| **Audit trail** | the **L0 `sink_server` HMAC hash-chain** (append-only, fsync-durable, tamper-evident) |
| **Approval control** | the **human +1 / merge gates** (`HUMAN_GATES`) |
| **Segregation of duties / no self-approval** | **#205 identity-gating** (ENGIN can't approve its own PR) |
| **Access control (RBAC)** | the **L0 fence** (signed manifests, least-privilege) + **per-role GitHub App identities** |
| **Evidence / records management** | the **ADR / `DEC-STAGE` series + `rrr`** retro notes |
| **Agent / change governance** | the **REV seat + human review**; **`CHANGELOG` + `release.yml`** for change control |

### bstSA reality + verdict
**Nuance:** bstSA **already exhibits the core assurance controls at PROJECT scope** — the audit chain,
approval gates, no-self-approval, RBAC fence, evidence trail, and change control above. That places it
at roughly **L2 — "Internal Audit Ready" at project level, already**. **DEFERRED:** **enterprise /
multi-team** assurance and **L4/L5 external certification** — these are **gated behind Stage 16
scaling** and require an external assessor + a multi-team control footprint that does not exist.
**Do NOT claim external certification** — bstSA holds **no** L4/L5 attestation; the honest claim is
**project-scope ~L2**. **Verdict: DEFER ENTRY** (record the ladder; map domains to existing
mechanisms; fork nothing).

---

## Stage 18 — External Ecosystem & Partner Interoperability

### Definition (concise)
The phase a system enters to expose **partner-facing** interfaces — a **partner access-tier model**
plus a **partner-API / OAuth / certification** standard for third parties to integrate.

### The standard (portable kit)
- **Partner access tiers:** e.g. **Public / Registered / Verified-Partner / Strategic** — each tier a
  named **scope + rate-limit + data-access** boundary; least-privilege per tier.
- **Partner API:** a **versioned, documented** public API (OpenAPI/SDK), **OAuth** or scoped API
  keys, **signed + idempotent webhooks**, an **external-callback** contract, and a partner
  **sandbox**.
- **Partner certification:** an onboarding/conformance check (the partner integrates correctly +
  safely) before a tier is granted; revocation path.

### bstSA reality + verdict
bstSA has **NO external/partner API surface** — `DEC-STAGE-006` recorded **no REST API** — and there
is **no partner demand**. Its **only** external surface is the **GitHub App identities + `git`/`gh`**,
which is an **internal control plane**, **NOT** a partner-facing interface. Partner APIs, SDKs, OAuth
flows, webhooks, and a marketplace are **FUTURE** (and map to `DEC-STAGE-002` + the roadmap when a
real partner need appears — *no new fork*). **Verdict: DEFER ENTRY**, gated behind **Stages 16 + 17**
(you scale and prove assurance before opening a partner ecosystem).

---

## Stage 19 — Commercialization, Licensing & Platform Business Model

### Definition (concise)
The phase a system enters to become a **commercial product** — choosing a **business model**, then a
**packaging / licensing / pricing** framework.

### The standard (portable kit) — commercial-model options A–F
- **A — Internal tooling** (no external commercialization).
- **B — Open source** (license + community; optional support).
- **C — Paid product / license** (per-seat or perpetual + maintenance).
- **D — SaaS subscription** (hosted, multi-tenant, recurring billing).
- **E — Platform / marketplace** (third-party extensions + revenue share).
- **F — Usage / API-metered** (pay-per-call / consumption).

With a **packaging / licensing / pricing** framework: editions/tiers, a **license** (terms +
entitlement), a **pricing** model (per-seat / usage / subscription), and the **billing/metering** that
each implies.

### bstSA reality + verdict
bstSA is **internal tooling — Option A**. There is **no commercial demand, no customers, and no
SaaS**; **multi-tenant SaaS billing is already excluded** (`DEC-STAGE-002` + the MVP scope). **NOTE —
do not conflate:** the separate **BizEra ERP SaaS study** (`docs/research/bizera-erp-erpnext-study.md`,
`docs/research/bizera-erp-gl-accounting-model.md`, `spikes/bizera-erp-gl/`) is a **DISTINCT strategic
research track**, **NOT** bstSA's own commercialization — bstSA the MAW OS is not being commercialized
by recording this stage. Options B–F are **FUTURE**. **Verdict: DEFER ENTRY**, gated behind **Stages
16 + 17 + 18**.

---

## Stage 20 — Strategic Portfolio Governance & Investment Control

### Definition (concise)
The phase a **multi-project** organization enters to govern its **portfolio** as an investment:
an **executive portfolio dashboard** (the cross-project health/value view), an **investment-scoring
model** (rank initiatives by value / risk / cost / strategic fit), **capital-allocation buckets**
(e.g. run / grow / transform — how funding is split), and **roadmap governance** (a steering cadence
that funds, holds, or kills initiatives on evidence).

### The standard (portable kit)
- **Executive portfolio dashboard:** a read-only roll-up of every project's stage / health / value /
  spend — observe across the portfolio; decide where capital goes.
- **Investment-scoring model:** score each initiative on **value × confidence ÷ cost** (or RICE-style)
  with a **strategic-fit** weight; **fund the evidence-backed, defer the speculative**.
- **Capital-allocation buckets:** split the budget across **run / grow / transform** (or horizons
  1/2/3); cap speculative spend; protect the core.
- **Roadmap governance:** a periodic **steering review** that re-scores the backlog, reallocates,
  and **kills** initiatives that stop earning — the portfolio analog of the Stage-Gate.

### bstSA reality + verdict
bstSA is a **single-project internal tool**: there is **NO portfolio, NO board, NO capital
allocation, and NO revenue** to govern. **But Stage 20's *intent* is already met in miniature** — its
"portfolio / investment governance" **today** is the **roadmap + the Lean Gate (#253)** (the
investment / over-engineering discipline: **"fund only evidence-backed work; reject speculative"** —
exactly an investment-scoring rule), the **Stage-Gate (#263)** (the fund/hold/kill steering analog),
and **`rrr` / `memory`** (the value-learning trail). So the **investment-scoring model maps to the
Lean Gate**, and the **portfolio dashboard maps to the roadmap + the `status.py` board** — *do not
fork new ones*. **DEFERRED:** the **executive / board / capital-allocation** layer (a real portfolio,
funding decisions, a steering board) — **gated behind Stages 16–19**, all themselves deferred. There
is nothing to allocate capital across. **Verdict: DEFER ENTRY**; map to the existing roadmap + Lean
Gate; build no portfolio/board/capital infra.

---

## Shared gate, must-not-do, and reconciliation (all optional extensions 17–20)

### Entry gate (per stage)
Each optional extension is **entered** only when its predecessor extension is entered **and** its own
trigger fires: **17** needs Stage-16 scaling + an external-assurance demand; **18** needs 16/17 + a
real partner; **19** needs 16/17/18 + genuine commercial demand; **20** needs 16–19 + a real
**multi-project portfolio** with capital to allocate. Until then: **DEFER ENTRY**. This is the
Stage-Gate (#263) applied to the optional extensions themselves.

### Must NOT do
- ❌ **Enter / build** any of 17–20 while its triggers are unmet (scaling / assuring / partnering /
  selling / allocating-capital on an **assumption**).
- ❌ **Claim external certification** (no L4/L5 attestation exists — the honest claim is project-scope
  ~L2).
- ❌ Build a **partner API / SDK / OAuth / webhook / marketplace** (no partner; `DEC-STAGE-006`).
- ❌ Stand up **commercial / licensing / billing / SaaS** machinery (Option A; `DEC-STAGE-002`).
- ❌ Build an **executive portfolio dashboard / steering board / capital-allocation** layer for a
  single-project tool (Stage 20 — its intent is already met by the roadmap + the Lean Gate #253).
- ❌ **Conflate** the BizEra ERP SaaS study with bstSA's own commercialization.
- ❌ **REJECT the `v0.17.0` / `v0.18.0` / `v0.19.0` / `v0.20.0` tags** — bstSA is **v0.35.0**; such
  tags are fresh-repo artifacts that would **regress/mislead**. **NO-BUMP; no tags.**
- ❌ **Fork new deferral markers** — reuse `DEC-STAGE-002` / `-005` / `-006`, the **roadmap + the Lean
  Gate (#253)**, #207, `ADR-0002`, and `DEC-STAGE-016`.

### Folder reconciliation
Reject the template's `docs/17_*` / `docs/18_*` / `docs/19_*` / `docs/20_*` numbered trees and any
top-level `evidence/` tree (fork / L0 `sink_server` collision). These Stage-17+ optional-extension
standards live in **this one stage-agnostic doc** (`optional-extensions-beyond-stage-15.md` — future
optional stages **append here without renaming**); the decisions are
`docs/governance/decisions/DEC-STAGE-017-019-optional-extensions.md` and
`docs/governance/decisions/DEC-STAGE-020-strategic-portfolio-governance.md`. **No `v0.17`–`v0.20`
tags** — bstSA is at v0.35.0. **NO-BUMP docs.**

## Status & next

- **Stages 17 / 18 / 19 / 20: PROPOSED / OPTIONAL — DEFERRED, NOT ENTERED.** Recorded as portable-kit
  standards in this one doc; **none entered**. bstSA reality: **Stage 17** — already ~**L2
  "Internal Audit Ready" at project scope** via existing controls (audit chain, +1/merge, #205,
  fence+App identities, ADR/DEC/rrr, REV + CHANGELOG/release), with **enterprise assurance + L4/L5
  certification deferred** (no external claim); **Stage 18** — **no partner API surface**
  (`DEC-STAGE-006`), partner ecosystem deferred; **Stage 19** — **internal tooling (Option A)**,
  commercialization deferred (the BizEra ERP study is a **separate** track); **Stage 20** — **no
  portfolio / board / capital / revenue**, but its intent is **already met in miniature** by the
  **roadmap + the Lean Gate (#253)** (fund evidence, reject speculation) + the Stage-Gate (#263) +
  `rrr`/memory; the **executive / capital-allocation layer is deferred**. All gated behind Stage 16
  (`DEC-STAGE-016`), itself **DEFER ENTRY**.
- **Next:** **none required.** The core 1–15 lifecycle is complete; Stages 16–20 are the optional
  post-15 extension band, all **recorded but not entered**, re-evaluated only when their entry-triggers
  fire (multi-project demand → assurance demand → a real partner → commercial demand → a real portfolio
  to allocate capital across). **Formalize the bar; do not scale, assure, partner, sell, or
  allocate-capital on assumptions.**
