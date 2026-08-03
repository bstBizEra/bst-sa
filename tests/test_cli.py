"""Tests for M8 CLI entry point — python -m bst_coffee (issue #111).

Also covers `bst-coffee --version` from `bst_coffee.cli:main` (issue #130).
"""

from __future__ import annotations

import importlib.metadata
import subprocess
import sys
from pathlib import Path

import pytest

from bst_coffee.cli import main as cli_main


def _run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "bst_coffee", *args],
        capture_output=True,
        text=True,
        check=False,
    )


def _csv(tmp_path: Path, lines: list[str]) -> Path:
    p = tmp_path / "prices.csv"
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


def test_cli_success(tmp_path: Path) -> None:
    """Valid 2-row CSV → exit 0, summary on stdout."""
    csv_file = _csv(
        tmp_path,
        [
            "price_usd,origin,date",
            "100.0,Colombia,2024-01-01",
            "200.0,Ethiopia,2024-01-02",
        ],
    )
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
    csv_file = _csv(
        tmp_path,
        [
            "price_usd,origin,date",
            "100.0,Colombia,2024-01-01",
            "oops,Mars,2024-01-02",
        ],
    )
    result = _run_cli(str(csv_file))
    assert result.returncode == 1
    assert "1 failed" in result.stdout


# --- issue #130: bst-coffee --version (top-level argparse version action) ---


def test_version_flag_exits_0() -> None:
    """`bst-coffee --version` raises SystemExit(0)."""
    with pytest.raises(SystemExit) as exc:
        cli_main(["--version"])
    assert exc.value.code == 0


def test_version_matches_metadata(capsys: pytest.CaptureFixture[str]) -> None:
    """Captured stdout equals importlib.metadata.version('bst_coffee')."""
    with pytest.raises(SystemExit):
        cli_main(["--version"])
    out = capsys.readouterr().out
    assert out.strip() == importlib.metadata.version("bst_coffee")
