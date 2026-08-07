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

**Both are parametrized over whatever `pyproject.toml` currently declares, and
that is a hole one level up (#442).** The same commit that broke `bst-coffee`
deleted `bst-pipeline`, `bst-maw-drive` and `bst-maw-memory` outright. A script
deleted from the declaration is a script these checks stop checking — they prove
the declaration is internally *consistent*, never that it is *complete*, so all
three vanished for six weeks in a green suite. `_SHIPPED` below is the floor
that closes it: an explicit list of what this package promises, compared against
what it declares.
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

from bst_coffee.memory.cli import main

REPO_ROOT = Path(__file__).resolve().parents[1]


def _declared_scripts() -> dict[str, str]:
    with (REPO_ROOT / "pyproject.toml").open("rb") as handle:
        return dict(tomllib.load(handle)["project"].get("scripts", {}))


#: Every command this package ships, its target, and **why it ships** — the
#: reason is the point. A bare list of names is something a future wholesale
#: rewrite of `pyproject.toml` can be "cleaned up" against without anyone knowing
#: what was lost; a reason makes deleting a line a decision someone has to argue
#: for. All four were declared before `50f6e97`; three were dropped in a
#: concurrency PR that had no business touching this file.
_SHIPPED: dict[str, tuple[str, str]] = {
    "bst-pipeline": (
        "bst_coffee.__main__:main",
        "Batch entry to the cost pipeline: one CSV of green-coffee rows in, "
        "JSONL run events + a summary line out. The M8 deliverable (#111).",
    ),
    "bst-coffee": (
        "bst_coffee.cli:main",
        "The product's front door — report / quote / breakeven / status. Named "
        "throughout README and docs/usage as the command a new user types.",
    ),
    "bst-maw-drive": (
        "bst_coffee.maw.drive_cli:main",
        "The supervised drive console for the self-driving loop (OS-2, #234). "
        "Named as a shipped command in six governance documents, which promised "
        "a command that did not exist for the whole time it was missing.",
    ),
    "bst-maw-memory": (
        "bst_coffee.memory.cli:main",
        "Search over the git-native memory (#243, Phase 2.1). The only way to "
        "query memory.md without importing the package by hand.",
    ),
}


def _shipped_but_undeclared(declared: dict[str, str]) -> list[str]:
    """Names `_SHIPPED` promises that `declared` does not offer.

    Split out from the assertion so the floor's *logic* can be driven with a
    synthetic declaration — see `test_a_removed_console_script_fails_the_floor`.
    Without that, this file would assert the floor holds on a tree where it
    happens to hold, and never that it can fail. That is precisely the shape of
    the checks it replaces.
    """
    return sorted(name for name in _SHIPPED if name not in declared)


def test_there_is_at_least_one_console_script() -> None:
    """A floor, so the parametrized checks cannot pass by having nothing to check."""
    assert _declared_scripts(), "pyproject declares no [project.scripts]"


def test_all_four_console_scripts_are_declared() -> None:
    """`pyproject.toml` must declare every command this package promises.

    The parametrized checks below iterate over the declaration, so they cannot
    see a deletion. This one compares the declaration against a list written
    down independently of it, which is the only way a *missing* entry is
    visible at all.
    """
    declared = _declared_scripts()
    missing = _shipped_but_undeclared(declared)
    assert not missing, (
        f"[project.scripts] no longer declares {missing}. These are shipped "
        f"commands — users and docs reference them, and deleting the "
        f"declaration unships them silently. Reasons they exist:\n  "
        + "\n  ".join(f"{name}: {_SHIPPED[name][1]}" for name in missing)
    )
    retargeted = {
        name: (declared[name], target)
        for name, (target, _why) in _SHIPPED.items()
        if declared[name] != target
    }
    assert not retargeted, (
        "a shipped command points somewhere new; if that is deliberate, update "
        f"_SHIPPED in the same change: {retargeted}"
    )


def test_a_removed_console_script_fails_the_floor() -> None:
    """The floor must be able to fail — demonstrated on a synthetic declaration.

    `50f6e97` is replayed here: take the real four, delete three, keep the one
    that stayed. A check that only ever runs against a healthy tree is not
    evidence of anything, and this repo has shipped that mistake twice (W6
    parametrized on the one octal that was correct; AGENTS.md:67 naming a test
    that did not exist).
    """
    healthy = {name: target for name, (target, _why) in _SHIPPED.items()}
    assert _shipped_but_undeclared(healthy) == []

    after_50f6e97 = {"bst-coffee": "bst_coffee.cli:main"}
    assert _shipped_but_undeclared(after_50f6e97) == [
        "bst-maw-drive",
        "bst-maw-memory",
        "bst-pipeline",
    ]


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


def test_memory_cli_search_runs_through_main(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`bst_coffee.memory.cli:main` does its job when driven with argv.

    Lives here rather than in a file of its own because it is the same claim as
    everything above — the difference between "the target resolves" and "the
    command works". `--help` proves argparse is wired; this proves the thing
    behind it reads memory.md, ranks it and prints hits.

    Before #442 this module had **zero** real coverage: 989 tests passed over a
    repo where `src/bst_coffee/memory/cli.py` appeared in `tests/` only inside
    scope-guard `expected` file lists — named as a path, never imported, never
    called. It shipped no entry point either, so nothing in the suite or the
    packaging touched it. It worked, which is why nobody noticed.
    """
    exit_code = main(["search", "memory", "--limit", "2"])
    assert exit_code == 0

    out = capsys.readouterr().out
    assert out.startswith("2 hit(s):"), f"expected a ranked header, got: {out[:200]!r}"

    # `_format` writes score / name / type, then desc, then link — three lines a
    # hit. Two hits under `--limit 2` is the limit being honoured, not a
    # coincidence of however much memory.md happens to hold.
    assert len(out.rstrip().splitlines()) == 1 + 2 * 3

    # A narrower limit must actually narrow, so the assertion above is measuring
    # the flag rather than a corpus that only ever had two matches.
    assert main(["search", "memory", "--limit", "1"]) == 0
    assert capsys.readouterr().out.startswith("1 hit(s):")
