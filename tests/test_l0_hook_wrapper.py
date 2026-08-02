"""Fail-closed tests for the PreToolUse wrapper script (issue #139).

`scripts/bst-pre-tool-use.sh` resolves a Python interpreter via the fallback
chain ``uv -> project .venv/bin/python -> python3`` and then execs
``python -m bst_coffee.l0.hook_gate``. The security-critical property: if NO
interpreter resolves, the wrapper must DENY (**exit 2**) — never exit 127 and
let Claude Code treat the non-2 exit as non-blocking, which makes the L0 gate
fail OPEN (issue #139).

Both tests invoke the wrapper as a real subprocess, exactly as Claude Code does.
The fail-closed test reproduces the exact fence condition that surfaced the bug:
``uv`` absent from bst-agent's PATH — so it proves fail-closed UNDER the fence,
not merely where ``uv`` happens to be on PATH.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

# Windows: skip the whole module — these cover the POSIX-only layer
# recorded in README's Platform support table (bash scripts, the exec bit,
# and POSIX file modes). Not xfail: on Windows the behaviour under test does
# not exist to be tested.
pytestmark = pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX-only: bash scripts / exec bit / POSIX file modes",
)

REPO_ROOT = Path(__file__).resolve().parent.parent
WRAPPER = REPO_ROOT / "scripts" / "bst-pre-tool-use.sh"

# bash is the wrapper's interpreter; invoke it by absolute path so an empty PATH
# in the fail-closed test can't make `bash` itself unresolvable.
BASH = "/bin/bash" if Path("/bin/bash").exists() else "/usr/bin/bash"

PAYLOAD = '{"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"git status"}}'


def _isolated_wrapper(tmp_path: Path, subdir: str) -> Path:
    """Copy the wrapper into an isolated scripts/ dir with no sibling .venv.

    The wrapper resolves the venv python as ``<scriptdir>/../.venv/bin/python``;
    copying it under a fresh tmp dir guarantees that candidate cannot resolve,
    so interpreter selection depends only on PATH.
    """
    scripts = tmp_path / subdir / "scripts"
    scripts.mkdir(parents=True)
    wrapper = scripts / "bst-pre-tool-use.sh"
    wrapper.write_bytes(WRAPPER.read_bytes())
    wrapper.chmod(0o755)
    return wrapper


def test_hook_fails_closed_without_interpreter(tmp_path: Path) -> None:
    """Stripped PATH + isolated dir → nothing resolves → exit 2 (fail CLOSED).

    Reproduces the #139 fence condition (``uv`` off PATH). With none of
    ``uv`` / ``.venv/bin/python`` / ``python3`` resolvable, the wrapper must
    exit 2 (DENY) — *not* 127, which Claude Code treats as non-blocking, making
    the L0 gate fail OPEN (the one property the layer must never lose).
    """
    wrapper = _isolated_wrapper(tmp_path, "failclosed")

    result = subprocess.run(
        [BASH, str(wrapper)],
        input=PAYLOAD,
        capture_output=True,
        text=True,
        env={"PATH": ""},  # empty PATH — no uv, no python3 resolvable
    )

    assert result.returncode == 2, (
        f"missing interpreter must fail CLOSED (exit 2); got {result.returncode} "
        f"— exit 127 means the gate fails OPEN. stderr={result.stderr!r}"
    )
    assert "FAIL-CLOSED" in result.stderr, (
        f"expected a loud BST L0 FAIL-CLOSED message on stderr; got {result.stderr!r}"
    )


@pytest.mark.parametrize("stub_exit", [0, 2])
def test_hook_delegates_when_interpreter_present(
    tmp_path: Path, stub_exit: int
) -> None:
    """python3 resolvable + stub hook_gate → the stub's exit code propagates.

    Proves the happy path is unchanged: when an interpreter resolves, the
    wrapper execs ``python -m bst_coffee.l0.hook_gate`` and preserves its exit
    code (allow 0, deny 2). A clean PATH holding only a ``python3`` symlink
    forces the python3 branch (``uv`` excluded), and PYTHONPATH points at a stub
    ``bst_coffee.l0.hook_gate`` that exits with ``stub_exit``.
    """
    real_python3 = shutil.which("python3")
    assert real_python3, "python3 must be available to run this test"

    base = tmp_path / f"case{stub_exit}"
    wrapper = _isolated_wrapper(base, "wrap")

    # Stub package: bst_coffee.l0.hook_gate that exits with the parametrized code.
    pylib = base / "pylib"
    pkg = pylib / "bst_coffee" / "l0"
    pkg.mkdir(parents=True)
    (pylib / "bst_coffee" / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "hook_gate.py").write_text(
        f"import sys\nsys.exit({stub_exit})\n", encoding="utf-8"
    )

    # Clean PATH with only a python3 symlink — excludes uv so the python3 branch runs.
    bin_dir = base / "bin"
    bin_dir.mkdir()
    (bin_dir / "python3").symlink_to(real_python3)

    result = subprocess.run(
        [BASH, str(wrapper)],
        input=PAYLOAD,
        capture_output=True,
        text=True,
        env={
            "PATH": str(bin_dir),
            "PYTHONPATH": str(pylib),
            "HOME": os.environ.get("HOME", ""),
        },
    )

    assert result.returncode == stub_exit, (
        f"wrapper must propagate hook_gate's exit code; expected {stub_exit}, "
        f"got {result.returncode}. stderr={result.stderr!r}"
    )


# --- issue #144: uv present-but-broken (managed Python missing/corrupt) -----
#
# #139 closed the case where `uv` is ABSENT from PATH. #144 closes the sibling:
# `uv` is on PATH but `uv run python …` exits non-2 (typically 1) because its
# managed Python is unavailable/corrupt. Without the pre-flight probe the
# wrapper would `exec uv run …`, propagate that non-2 exit, and Claude Code
# would treat it as non-blocking → the L0 gate fails OPEN (same doctrine
# violation as #139, different trigger).

# A fake `uv` whose every invocation — including the `uv run python -c ''`
# probe — exits 1 (the typical broken-managed-Python value), i.e. non-2. If the
# wrapper ever passed this through instead of failing closed, a test asserting
# the exact value 2 would catch it (a "non-zero" assertion would not).
_BROKEN_UV = "#!/bin/sh\n# Simulated broken uv managed Python: any invocation fails non-2.\nexit 1\n"


def _fake_broken_uv(bin_dir: Path) -> None:
    """Install a fake `uv` in ``bin_dir`` that fails non-2 on every invocation."""
    bin_dir.mkdir(parents=True, exist_ok=True)
    uv = bin_dir / "uv"
    uv.write_text(_BROKEN_UV, encoding="utf-8")
    uv.chmod(0o755)


def test_hook_fails_closed_when_uv_python_broken(tmp_path: Path) -> None:
    """uv on PATH but broken + no .venv + no python3 → exit 2 (fail CLOSED).

    The pre-flight probe (``uv run python -c ''``) fails, so the wrapper must
    fall through the chain; with no working interpreter anywhere it must DENY
    (**exact** exit 2) with a FAIL-CLOSED banner — never propagate the fake's
    non-2 exit, which Claude Code would treat as non-blocking (fails OPEN).
    """
    wrapper = _isolated_wrapper(tmp_path, "uvbroken")

    # PATH holds ONLY the broken uv — no python3, and the isolated dir has no .venv.
    bin_dir = tmp_path / "uvbroken" / "bin"
    _fake_broken_uv(bin_dir)

    result = subprocess.run(
        [BASH, str(wrapper)],
        input=PAYLOAD,
        capture_output=True,
        text=True,
        env={"PATH": str(bin_dir)},
    )

    assert result.returncode == 2, (
        f"broken uv managed Python with no fallback must fail CLOSED (exact exit 2); "
        f"got {result.returncode} — any non-2 (incl. the fake's 1) means the gate "
        f"fails OPEN. stderr={result.stderr!r}"
    )
    assert "FAIL-CLOSED" in result.stderr, (
        f"expected a loud BST L0 FAIL-CLOSED message on stderr; got {result.stderr!r}"
    )


@pytest.mark.parametrize("stub_exit", [0, 2])
def test_hook_falls_through_when_uv_python_broken(
    tmp_path: Path, stub_exit: int
) -> None:
    """Broken uv + working python3 + stub hook_gate → falls through, propagates exit.

    The probe fails on the broken uv, so the wrapper falls through to ``python3``
    (no ``.venv`` in the isolated dir) and execs the stub ``hook_gate``,
    propagating its 0/2 exit — proving fall-through is wired and does not get
    short-circuited by the broken uv branch.
    """
    real_python3 = shutil.which("python3")
    assert real_python3, "python3 must be available to run this test"

    base = tmp_path / f"case{stub_exit}"
    wrapper = _isolated_wrapper(base, "wrap")

    # Stub package: bst_coffee.l0.hook_gate that exits with the parametrized code.
    pylib = base / "pylib"
    pkg = pylib / "bst_coffee" / "l0"
    pkg.mkdir(parents=True)
    (pylib / "bst_coffee" / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "hook_gate.py").write_text(
        f"import sys\nsys.exit({stub_exit})\n", encoding="utf-8"
    )

    # PATH holds the broken uv AND a working python3 — the broken uv probe fails,
    # so the wrapper must fall through to python3.
    bin_dir = base / "wrap" / "bin"
    _fake_broken_uv(bin_dir)
    (bin_dir / "python3").symlink_to(real_python3)

    result = subprocess.run(
        [BASH, str(wrapper)],
        input=PAYLOAD,
        capture_output=True,
        text=True,
        env={
            "PATH": str(bin_dir),
            "PYTHONPATH": str(pylib),
            "HOME": os.environ.get("HOME", ""),
        },
    )

    assert result.returncode == stub_exit, (
        f"wrapper must fall through broken uv to python3 and propagate hook_gate's "
        f"exit; expected {stub_exit}, got {result.returncode}. stderr={result.stderr!r}"
    )
