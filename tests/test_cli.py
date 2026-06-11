"""Tests for M8 CLI entry point — python -m bst_coffee (issue #111)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def _run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "bst_coffee", *args],
        capture_output=True,
        text=True,
        check=False,
    )


def _csv(tmp_path: Path, lines: list[str]) -> Path:
    p = tmp_path / "prices.csv"
    p.write_text("\n".join(lines))
    return p


def test_cli_success(tmp_path: Path) -> None:
    """Valid 2-row CSV → exit 0, summary on stdout."""
    csv_file = _csv(tmp_path, [
        "price_usd,origin,date",
        "100.0,Colombia,2024-01-01",
        "200.0,Ethiopia,2024-01-02",
    ])
    result = _run_cli(str(csv_file))
    assert result.returncode == 0
    assert "Processed 2 rows. 0 failed." in result.stdout


def test_cli_no_args() -> None:
    """No csv_path → exit 2, usage hint on stderr."""
    result = _run_cli()
    assert result.returncode == 2
    assert "usage" in result.stderr


def test_cli_missing_file(tmp_path: Path) -> None:
    """Non-existent path → exit 2."""
    result = _run_cli(str(tmp_path / "missing.csv"))
    assert result.returncode == 2


def test_cli_partial_failure(tmp_path: Path) -> None:
    """1 good + 1 bad row → exit 1, failure count on stdout."""
    csv_file = _csv(tmp_path, [
        "price_usd,origin,date",
        "100.0,Colombia,2024-01-01",
        "oops,Mars,2024-01-02",
    ])
    result = _run_cli(str(csv_file))
    assert result.returncode == 1
    assert "1 failed" in result.stdout
