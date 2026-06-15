"""Tests for #127 BCEL rate fetcher + --live-rate CLI flag. Mock-only — no live network."""

from __future__ import annotations

import csv
import io
import urllib.error
from pathlib import Path

import pytest

import bst_coffee.rate_fetchers as rate_fetchers
from bst_coffee.cli import main
from bst_coffee.coffee_cost import calculate_lak_cost, default_landed_rates
from bst_coffee.rate_fetchers import bcel_fetcher


@pytest.fixture(autouse=True)
def _isolate_cwd(tmp_path: Path, monkeypatch) -> None:
    """Isolate the --live-rate report CLI tests from ambient machine state.

    #222 — tmp cwd so a stray ./bst-coffee.toml can't leak. #226 — point
    $XDG_CACHE_HOME at a fresh EMPTY tmp dir so the FX cache starts as a **miss**
    → --live-rate still fetches (the existing assertions hold) and the real
    ~/.cache is never touched.
    """
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg-cache"))


# Captured from the real BCEL page 2026-06-11 (structure-faithful snippet).
BCEL_FIXTURE = """
<tr>
    <td data-title="Countries" align="left"><img src="resources/imgs/flag/USD.png" class="ccy-logo"/></td>
    <td data-title="Currency Code" align="left">USD 1-20 </td>
    <td data-title="NOTE" align="right" >21,833</td>
    <td data-title="BILL" align="right" >21,834</td>
    <td data-title="EFT" align="right" >21,836</td>
    <td data-title="Sell Rates" align="right" >22,141</td>
</tr>
"""


class _FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def test_bcel_fetcher_parses_fixture(monkeypatch) -> None:
    """Real captured snippet → 22141.0."""
    monkeypatch.setattr(
        rate_fetchers.urllib.request,
        "urlopen",
        lambda url, timeout: _FakeResponse(BCEL_FIXTURE.encode()),
    )
    assert bcel_fetcher() == 22141.0


def test_bcel_fetcher_raises_on_timeout(monkeypatch) -> None:
    """urlopen raising URLError propagates — no swallow, no guess."""

    def boom(url, timeout):
        raise urllib.error.URLError("timed out")

    monkeypatch.setattr(rate_fetchers.urllib.request, "urlopen", boom)
    with pytest.raises(urllib.error.URLError):
        bcel_fetcher()


def test_bcel_fetcher_raises_on_garbage(monkeypatch) -> None:
    """Body without a USD Sell Rates cell → ValueError."""
    monkeypatch.setattr(
        rate_fetchers.urllib.request,
        "urlopen",
        lambda url, timeout: _FakeResponse(b"<html>maintenance</html>"),
    )
    with pytest.raises(ValueError, match="Sell Rates"):
        bcel_fetcher()


def _csv_in(tmp_path: Path) -> Path:
    p = tmp_path / "in.csv"
    p.write_text("price_usd,origin\n2.0,Laos\n")
    return p


def _lak_cost(out: Path) -> float:
    with open(out, newline="") as fh:
        return float(next(csv.DictReader(fh))["lak_cost"])


def test_live_rate_flag_fallback_warns(tmp_path: Path, monkeypatch, capsys) -> None:
    """Fetcher raises → exit 0, Warning on stderr, rate falls back to 21500."""

    def boom(timeout: float = 5.0) -> float:
        raise urllib.error.URLError("down")

    monkeypatch.setattr("bst_coffee.cli.bcel_fetcher", boom)
    out = tmp_path / "out.csv"
    code = main(
        ["report", "--in", str(_csv_in(tmp_path)), "--out", str(out), "--live-rate"]
    )
    assert code == 0
    assert (
        "Warning: live rate unavailable, using last-known 21500.0"
        in capsys.readouterr().err
    )
    # #220: flagless `report` now uses the itemized GREEN default (not ×1.15); this
    # test pins the FX fallback (21500), so compute the expected lak_cost via the model.
    assert _lak_cost(out) == pytest.approx(
        calculate_lak_cost(2.0, 21500.0, default_landed_rates("green"))
    )


def test_live_rate_flag_uses_fetched(tmp_path: Path, monkeypatch) -> None:
    """Fetcher returns 21850.0 → that FX rate drives the itemized GREEN landed cost (#220)."""
    monkeypatch.setattr("bst_coffee.cli.bcel_fetcher", lambda timeout=5.0: 21850.0)
    out = tmp_path / "out.csv"
    assert (
        main(
            ["report", "--in", str(_csv_in(tmp_path)), "--out", str(out), "--live-rate"]
        )
        == 0
    )
    assert _lak_cost(out) == pytest.approx(
        calculate_lak_cost(2.0, 21850.0, default_landed_rates("green"))
    )
