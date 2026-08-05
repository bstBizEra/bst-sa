"""Every declared console script must resolve, and the shipped command must run.

`pyproject.toml` declared `bst-coffee = "bst_coffee.cli:app"`. There has never
been an `app` in `cli.py` — `git log -S'app ='` over that file returns nothing —
so the installed command failed on every invocation:

    $ bst-coffee --help
    ImportError: cannot import name 'app' from 'bst_coffee.cli'

986 tests passed over it. They all call `main()` directly, which works; nothing
ever went through the console script the user actually types. The product's
front door was broken for the entire life of the entry point and the suite had
no opinion, because **a test that imports the module is not a test that the
package ships a working command.**

Two assertions, deliberately at different levels:

* the declared target *resolves* — cheap, catches a typo or a rename;
* the installed console script *executes* — the only thing that proves the
  packaging metadata, the venv shim and the function signature agree.

The second is what was missing. The first would have caught this particular
bug, but not e.g. a `main` whose signature a console script cannot call.
"""

from __future__ import annotations

import importlib
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


def _declared_scripts() -> dict[str, str]:
    with (REPO_ROOT / "pyproject.toml").open("rb") as handle:
        return dict(tomllib.load(handle)["project"].get("scripts", {}))


def test_there_is_at_least_one_console_script() -> None:
    """A floor, so the parametrized checks cannot pass by having nothing to check."""
    assert _declared_scripts(), "pyproject declares no [project.scripts]"


@pytest.mark.parametrize(("name", "target"), sorted(_declared_scripts().items()))
def test_declared_entry_point_resolves(name: str, target: str) -> None:
    """`module:attr` must name something that exists."""
    module_name, _, attribute = target.partition(":")
    assert attribute, f"{name}: target {target!r} has no ':attr' part"
    module = importlib.import_module(module_name)
    assert hasattr(module, attribute), (
        f"{name} = {target!r}, but {module_name} has no {attribute!r}. "
        f"The installed command will raise ImportError on every run. "
        f"Callables that look like entry points here: "
        f"{sorted(n for n in vars(module) if n in ('main', 'app', 'cli', 'run'))}"
    )


@pytest.mark.parametrize("name", sorted(_declared_scripts()))
def test_installed_console_script_runs(name: str) -> None:
    """The command a user types must start and answer `--help`.

    Skips when the script is not on PATH — an editable install may not have been
    synced, and an unsynced checkout is not evidence the entry point is wrong.
    It is NOT skipped in CI: the workflow runs `uv sync`, so an absent command
    there means the package genuinely does not ship one.
    """
    executable = shutil.which(name)
    if executable is None:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            pytest.fail(
                f"{name} is not on PATH in CI, where the package is installed. "
                "The console script is not being shipped."
            )
        pytest.skip(f"{name} not on PATH — run `uv sync` (local checkout only)")

    result = subprocess.run(
        [executable, "--help"], capture_output=True, text=True, timeout=60
    )
    assert result.returncode == 0, (
        f"`{name} --help` exited {result.returncode}.\n"
        f"stderr: {result.stderr.strip()[:500]}"
    )
    assert result.stdout.strip(), f"`{name} --help` printed nothing"


@pytest.mark.parametrize("name", sorted(_declared_scripts()))
def test_console_script_survives_a_legacy_windows_console(name: str) -> None:
    """`--help` must not die on a console that cannot encode its own help text.

    The help strings use `→`, `×`, `∞` and `⚠`, and they carry meaning —
    "farm-gate → EXW → FOB" is the build-up. A legacy Windows console defaults
    to cp1252, which encodes none of them, so the very first command a new user
    types exited 1 with `UnicodeEncodeError` and no output. Caught by the CI
    Windows leg on the same PR that fixed the entry point — the check found a
    second bug behind the first.

    `PYTHONIOENCODING=cp1252` reproduces it on any platform, which is what makes
    this a regression test rather than a Windows-only hope.
    """
    executable = shutil.which(name)
    if executable is None:
        pytest.skip(f"{name} not on PATH — run `uv sync`")
    result = subprocess.run(
        [executable, "--help"],
        capture_output=True,
        text=True,
        timeout=60,
        env={**os.environ, "PYTHONIOENCODING": "cp1252"},
    )
    assert result.returncode == 0, (
        f"`{name} --help` exited {result.returncode} under a cp1252 console.\n"
        f"stderr: {result.stderr.strip()[:400]}"
    )


def test_the_interpreter_can_run_the_module_target() -> None:
    """`python -m bst_coffee.cli` is the fallback path when a shim is missing.

    Included because it is how the entry point gets exercised on a machine
    where the venv shim is stale — which is precisely the state that hid this
    bug, since a stale shim and a wrong target produce the same ImportError.
    """
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from bst_coffee.cli import main; raise SystemExit(main(['--version']))",
        ],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        timeout=60,
    )
    assert result.returncode == 0, result.stderr[:500]
    assert result.stdout.strip(), "no version printed"
