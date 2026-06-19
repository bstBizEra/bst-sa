"""Pure-stdlib in-memory general-ledger kernel — BizEra ERP Stage-4 spike (#269).

Mirrors the **verified** ERPNext/Frappe GL model captured in
``docs/research/bizera-erp-gl-accounting-model.md`` (#267): 5-root chart of accounts
(Group vs Ledger), per-account immutable currency, an append-only multi-currency
double-entry ledger (base / account / transaction layers with the rate **stored
explicitly**), balanced-voucher validation + auto round-off, and reversing-entry
cancellation that never deletes.

No Frappe, no Docker, no MariaDB, no sqlite — in-memory dataclasses. The model is the
point; this answers GAP 2 (build effort) by *being built and measured*, not researched.
Base/company currency is **LAK** (the books are kept in kip).
"""

from __future__ import annotations

from dataclasses import dataclass, replace

BASE_CURRENCY = "LAK"
ROOT_TYPES = frozenset({"asset", "liability", "equity", "income", "expense"})
DEFAULT_TOLERANCE = 0.5  # base-currency units: reject an imbalance larger than this
DEFAULT_PRECISION_FLOOR = 0.005  # below this a residual is noise (no round-off entry)


@dataclass(frozen=True)
class Account:
    """A chart-of-accounts node. Currency is fixed per account (immutable by design)."""

    name: str
    root_type: str  # asset | liability | equity | income | expense  (5 roots, not 4)
    currency: str  # per-account, immutable after first posting (LAK | USD | ...)
    is_group: bool = (
        False  # Group vs Ledger — you post only to leaf (is_group=False) accounts
    )
    party_required: bool = False  # True for Receivable/Payable (Debtors/Creditors)

    def __post_init__(self) -> None:
        if self.root_type not in ROOT_TYPES:
            raise ValueError(
                f"root_type must be one of {sorted(ROOT_TYPES)}, got {self.root_type!r}"
            )


@dataclass(frozen=True)
class GLEntry:
    """One ledger row carrying all three currency layers (#267 §1–2).

    The ``debit``/``credit`` (base/company layer, LAK) are stored **explicitly** as
    ``amount × transaction_exchange_rate`` — never re-derived from a single assumed
    divide-or-multiply formula (the refuted #267 §7 pitfall).
    """

    account: str
    posting_date: str
    # base / company layer (LAK)
    debit: float
    credit: float
    # account layer (the account's own currency)
    account_currency: str
    debit_in_account_currency: float
    credit_in_account_currency: float
    # transaction layer (the currency the deal was struck in) + the explicit rate
    transaction_currency: str
    transaction_exchange_rate: float
    debit_in_transaction_currency: float
    credit_in_transaction_currency: float
    voucher_type: str = ""
    voucher_no: str = ""
    against: str | None = None
    party_type: str | None = None
    party: str | None = None
    is_opening: bool = False
    is_cancelled: bool = False


class Ledger:
    """An append-only list of :class:`GLEntry` over a seeded chart of accounts."""

    def __init__(
        self,
        accounts: dict[str, Account],
        *,
        round_off_account: str = "Round-Off",
        tolerance: float = DEFAULT_TOLERANCE,
        precision_floor: float = DEFAULT_PRECISION_FLOOR,
    ) -> None:
        self.accounts = accounts
        self.entries: list[GLEntry] = []
        self.round_off_account = round_off_account
        self.tolerance = tolerance
        self.precision_floor = precision_floor

    # -- construction helper ------------------------------------------------

    def line(
        self,
        account: str,
        posting_date: str,
        *,
        debit: float = 0.0,
        credit: float = 0.0,
        rate: float = 1.0,
        party: str | None = None,
        party_type: str | None = None,
        voucher_type: str = "",
        voucher_no: str = "",
        against: str | None = None,
    ) -> GLEntry:
        """Build a :class:`GLEntry`. ``debit``/``credit`` are in the ACCOUNT's currency.

        The base layer is ``amount × rate`` (LAK per account-currency unit), stored
        explicitly. For a LAK account ``rate == 1.0`` and base == amount.
        """
        acct = self.accounts[account]
        return GLEntry(
            account=account,
            posting_date=posting_date,
            debit=debit * rate,
            credit=credit * rate,
            account_currency=acct.currency,
            debit_in_account_currency=debit,
            credit_in_account_currency=credit,
            transaction_currency=acct.currency,
            transaction_exchange_rate=rate,
            debit_in_transaction_currency=debit,
            credit_in_transaction_currency=credit,
            voucher_type=voucher_type,
            voucher_no=voucher_no,
            against=against,
            party_type=party_type,
            party=party,
        )

    # -- posting ------------------------------------------------------------

    def post_voucher(self, entries: list[GLEntry]) -> list[GLEntry]:
        """Validate + append a balanced double-entry voucher (returns the rows posted).

        Validates per entry — the account exists, is a **leaf** (not a Group), its
        ``account_currency`` matches the account, and a **party is present** for a
        Receivable/Payable account — then checks the base-currency double-entry balance:
        reject beyond ``tolerance``; auto-post a **round-off** entry when the residual is
        within tolerance but ≥ the precision floor.
        """
        if not entries:
            raise ValueError("a voucher must have at least one entry")
        for e in entries:
            self._validate_entry(e)

        residual = round(
            sum(e.debit for e in entries) - sum(e.credit for e in entries), 9
        )
        posted = list(entries)
        if abs(residual) > self.tolerance:
            raise ValueError(
                f"unbalanced voucher: base debit − credit = {residual} "
                f"exceeds tolerance {self.tolerance}"
            )
        if abs(residual) >= self.precision_floor:
            # a real rounding crumb → balance it to the round-off account, don't drop it
            ro = entries[0]
            posted.append(
                self.line(
                    self.round_off_account,
                    ro.posting_date,
                    credit=residual if residual > 0 else 0.0,
                    debit=-residual if residual < 0 else 0.0,
                    voucher_type=ro.voucher_type,
                    voucher_no=ro.voucher_no,
                    against="round-off",
                )
            )
        self.entries.extend(posted)
        return posted

    def _validate_entry(self, e: GLEntry) -> None:
        acct = self.accounts.get(e.account)
        if acct is None:
            raise ValueError(f"unknown account: {e.account!r}")
        if acct.is_group:
            raise ValueError(
                f"cannot post to a Group account: {e.account!r} (leaf-only)"
            )
        if e.account_currency != acct.currency:
            raise ValueError(
                f"currency mismatch for {e.account!r}: entry {e.account_currency!r} "
                f"!= account {acct.currency!r}"
            )
        if acct.party_required and not e.party:
            raise ValueError(
                f"a party is required for the Receivable/Payable account {e.account!r}"
            )

    # -- cancellation -------------------------------------------------------

    def cancel_voucher(self, voucher_no: str, posting_date: str) -> list[GLEntry]:
        """Cancel a voucher by posting **reversing** entries — never deletes a row.

        For each live entry of ``voucher_no``, append a mirror with debit↔credit swapped
        across **all** currency layers, dated at ``posting_date`` and flagged
        ``is_cancelled``. The originals remain; the voucher's net base settles to zero.
        """
        originals = [
            e for e in self.entries if e.voucher_no == voucher_no and not e.is_cancelled
        ]
        if not originals:
            raise ValueError(f"no live entries for voucher {voucher_no!r}")
        reversals = [
            replace(
                e,
                posting_date=posting_date,
                debit=e.credit,
                credit=e.debit,
                debit_in_account_currency=e.credit_in_account_currency,
                credit_in_account_currency=e.debit_in_account_currency,
                debit_in_transaction_currency=e.credit_in_transaction_currency,
                credit_in_transaction_currency=e.debit_in_transaction_currency,
                voucher_type="Cancellation",
                is_cancelled=True,
            )
            for e in originals
        ]
        self.entries.extend(reversals)
        return reversals

    # -- queries ------------------------------------------------------------

    def balance(self, account: str) -> float:
        """Net base-currency balance of an account (debit − credit)."""
        return round(
            sum(e.debit - e.credit for e in self.entries if e.account == account), 9
        )

    def voucher_net_base(self, voucher_no: str) -> float:
        """Net base of every row (live + reversing) tagged with ``voucher_no``."""
        return round(
            sum(e.debit - e.credit for e in self.entries if e.voucher_no == voucher_no),
            9,
        )


def seed_chart_of_accounts() -> dict[str, Account]:
    """A tiny 5-root COA with the leaf ledgers the coffee demo needs.

    Note the **separate per-currency** receivable/payable ledgers — "Debtors USD" vs the
    LAK creditors — because an account's currency is immutable (#267 §5).
    """
    accounts = [
        # Group roots (5) — never posted to directly.
        Account("Assets", "asset", BASE_CURRENCY, is_group=True),
        Account("Liabilities", "liability", BASE_CURRENCY, is_group=True),
        Account("Equity", "equity", BASE_CURRENCY, is_group=True),
        Account("Income", "income", BASE_CURRENCY, is_group=True),
        Account("Expenses", "expense", BASE_CURRENCY, is_group=True),
        # Leaf ledgers.
        Account("Inventory - Cherry", "asset", BASE_CURRENCY),
        Account("Inventory - Green", "asset", BASE_CURRENCY),
        Account("Cash - LAK", "asset", BASE_CURRENCY),
        Account("Cash - USD", "asset", "USD"),
        Account("Debtors USD", "asset", "USD", party_required=True),
        Account("Creditors LAK", "liability", BASE_CURRENCY, party_required=True),
        Account("Sales", "income", "USD"),
        Account("COGS", "expense", BASE_CURRENCY),
        Account("Processing Expense", "expense", BASE_CURRENCY),
        Account("Exchange Gain/Loss", "income", BASE_CURRENCY),
        Account("Round-Off", "expense", BASE_CURRENCY),
    ]
    return {a.name: a for a in accounts}
