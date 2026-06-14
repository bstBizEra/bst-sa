"""Coffee landed-cost calculator: USD ICO price → LAK landed cost.

Two landed-cost models coexist (back-compat by design):

- **Legacy** — the flat ``price_usd * rate * LANDED_MULTIPLIER`` (a lumped 15% fee),
  reached when ``calculate_lak_cost`` is called with ``rates=None``. Kept exact so
  every existing caller / ISSUE-001 test is byte-identical.
- **Itemized** (#220) — the configurable FOB → +freight → +insurance = CIF → +duty
  → +VAT → +handling stack in :func:`landed_cost_usd` over a frozen
  :class:`LandedRates`. Opt-in via the ``rates`` param; the CLI ``report`` builds
  the founder-confirmed defaults so its flagless output is itemized.

Pure core: the itemized formula is a total, deterministic function over (price,
rates) — no FX, no IO. FX and flags live in the shell.
"""

from __future__ import annotations

from dataclasses import dataclass, fields

from bst_coffee import exchange_rate as _exchange_rate

LANDED_MULTIPLIER: float = 1.15

# Founder-confirmed Lao landed-cost defaults — documented ESTIMATES, fully
# overridable (CLI flags / a custom LandedRates). Type-independent components:
DEFAULT_VAT_PCT: float = 0.10        # Laos VAT, fraction of duty-paid
DEFAULT_FREIGHT_USD: float = 0.30    # land freight, USD/kg
DEFAULT_INSURANCE_PCT: float = 0.01  # fraction of FOB+freight
DEFAULT_HANDLING_USD: float = 0.10   # flat handling/clearance, USD/kg
# Customs duty default per coffee type — roasted carries a higher tariff than
# green and is a labeled ESTIMATE (confirm later); both overridable via --duty-pct.
DEFAULT_DUTY_BY_TYPE: dict[str, float] = {"green": 0.05, "roasted": 0.20}


@dataclass(frozen=True)
class LandedRates:
    """Itemized landed-cost rate config (USD/kg flats + fractional rates).

    The dual-nature components (freight, handling) carry **both** a flat ``_usd``
    field and a fractional ``_pct`` field, both default ``0.0``, and their
    contribution is the **sum** — a superset model with no per-component mode flag
    (an unused component is simply ``0``). Pure-``_pct`` components (insurance,
    duty, VAT) carry only a fraction. Each ``_pct`` base is pinned (see field
    comments) so the stack is non-circular.

    Validated once in ``__post_init__``: every field ``>= 0`` and every ``_pct`` in
    ``[0, 1)`` (which also catches the classic ``--duty-pct 10`` unit error) —
    ``ValueError`` otherwise.
    """

    freight_usd: float = 0.0       # flat freight, USD/kg
    freight_pct: float = 0.0       # fraction of FOB
    insurance_pct: float = 0.0     # fraction of (FOB + freight)
    duty_pct: float = 0.0          # fraction of CIF
    vat_pct: float = 0.0           # fraction of duty-paid
    handling_usd: float = 0.0      # flat handling/clearance, USD/kg
    handling_pct: float = 0.0      # fraction of (duty-paid + VAT)

    def __post_init__(self) -> None:
        for f in fields(self):
            value = getattr(self, f.name)
            if value < 0:
                raise ValueError(f"{f.name} must be non-negative")
            if f.name.endswith("_pct") and value >= 1:
                raise ValueError(f"{f.name} must be in [0, 1)")


def default_landed_rates(coffee_type: str = "green") -> LandedRates:
    """Build the founder-confirmed default :class:`LandedRates` for a coffee type.

    Duty is selected from :data:`DEFAULT_DUTY_BY_TYPE` (``green`` 0.05 / ``roasted``
    0.20 — roasted is a labeled estimate); VAT / freight / insurance / handling are
    the type-independent confirmed defaults. Every value is overridable. Raises
    ``KeyError`` on an unknown ``coffee_type``.
    """
    return LandedRates(
        freight_usd=DEFAULT_FREIGHT_USD,
        insurance_pct=DEFAULT_INSURANCE_PCT,
        duty_pct=DEFAULT_DUTY_BY_TYPE[coffee_type],
        vat_pct=DEFAULT_VAT_PCT,
        handling_usd=DEFAULT_HANDLING_USD,
    )


def landed_breakdown(fob_usd: float, rates: LandedRates) -> dict:
    """Return the per-component landed-cost breakdown (USD/kg) — pure, transparency only.

    Keys (all USD/kg): ``fob``, ``freight``, ``insurance``, ``cif``, ``duty``,
    ``duty_paid``, ``vat``, ``handling``, ``landed``. Follows the pinned stack order
    — **CIF is formed before duty; VAT compounds on duty-paid, not CIF; handling is
    last**. Does NOT touch the CSV. ``fob_usd >= 0`` else ``ValueError``. No FX/IO.
    """
    if fob_usd < 0:
        raise ValueError("fob_usd must be non-negative")
    freight = rates.freight_usd + rates.freight_pct * fob_usd
    subtotal1 = fob_usd + freight
    insurance = rates.insurance_pct * subtotal1
    cif = subtotal1 + insurance
    duty = rates.duty_pct * cif
    duty_paid = cif + duty
    vat = rates.vat_pct * duty_paid
    handling = rates.handling_usd + rates.handling_pct * (duty_paid + vat)
    landed = duty_paid + vat + handling
    return {
        "fob": fob_usd,
        "freight": freight,
        "insurance": insurance,
        "cif": cif,
        "duty": duty,
        "duty_paid": duty_paid,
        "vat": vat,
        "handling": handling,
        "landed": landed,
    }


def landed_cost_usd(fob_usd: float, rates: LandedRates) -> float:
    """Return the itemized landed cost (USD/kg) for an FOB price — pure, no FX/IO.

    Thin wrapper over :func:`landed_breakdown` (single source of the stack math) —
    returns its ``landed`` component. ``fob_usd >= 0`` else ``ValueError``.
    """
    return landed_breakdown(fob_usd, rates)["landed"]


def calculate_lak_cost(
    price_usd: float,
    exchange_rate: float | None = None,
    rates: LandedRates | None = None,
) -> float:
    """Return the LAK landed cost for an ICO price in USD.

    ``price_usd`` must be non-negative (``ValueError`` otherwise). When
    ``exchange_rate`` is ``None``, delegate to
    :func:`bst_coffee.exchange_rate.get_usd_lak_rate` (timeout / non-positive /
    ``None`` fallback to ``LAST_KNOWN_RATE``). With ``rates=None`` (every existing
    caller) the result is the **legacy** ``price_usd * rate * LANDED_MULTIPLIER``,
    byte-identical to before; with a :class:`LandedRates` it is the **itemized**
    ``landed_cost_usd(price_usd, rates) * rate``. Always returns ``float >= 0``.
    """
    if price_usd < 0:
        raise ValueError("price_usd must be non-negative")
    rate = exchange_rate if exchange_rate is not None else _exchange_rate.get_usd_lak_rate()
    if rates is None:
        return price_usd * rate * LANDED_MULTIPLIER
    return landed_cost_usd(price_usd, rates) * rate
