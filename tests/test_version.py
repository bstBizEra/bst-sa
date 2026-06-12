"""Tests for the ``bst_coffee.__version__`` package-version accessor (#188).

The accessor surfaces the installed distribution metadata version (sourced from
``pyproject.toml`` at build time) as a single source of truth. These tests prove
the three acceptance criteria without ever hardcoding the version string, so they
never need editing on a bump.
"""

from __future__ import annotations

import importlib.metadata
import re

import bst_coffee
import bst_coffee.maw


def test_version_matches_metadata() -> None:
    """AC1: ``__version__`` is sourced from installed package metadata.

    Single source of truth — equals ``importlib.metadata.version("bst_coffee")``
    (which derives from ``pyproject.toml``), never a hardcoded duplicate.
    """
    assert bst_coffee.__version__ == importlib.metadata.version("bst_coffee")


def test_version_exported() -> None:
    """AC2: ``__version__`` is exported from the package and listed in ``__all__``."""
    assert hasattr(bst_coffee, "__version__")
    assert "__version__" in bst_coffee.__all__


def test_version_is_semver_shaped() -> None:
    """AC3: ``__version__`` is a non-empty ``str`` of ``X.Y.Z`` SemVer shape.

    A regex shape check (anchored on the numeric core only) — NOT a hardcoded
    value — so it tolerates any bump and pre-1.0 ``0.Y.Z`` releases.
    """
    v = bst_coffee.__version__
    assert isinstance(v, str)
    assert v
    assert re.match(r"^\d+\.\d+\.\d+", v), f"not SemVer-shaped: {v!r}"


def test_maw_version_reexport() -> None:
    """#197: ``bst_coffee.maw`` re-exports the parent ``__version__`` for parity.

    A re-export from the parent package (single source of truth), *not* an
    independent metadata lookup — so the value is identical to the parent's and
    the name is advertised in the subpackage's ``__all__``.
    """
    assert bst_coffee.maw.__version__ == bst_coffee.__version__
    assert "__version__" in bst_coffee.maw.__all__
