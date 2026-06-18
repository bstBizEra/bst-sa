# ERPNext / Frappe → BizEra ERP study (Stage-1 evidence)

> The documented basis for the **BizEra ERP** direction — a study, **not a build
> commitment**. Distilled from a deep-research harness sweep (2026-06-16) in which
> **25/25 claims were verified against PRIMARY sources** (Frappe/ERPNext source code,
> the license files, official docs) — 0 killed.
> **Stage-gate status (#263): Stage 1 (intake) → 2 (concept-mapping) DONE; Stage 3
> (prototype) GATED** — this captures the concept map, it does not authorize a build.
> **Caveats up front:** the findings carry **version drift** (ERPNext v15 vs v16 field
> renames; HR moved out at v14) and **uneven module depth** (Stock/Manufacturing were
> drilled deeply, Accounting/Selling/Buying/CRM/HR were not) — re-verify field names
> and module specifics against a *target version* before relying on any detail. See §8.

## 1. Purpose & scope

The question this study answers: **what, if anything, should a BizEra ERP SaaS reuse
or mirror from ERPNext / Frappe?** ERPNext is a mature, open-source ERP; Frappe is the
metadata-driven web framework underneath it. Rather than evaluate "adopt ERPNext yes/no,"
the study maps the *patterns worth mirroring* and the *licensing reality*, then lands an
anti-over-engineering verdict (§6).

The intended **wedge is the coffee-export vertical** — BST-SA already ships a working
cost engine for it (`bst_coffee.export_cost` / `bst-coffee quote`, #228→#259). Building
the ERP vertical we already understand first (Buying → Stock/Manufacturing → Selling →
Accounting for green-coffee export) is the smallest path that proves real value before
any broad ERP scope is entertained.

## 2. Three architecture patterns worth mirroring

### 2a. The metadata-driven DocType model

Frappe's core idea: a business object (a "DocType") is defined **once, declaratively, as
metadata stored in a table** — its fields, links, permissions, and UI. At runtime that
metadata **drives the database schema (via DDL) and the UI**; there is no hand-written
table-per-entity SQL or bespoke form code. Add a field to the metadata definition →
the column and the form appear. This is the single highest-leverage pattern: the data
model, the API, the permissions, and the admin UI all fall out of one source of truth.

### 2b. The declarative per-DocType state-machine workflow

Document lifecycles (Draft → Submitted → Approved → Cancelled, etc.) are configured as a
**state machine**: a list of states plus **role-gated transitions** (who may move a
document from state X to state Y), stored as config rather than coded as branching logic.

> **Parallel BST-SA already lives:** this is exactly the shape of the **MAW controller's
> pure decision table** (`bst_coffee.maw.controller.next_action`) — a state → next-action
> map with the authority transitions (+1 / merge) gated to a human. We already build
> lifecycles as a declarative table, not as scattered `if`/`else`; ERPNext validates the
> pattern at ERP scale.

### 2c. The immutable per-transaction ledger + BOM layered cost-decomposition

Two reinforcing accounting patterns:

- **Immutable ledger:** every stock/financial movement is an **append-only entry** (Stock
  Ledger Entry, GL Entry). A "cancellation" posts a **reversing entry — it never deletes**
  the original. The ledger is the audit trail; correctness comes from never mutating history.
- **BOM layered cost-decomposition:** a Bill of Materials computes a product's cost as a
  **layered tree** — raw materials + operating/overhead − by-products → total — recursively,
  so each level's cost is transparent and composable.

> **Two parallels worth keeping:** (1) the **`export_cost` build-up IS a BOM-style layered
> cost decomposition** — farm-gate → +processing (conversion losses) → EXW → +logistics →
> delivered, each layer named and overridable; the coffee engine already *is* this pattern,
> so mirroring BOM costing for coffee is a short hop. (2) **git-canonical, append-only
> memory** (`memory.md` extend-only, every artifact via a pushed branch + PR) is a **ledger
> analog** — correctness from immutability + reversing-not-deleting, the same discipline as
> the Stock/GL ledger.

## 3. Module breadth

ERPNext ships a broad module set: **Accounting, Buying, Selling, Stock, Manufacturing,
CRM, Projects, POS, Quality, Support, Assets**. Notably, **HR/Payroll was spun out** of
the ERPNext app into a **separate Frappe app, `frappe/hrms`** (since ~v14). The pattern
this teaches: **vertical modules are separate Frappe apps installed onto the core
framework** — you don't fork a monolith, you add an app. For BizEra, the coffee vertical
would be one such app on the framework, not a modification of ERPNext.

## 4. Multi-tenancy

The study mapped **three tenancy models**:

1. **Standalone / shared-DB row-level** — one database, a `tenant_id` column on every row.
   Cheapest, weakest isolation.
2. **Schema-per-tenant** — one database, a schema per tenant. Middle ground.
3. **Database-per-tenant** — a separate database per tenant. **Recommended at modest
   scale**: strong isolation with pool-shared infrastructure cost.

**Frappe's native primitive is the "site"** — each tenant is a **site backed by its own
database**, with **DNS/hostname routing** selecting the site per request. So Frappe's
out-of-the-box multi-tenancy is essentially the **database-per-tenant** model, which is
also the recommended one — another reuse win.

## 5. Licensing — the reframe

The decisive finding, verified against the license files:

- **The ERPNext *application* is GPLv3** — copyleft: distributing a derivative obliges
  you to release source under GPLv3.
- **The Frappe *framework core* is MIT** — permissive: build proprietary apps on it freely.

So **building a BizEra app ON the MIT Frappe framework carries no copyleft obligation**;
the GPLv3 attaches to the ERPNext *app*, which BizEra would not be a derivative of. And
**studying the design imposes nothing** — patterns and ideas are not copyrightable.

**The only hard legal constraint is trademark:** "ERPNext" and "Frappe" are protected
marks — BizEra simply must not brand itself with them. Trivially avoided.

## 6. Anti-over-engineering verdict (the spectrum)

| Option | Verdict |
|---|---|
| **Adopt ERPNext (GPLv3) as the product** | ❌ inherits GPLv3 copyleft **and** a full ERP whose breadth BizEra does not need. |
| **Build a BizEra app ON the MIT Frappe framework** | ✅ **RECOMMENDED — the sweet spot.** The metadata engine, ORM, REST API, permissions, multi-tenant "sites", and the workflow state-machine come **free and license-clean**; build only the coffee vertical on top. |
| **Rebuild a Frappe-equivalent framework from scratch** | ❌ over-engineering — a permissively-licensed (MIT) version already exists; rebuilding it is the gold-plating the Lean Gate exists to stop. |

**Recommendation:** **build on the MIT Frappe framework, coffee-export vertical first**
(Buying → Stock/Manufacturing → Selling → Accounting), mirroring **BOM-style layered
costing** for coffee (which the `export_cost` engine already prototypes). This dogfoods
the Lean Gate (#253): **reuse the existing platform, don't rebuild it.**

## 7. Study gaps (honest — what was NOT covered)

These are open and define the **next sub-study** (and are why Stage 3 is gated):

- **Accounting / GL depth** — the multi-currency general-ledger data model was not drilled.
  **GAP 1 now filled** → [`bizera-erp-gl-accounting-model.md`](bizera-erp-gl-accounting-model.md) (#267).
- **Realistic build effort / stack** — no concrete estimate of the work to stand up a
  Frappe-based BizEra app, nor the deployment stack.
- **Framework internals** — the ORM, REST API, and permission-system specifics were
  mapped at the pattern level only, not read in depth.
- **Frappe Cloud scale mechanics** — how the hosted offering scales sites/databases was
  not characterized.

## 8. Caveats

- **Version drift.** ERPNext moves fast and renames fields across versions (e.g. a v15
  `scrap_items` → v16 `secondary_items`; HR moved to `frappe/hrms` at v14). Treat any
  specific field/module name here as **version-sensitive** — re-check against the exact
  target version before depending on it.
- **Uneven module depth.** The study drilled **Stock and Manufacturing deeply**;
  **Accounting, Selling, Buying, CRM, and HR were not** drilled to the same depth. The
  patterns (§2) are robust; the per-module specifics are not uniformly verified.

## 9. Stage-gate status

Per the ARCHI stage-gate (#263): **Stage 1 (intake) → Stage 2 (concept-mapping) are
complete** — this document is the captured concept map. **Stage 3 (a controlled
prototype / self-exercise) is GATED**: no Frappe-based build begins until the §7 gap
sub-study proves a real, repeated gap that docs/the existing engine cannot fill. This
record is **evidence, not a go-ahead** — extend-only, like the rest of `docs/research/`.

## Sources

Primary sources (verified during the 2026-06-16 study):

- Frappe DocType / metadata model — https://frappe.io/framework/doctype
- Frappe framework docs — https://docs.frappe.io
- Frappe framework source + license (MIT) — https://github.com/frappe/frappe (see `LICENSE`)
- ERPNext source + license (GPLv3) — https://github.com/frappe/erpnext (see `LICENSE`)
- ERPNext license & trademark policy — https://erpnext.com/license-trademark
- Frappe HR (spun-out app) — https://github.com/frappe/hrms
- SaaS multi-tenancy models (db-per-tenant) — https://learn.microsoft.com (Azure SaaS tenancy patterns)
