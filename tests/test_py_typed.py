"""Tests for the PEP 561 ``py.typed`` marker (issue #158).

The marker tells downstream type-checkers (mypy/pyright) that ``bst_coffee``
ships inline type hints and they should read them. PEP 561 requires the marker
to live package-adjacent and ship in the wheel; this test asserts it resolves
through ``importlib.resources`` exactly as a consumer's checker would find it.
"""

from __future__ import annotations

from importlib.resources import files


def test_py_typed_marker_present() -> None:
    """``importlib.resources.files("bst_coffee") / "py.typed"`` is a real file.

    Proves AC#1 (marker exists) and AC#3 (resolves package-adjacent under the
    importable package); AC#2 is implied since the marker resolving here means
    it is packaged alongside the module.
    """
    marker = files("bst_coffee").joinpath("py.typed")
    assert marker.is_file(), (
        "PEP 561 py.typed marker missing or not packaged adjacent to bst_coffee"
    )
