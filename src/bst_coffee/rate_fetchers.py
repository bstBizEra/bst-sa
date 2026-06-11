"""Live USD→LAK rate fetchers (issue #127). One provider: BCEL.

Fetchers RAISE on any failure — fallback to LAST_KNOWN_RATE is the
caller's job via :func:`bst_coffee.exchange_rate.get_usd_lak_rate`.
"""

from __future__ import annotations

import re
import urllib.request

BCEL_URL = "https://www.bcel.com.la/bcel/exchange-rate.html?lang=en"

# First USD row's "Sell Rates" cell. Sell side is correct for costing
# USD-priced goods in LAK (the bank sells you USD).
_USD_SELL_RE = re.compile(
    r'USD.*?data-title="Sell Rates"[^>]*>\s*([\d,]+(?:\.\d+)?)',
    re.DOTALL,
)


def bcel_fetcher(timeout: float = 5.0) -> float:
    """Fetch the current USD→LAK sell rate from BCEL.

    Raises on HTTP error, timeout, or unparseable response — never
    returns a guess.
    """
    with urllib.request.urlopen(BCEL_URL, timeout=timeout) as resp:
        body = resp.read().decode("utf-8", errors="replace")
    match = _USD_SELL_RE.search(body)
    if match is None:
        raise ValueError("BCEL page had no parseable USD Sell Rates cell")
    rate = float(match.group(1).replace(",", ""))
    if rate <= 0:
        raise ValueError(f"BCEL returned non-positive rate: {rate}")
    return rate
