"""Tests for the BizEra ERP GL-kernel spike (#269) — run explicitly:

    uv run pytest spikes/bizera-erp-gl

They live in the spike dir (NOT ``tests/``) so the throwaway Stage-4 prototype stays
out of the shipped CI/quality bar, while still proving the verified GL model on demand.

Pre-flight (exact): a USD 100 receivable invoiced @ 21,000 (base 2,100,000 LAK) and paid
@ 21,500 (base 2,150,000 LAK) → a realized FX gain of **50,000 LAK**.
"""

from __future__ import annotations

from dataclasses import replace

import pytest
from coffee_demo import REALIZED_FX_LAK, build_coffee_ledger
from gl_kernel import Ledger, seed_chart_of_accounts

D = "2026-06-01"


def _ledger() -> Ledger:
    return Ledger(seed_chart_of_accounts())


def test_balanced_voucher_posts() -> None:
    ledger = _ledger()
    posted = ledger.post_voucher(
        [
            ledger.line("Inventory - Cherry", D, debit=1000.0, voucher_no="V1"),
            ledger.line("Cash - LAK", D, credit=1000.0, voucher_no="V1"),
        ]
    )
    assert len(ledger.entries) == 2
    assert len(posted) == 2
    assert sum(e.debit for e in ledger.entries) == sum(e.credit for e in ledger.entries)


def test_multi_currency_layers() -> None:
    """A USD entry stores base == transaction × rate (stored, not re-derived)."""
    ledger = _ledger()
    e = ledger.line(
        "Debtors USD", D, debit=100.0, rate=21_000.0, party="LDC", party_type="Customer"
    )
    assert e.account_currency == "USD"
    assert e.debit_in_transaction_currency == 100.0
    assert e.transaction_exchange_rate == 21_000.0
    assert e.debit == 2_100_000.0  # base = 100 × 21,000, LAK
    # base is the stored product of the transaction amount and the explicit rate
    assert e.debit == e.debit_in_transaction_currency * e.transaction_exchange_rate


def test_imbalance_rejected() -> None:
    ledger = _ledger()
    with pytest.raises(ValueError, match="unbalanced"):
        ledger.post_voucher(
            [
                ledger.line("Inventory - Cherry", D, debit=100.0, voucher_no="X"),
                ledger.line("Cash - LAK", D, credit=90.0, voucher_no="X"),
            ]
        )


def test_round_off_within_tolerance() -> None:
    """A sub-tolerance residual (≥ precision floor) auto-posts a round-off entry."""
    ledger = _ledger()
    posted = ledger.post_voucher(
        [
            ledger.line("Inventory - Cherry", D, debit=100.30, voucher_no="R"),
            ledger.line("Cash - LAK", D, credit=100.00, voucher_no="R"),
        ]
    )
    assert len(posted) == 3  # the two lines + an auto round-off entry
    ro = posted[-1]
    assert ro.account == "Round-Off"
    assert round(ro.credit, 2) == 0.30
    # the voucher now balances exactly
    assert ledger.voucher_net_base("R") == 0.0


def test_reversing_cancellation_never_deletes() -> None:
    ledger = _ledger()
    ledger.post_voucher(
        [
            ledger.line("Inventory - Cherry", D, debit=1000.0, voucher_no="V1"),
            ledger.line("Cash - LAK", D, credit=1000.0, voucher_no="V1"),
        ]
    )
    before = len(ledger.entries)
    reversals = ledger.cancel_voucher("V1", "2026-06-30")
    assert len(ledger.entries) == before + 2  # appended, not deleted
    assert all(e.is_cancelled for e in reversals)
    assert all(not e.is_cancelled for e in ledger.entries[:before])  # originals intact
    # debit↔credit swapped → the voucher nets to zero in base
    assert ledger.voucher_net_base("V1") == 0.0
    assert reversals[0].debit == 0.0 and reversals[0].credit == 1000.0


def test_post_to_group_rejected() -> None:
    ledger = _ledger()
    with pytest.raises(ValueError, match="Group"):
        ledger.post_voucher([ledger.line("Assets", D, debit=10.0, voucher_no="G")])


def test_party_required_for_receivable() -> None:
    ledger = _ledger()
    with pytest.raises(ValueError, match="party is required"):
        ledger.post_voucher(
            [
                ledger.line(
                    "Debtors USD", D, debit=100.0, rate=21_000.0, voucher_no="P"
                ),  # no party
                ledger.line("Sales", D, credit=100.0, rate=21_000.0, voucher_no="P"),
            ]
        )


def test_currency_per_account_enforced() -> None:
    """A USD-currency entry posted to a LAK account is rejected (currency is per-account)."""
    ledger = _ledger()
    lak_line = ledger.line("Cash - LAK", D, debit=100.0, voucher_no="C")
    bad = replace(lak_line, account_currency="USD")  # force a mismatch
    with pytest.raises(ValueError, match="currency mismatch"):
        ledger.post_voucher([bad])
    # and the two currency receivables are genuinely separate accounts
    assert "Debtors USD" in ledger.accounts
    assert ledger.accounts["Debtors USD"].currency == "USD"


def test_coffee_flow_balances_and_realized_fx() -> None:
    """The full demo: every voucher balances to zero in base, realized FX = 50,000 LAK."""
    ledger = build_coffee_ledger()
    for v in ("V1", "V2", "V3", "V4"):
        assert ledger.voucher_net_base(v) == 0.0, v
    # whole ledger nets to zero in the base currency
    assert round(sum(e.debit - e.credit for e in ledger.entries), 6) == 0.0
    # realized FX hit Exchange Gain/Loss as a credit (a gain) of exactly 50,000 LAK
    assert REALIZED_FX_LAK == 50_000.0
    assert -ledger.balance("Exchange Gain/Loss") == 50_000.0
