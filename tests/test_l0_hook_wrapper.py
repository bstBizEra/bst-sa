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
def test_hook_delegates_when_interpreter_present(tmp_path: Path, stub_exit: int) -> None:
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
    (pylib / "bst_coffee" / "__init__.py").write_text("")
    (pkg / "__init__.py").write_text("")
    (pkg / "hook_gate.py").write_text(f"import sys\nsys.exit({stub_exit})\n")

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
