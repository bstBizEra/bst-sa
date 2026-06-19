# ⚠ Stage-4 SPIKE — BizEra ERP GL kernel (experimental, NOT shipped)

> **This is a throwaway Stage-4 prototype (#269), not product.** It lives in `spikes/`
> so it is **excluded from the shipped wheel** (`[tool.hatch.build.targets.wheel] packages
> = ["src/bst_coffee"]`), the **default test suite** (`testpaths = ["tests"]`), and the
> **CI quality gate** (ruff/mypy scan `src tests scripts`). Nothing here is released. Its
> one job: **answer GAP 2 (build effort/feasibility) by being built and measured** — the
> question the GL research (`docs/research/bizera-erp-gl-accounting-model.md` §8) said is
> *not* research-verifiable.

## What it is

A **pure-stdlib, in-memory** general-ledger kernel implementing the *verified* ERPNext/
Frappe GL model (#267): a 5-root chart of accounts (Group vs Ledger), per-account
immutable currency, an **append-only** multi-currency double-entry ledger (base / account
/ transaction layers with the FX rate **stored explicitly**, never re-derived), balanced-
voucher validation + auto round-off, and **reversing-entry cancellation that never
deletes**. Plus a coffee-export vertical demo that **reuses the shipped
`bst_coffee.export_cost` engine** for the cherry→green cost build-up.

Hard scope (everything else was gated out at the Stage-Gate): GL kernel + **one** coffee
slice only. No metadata/DocType engine, no multi-tenancy, no UI, no other modules, no
persistence beyond memory, no Frappe/Docker/MariaDB, no new repo.

```
gl_kernel.py     # the kernel (Account / GLEntry / Ledger.post_voucher / cancel_voucher / seed COA)
coffee_demo.py   # buy cherry LAK → process → sell green USD → settle (realized FX); reuses export_cost
test_gl_spike.py # 9 tests (run explicitly — see below)
```

## Run it

The spike is **not** collected by the default suite or CI; run it explicitly:

```bash
uv run pytest spikes/bizera-erp-gl          # the 9 spike tests
uv run python spikes/bizera-erp-gl/coffee_demo.py   # the worked LAK→USD coffee flow
```

## Measured effort (the GAP-2 deliverable)

| File | LOC |
|---|---|
| `gl_kernel.py` | 263 |
| `coffee_demo.py` | 88 |
| `test_gl_spike.py` | 127 |
| **total** | **478** (≈ 350 non-test) |

- **Wall-clock to build (kernel + demo + 9 tests, working + green):** ≈ **5 minutes**
  (agent-paced, 2026-06-19 07:16→07:21 UTC). The point isn't the minutes (a human is
  slower) but the **scope**: the GL *core* is ~260 LOC of obvious stdlib code.
- **Tests:** `uv run pytest spikes/bizera-erp-gl` → **9 passed**. The full coffee flow
  balances to zero in the base currency across all four vouchers, and the realized-FX
  entry hits Exchange Gain/Loss at exactly **50,000 LAK** (USD 100 invoiced @ 21,000 →
  paid @ 21,500).

## Findings — does the verified GL model work for LAK-buy / USD-sell?

**Yes, cleanly.** Every #267 pattern mapped onto the coffee flow with no friction:

- **3-layer multi-currency rows with an explicit rate** are exactly right for the LAK/USD
  split — booking a USD receivable at the invoice rate and clearing it at the payment rate
  produces the correct realized-FX entry *for free*, because the base layer is stored
  (`amount × rate`), not re-derived. The refuted "base = amount ÷ rate" shortcut would
  have inverted the gain — verifying first paid off.
- **Separate per-currency accounts** ("Debtors USD" vs LAK creditors) fall straight out of
  the per-account-immutable-currency rule; no per-row currency juggling.
- **Reverse-never-delete cancellation** is trivial to implement (swap the layers, append,
  date at cancellation) and gives an auditable trail — the same discipline as BST-SA's
  git-canonical, extend-only memory.
- **Double-entry + round-off** is a few lines; the round-off account absorbs the rounding
  crumb instead of rejecting a legitimately-rounded voucher.

**What was hard:** essentially nothing in the GL core. What this spike *deliberately did
not build* is where the real ERP cost lives — the **metadata/DocType engine, persistence
+ migrations, multi-tenancy ("sites"), permissions, reporting, period-close, tax, and the
admin UI**. Those are the 90%, and a permissively-licensed (MIT) version of all of them
already exists in the Frappe framework.

**Custom-build-scope signal (→ the Stage-5 decision):** the GL kernel being *cheap and
clean* to build from scratch **validates the verified model** but does **not** argue for
rebuilding an ERP from scratch — it argues the opposite. The GL math is the easy part;
the framework around it is the expensive part. This is **evidence for "build the BizEra
coffee vertical as an app ON the MIT Frappe framework"** (the main study's recommended
sweet spot, `bizera-erp-erpnext-study.md` §6) — reuse the framework, write only the
verified-domain logic (which this spike shows is small). **No build beyond this spike is
authorized** (Stage 3 stays gated); the next gate is a Stage-5 Frappe-vs-scratch
proposal, now backed by this measurement.
