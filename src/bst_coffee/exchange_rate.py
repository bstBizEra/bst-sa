"""USD→LAK exchange-rate provider with last-known fallback."""

from __future__ import annotations

from collections.abc import Callable

LAST_KNOWN_RATE: float = 21500.0


def get_usd_lak_rate(fetcher: Callable[[], float] | None = None) -> float:
    """Return the current USD→LAK rate.

    If ``fetcher`` raises, returns a non-positive value, or returns ``None``,
    falls back to ``LAST_KNOWN_RATE``. With no fetcher, returns the default.
    Always returns ``float > 0``.
    """
    if fetcher is None:
        return LAST_KNOWN_RATE
    try:
        rate = fetcher()
    except Exception:  # noqa: BLE001  # contract: any fetcher failure falls back to LAST_KNOWN_RATE
        return LAST_KNOWN_RATE
    if rate is None or not isinstance(rate, (int, float)) or rate <= 0:
        return LAST_KNOWN_RATE
    return float(rate)
