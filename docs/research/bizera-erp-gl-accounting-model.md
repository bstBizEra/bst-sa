# ERPNext / Frappe GL & multi-currency accounting model (verified)

> A **verified data-model spec** for a from-scratch BizEra general ledger — the concrete
> shape to mirror for **buying coffee in LAK and selling exports in USD**.
> Distilled from a second deep-research sweep (2026-06-16) that checked the ERPNext/Frappe
> Accounting & GL model against **PRIMARY sources** (the `frappe/erpnext` `develop`-branch
> source + official docs): **21 claims verified, 4 refuted** (the refuted ones are kept as
> pitfalls-to-avoid in §7 — accuracy over a tidy summary).
> **This FILLS GAP 1 (Accounting / GL — multi-currency)** that the main study
> [`bizera-erp-erpnext-study.md`](bizera-erp-erpnext-study.md) §7 flagged as not covered.
> A captured spec, not a build commitment — Stage 3 stays gated (see §8 and the main study).

## 1. The GL Entry row shape

Every ledger posting is one **GL Entry** row. The fields worth mirroring:

- **`account`** — the chart-of-accounts account posted to (§5).
- **`against`** — the contra account(s) (a readability aid, not the integrity mechanism).
- **`against_voucher` / `against_voucher_type`** — the document this entry settles against
  (e.g. a payment against an invoice) — the link that drives outstanding-balance tracking.
- **`voucher_type` / `voucher_no` / `voucher_detail_no`** — the source document (and its
  row) that *generated* this entry. The ledger is **derived** from vouchers, never hand-edited.
- **`posting_date`**, **`company`**, **`fiscal_year`** — when, for whom, in which period.
- **`cost_center`** — the dimension for P&L attribution.
- **`party_type` / `party`** — the customer/supplier. **Mandatory for Receivable / Payable
  accounts** (a debtor/creditor balance is meaningless without the party); empty otherwise.
- **`debit` / `credit`** — the amounts (in the base/company currency — see §2).
- **`is_opening`** — flags an opening-balance entry (excluded from period activity).
- **`is_cancelled`** — marks a row that has been reversed (the row stays; see §4).

## 2. Multi-currency layers — the LAK/USD core

The single most important pattern for BizEra (LAK purchases, USD sales): **every amount is
stored in 3–4 parallel layers**, not converted on the fly.

| Layer | Currency | Amount fields |
|---|---|---|
| **Base / company** | the company's base currency | `debit`, `credit` |
| **Account** | the account's own currency (§5) | `account_currency`, `debit_in_account_currency`, `credit_in_account_currency` |
| **Transaction** | the currency the deal was struck in | `transaction_currency`, `transaction_exchange_rate`, `debit_in_transaction_currency`, `credit_in_transaction_currency` |
| **Reporting** *(optional)* | a presentation/group currency | a parallel reporting amount |

The base-currency amount is computed from the transaction amount **× the stored
`exchange_rate`** and persisted alongside it.

> **⚠ Store the rate AND the amounts explicitly — do NOT hardcode a divide-vs-multiply.**
> The arithmetic direction depends on **how the rate is quoted** (units of base per foreign,
> or foreign per base). A tempting "base = account_amount ÷ rate" shortcut was one of the
> **refuted** claims (§7): persist the rate and each layer's amount as data, and never
> re-derive a stored amount from a single assumed formula.

## 3. Double-entry integrity + round-off

Per voucher, **Σ debit must equal Σ credit** (in the base currency). The ledger:

- **Rejects** any imbalance beyond a configured **tolerance**.
- When the residual is **within tolerance but ≥ the currency's precision floor** (a real
  rounding crumb, not noise), **auto-posts a round-off GL entry** to a configured
  **Round-Off account** so the voucher balances exactly — rather than silently dropping the
  fraction or rejecting a legitimately-rounded document.

## 4. Immutable ledger — reverse, never delete

GL rows are **append-only**. A document is never un-posted by deleting its entries; on
**cancel**, the system **posts reversing entries** that swap **debit ↔ credit across every
currency layer** (§2), **dated at the cancellation date**, and marks the originals
`is_cancelled`. History is preserved; the net is zeroed by a new, dated transaction.

> **The BST-SA analog:** this is the same discipline as git-canonical, extend-only
> `memory.md` and "every artifact via a pushed branch" — correctness from **immutability +
> reversing-not-mutating**. Adopt the immutable-ledger path from day one.

## 5. Chart of Accounts

A **parent/child tree** of accounts with two structural rules:

- **5 root types — `Asset`, `Liability`, `Equity`, `Income`, `Expense`** (NOT 4 — Equity is
  its own root; conflating it with Liability was a **refuted** claim, §7).
- **Group vs Ledger** (`is_group`): Group accounts are tree branches; **you post only to
  leaf Ledger accounts.**
- **Currency is assigned per account and is immutable after the first posting.** So a single
  "Debtors" account can't hold both LAK and USD receivables. For BizEra's split, create
  **separate per-currency accounts** — e.g. **"Debtors USD" / "Creditors USD"** alongside the
  LAK ones — and post each party's balance to its currency's account.

## 6. FX gain / loss — realized and unrealized

- **Realized** — when a foreign-currency invoice is **settled at a different rate** than it
  was booked, the rate difference posts to a dedicated **Exchange Gain/Loss account (P&L)**.
  (For BizEra: a USD sale invoiced at one USD→LAK rate and paid at another realizes the diff.)
- **Unrealized** — open foreign-currency balances are revalued at **period-end** via an
  **Exchange Rate Revaluation**, posting the paper difference to a company-level
  **Unrealized Exchange Gain/Loss account**, typically reversed at the start of the next period.

## 7. Refuted pitfalls — to AVOID

The four claims the verification **killed** — each an easy wrong assumption to design out:

1. **"4 root account types."** It is **5** — `Equity` is a distinct root, not a Liability.
2. **"base = account_amount ÷ rate."** Direction depends on the rate's quote convention —
   **store the rate and each layer's amount explicitly** (§2); don't re-derive from one formula.
3. **"Cancel deletes / edits the GL rows per line."** It **reverses** — append dated
   contra-entries, keep the originals (§4).
4. **"The party's currency forces the transaction currency."** It does not — the transaction
   currency is the deal's currency; the party/account currency is a separate layer (§2/§5).

## 8. GAP 2 status (honest)

The main study's **GAP 2 — realistic build effort / team / timeline — is NOT
research-verifiable.** Soft effort estimates don't survive primary-source verification (there
is no authoritative "it takes N weeks"). The right next step is **not another research run**
but a **tiny, time-boxed Frappe spike** (stand up one DocType + one GL posting on a release
build) and *measure*. Until that spike, Stage 3 stays gated (per #263).

## Sources

Verified during the 2026-06-16 GL sub-study:

- ERPNext GL Entry model — https://github.com/frappe/erpnext (`erpnext/accounts/doctype/gl_entry/gl_entry.py`)
- ERPNext general-ledger posting logic — https://github.com/frappe/erpnext (`erpnext/accounts/general_ledger.py`)
- Multi-currency accounting — https://docs.frappe.io (multi-currency-accounting)
- Exchange Rate Revaluation — https://docs.frappe.io (exchange-rate-revaluation)
- Chart of Accounts — https://docs.frappe.io (chart-of-accounts)
- Immutable ledger — https://docs.frappe.io (immutable-ledger)

## Caveats

The fields and behaviors above were verified against the **moving `develop` branch** (some
fields — e.g. `transaction_currency` / `transaction_exchange_rate` — are newer than the last
stable release). **Pin to a specific release version (and re-confirm the field names) when
implementing**, exactly as the main study's version-drift caveat warns.
