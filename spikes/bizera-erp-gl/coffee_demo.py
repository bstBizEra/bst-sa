"""Coffee-export vertical on the GL kernel — BizEra ERP Stage-4 spike (#269).

The wedge (#265): buy cherry in **LAK**, process cherry → green (cost build-up reused
from the shipped ``bst_coffee.export_cost`` engine), sell green in **USD**, then receive
payment at a *different* rate → a **realized FX** entry. Every voucher balances to zero
in the base (LAK) currency; the only spike → src dependency is the cost engine import.

Pinned for the test: a USD 100 sale invoiced @ 21,000 (base 2,100,000 LAK) and paid
@ 21,500 (base 2,150,000 LAK) → a realized FX gain of exactly **50,000 LAK**.
"""

from __future__ import annotations

from gl_kernel import Ledger, seed_chart_of_accounts

from bst_coffee.export_cost import cost_breakdown, default_export_params

INVOICE_RATE = 21_000.0  # USD→LAK at sale/booking
PAYMENT_RATE = 21_500.0  # USD→LAK at settlement (the kip weakened → a gain in LAK)
SALE_USD = 100.0
QTY_GREEN_KG = 100.0
FARM_GATE_USD = 0.5  # USD per purchased kg of cherry (illustrative)
REALIZED_FX_LAK = SALE_USD * (PAYMENT_RATE - INVOICE_RATE)  # 100 × 500 = 50,000


def build_coffee_ledger() -> Ledger:
    """Run the full buy-LAK → process → sell-USD → settle flow; return the Ledger."""
    ledger = Ledger(seed_chart_of_accounts())

    # Reuse the shipped cost engine for the cherry→green build-up (USD/kg green).
    params = default_export_params("cherry", "arabica")
    bd = cost_breakdown(FARM_GATE_USD, params)
    raw_usd = bd["raw"]  # cherry cost per kg green
    processing_usd = bd["processing_total"]  # processing fees per kg green
    cherry_lak = round(raw_usd * QTY_GREEN_KG * INVOICE_RATE, 2)
    processing_lak = round(processing_usd * QTY_GREEN_KG * INVOICE_RATE, 2)
    green_lak = cherry_lak + processing_lak

    d = "2026-06-01"

    # V1 — buy cherry (LAK): Dr Inventory-Cherry / Cr Creditors LAK.
    ledger.post_voucher(
        [
            ledger.line(
                "Inventory - Cherry",
                d,
                debit=cherry_lak,
                voucher_no="V1",
                voucher_type="Purchase",
            ),
            ledger.line(
                "Creditors LAK",
                d,
                credit=cherry_lak,
                party="Lao Farmer Coop",
                party_type="Supplier",
                voucher_no="V1",
                voucher_type="Purchase",
            ),
        ]
    )

    # V2 — process cherry → green: capitalize cherry + processing into green inventory.
    ledger.post_voucher(
        [
            ledger.line(
                "Inventory - Green",
                d,
                debit=green_lak,
                voucher_no="V2",
                voucher_type="Stock Entry",
            ),
            ledger.line(
                "Inventory - Cherry",
                d,
                credit=cherry_lak,
                voucher_no="V2",
                voucher_type="Stock Entry",
            ),
            ledger.line(
                "Processing Expense",
                d,
                credit=processing_lak,
                voucher_no="V2",
                voucher_type="Stock Entry",
            ),
        ]
    )

    # V3 — sell green (USD): Dr Debtors USD / Cr Sales (USD layer) + Dr COGS / Cr Inventory-Green.
    ledger.post_voucher(
        [
            ledger.line(
                "Debtors USD",
                d,
                debit=SALE_USD,
                rate=INVOICE_RATE,
                party="LDC Vietnam",
                party_type="Customer",
                voucher_no="V3",
                voucher_type="Sales Invoice",
            ),
            ledger.line(
                "Sales",
                d,
                credit=SALE_USD,
                rate=INVOICE_RATE,
                voucher_no="V3",
                voucher_type="Sales Invoice",
            ),
            ledger.line(
                "COGS",
                d,
                debit=green_lak,
                voucher_no="V3",
                voucher_type="Sales Invoice",
            ),
            ledger.line(
                "Inventory - Green",
                d,
                credit=green_lak,
                voucher_no="V3",
                voucher_type="Sales Invoice",
            ),
        ]
    )

    # V4 — receive payment at a NEW rate: realized FX to Exchange Gain/Loss.
    ledger.post_voucher(
        [
            ledger.line(
                "Cash - USD",
                "2026-07-01",
                debit=SALE_USD,
                rate=PAYMENT_RATE,
                voucher_no="V4",
                voucher_type="Payment Entry",
            ),
            ledger.line(
                "Debtors USD",
                "2026-07-01",
                credit=SALE_USD,
                rate=INVOICE_RATE,
                party="LDC Vietnam",
                party_type="Customer",
                voucher_no="V4",
                voucher_type="Payment Entry",
            ),
            ledger.line(
                "Exchange Gain/Loss",
                "2026-07-01",
                credit=REALIZED_FX_LAK,
                voucher_no="V4",
                voucher_type="Payment Entry",
            ),
        ]
    )
    return ledger


def _main() -> None:
    ledger = build_coffee_ledger()
    print(f"GL entries posted: {len(ledger.entries)}")
    for name in (
        "Inventory - Cherry",
        "Inventory - Green",
        "Debtors USD",
        "Cash - USD",
        "Sales",
        "COGS",
        "Creditors LAK",
        "Exchange Gain/Loss",
    ):
        print(f"  {name:<22} base balance: {ledger.balance(name):>14,.2f} LAK")
    total = round(sum(e.debit - e.credit for e in ledger.entries), 6)
    print(f"Ledger nets to zero in base: {total == 0.0} ({total})")
    print(
        f"Realized FX (Exchange Gain/Loss): {-ledger.balance('Exchange Gain/Loss'):,.0f} LAK"
    )


if __name__ == "__main__":
    _main()
