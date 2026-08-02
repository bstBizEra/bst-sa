"""Subprocess tests for scripts/refresh-role-tokens.sh (#232) — mocked mints, no network.

Mirrors the test_gh_shim.py isolation pattern: the role-list / mint commands / keys
dir / log path are env-overridable, so we run the REAL wrapper against tmp MOCK
mints (small scripts recording their argv + emitting a sentinel "token" on stdout)
with no live gh, no real keys, no network.
"""

from __future__ import annotations

import os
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
SCRIPT = REPO_ROOT / "scripts" / "refresh-role-tokens.sh"

# Role mint mock: records its arg, emits a stdout sentinel the wrapper must DISCARD
# (role-token.sh self-writes its file; its stdout echo must not leak), exits 1 only
# for FAIL_ROLE.
_ROLE_MOCK = (
    "#!/bin/sh\n"
    'echo "role:$1" >> "$ARGV_FILE"\n'
    'echo "ROLE_STDOUT_SENTINEL"\n'
    '[ "$1" = "${FAIL_ROLE:-__none__}" ] && exit 1\n'
    "exit 0\n"
)
# Broker mint mock: records, emits the "token" on stdout (→ _mint_to → dest file),
# exits 1 only when FAIL_BROKER=1.
_BROKER_MOCK = (
    "#!/bin/sh\n"
    'echo "broker" >> "$ARGV_FILE"\n'
    'echo "BROKER_TOKEN_SENTINEL"\n'
    '[ "${FAIL_BROKER:-0}" = "1" ] && exit 1\n'
    "exit 0\n"
)


def _mock(tmp_path: Path, name: str, body: str) -> Path:
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    p.chmod(0o755)
    return p


def _run(
    tmp_path: Path,
    *,
    roles: str | None = None,
    fail_role: str | None = None,
    fail_broker: bool = False,
):
    keys = tmp_path / "keys"
    keys.mkdir()
    argv = tmp_path / "argv.txt"
    log = tmp_path / "refresh.log"
    env = {
        **os.environ,
        "BST_ROLE_TOKEN_CMD": str(_mock(tmp_path, "role-mock.sh", _ROLE_MOCK)),
        "BST_BROKER_MINT_CMD": str(_mock(tmp_path, "broker-mock.sh", _BROKER_MOCK)),
        "BST_KEYS_DIR": str(keys),
        "BST_ROLE_TOKEN_LOG": str(log),
        "ARGV_FILE": str(argv),
        "FAIL_ROLE": fail_role or "__none__",
        "FAIL_BROKER": "1" if fail_broker else "0",
    }
    if roles is None:
        env.pop("BST_ROLES", None)  # exercise the real default
    else:
        env["BST_ROLES"] = roles
    result = subprocess.run(
        ["bash", str(SCRIPT)], capture_output=True, text=True, env=env
    )
    argv_lines = argv.read_text(encoding="utf-8").splitlines() if argv.exists() else []
    log_text = log.read_text(encoding="utf-8") if log.exists() else ""
    return result, argv_lines, log_text, keys / ".gh-token"


def test_all_roles_and_broker_called_once(tmp_path: Path) -> None:
    """(1)+(2): each role minted once with its arg + broker once; exit 0 all-succeed."""
    result, argv, _log, _broker = _run(tmp_path)
    assert result.returncode == 0
    assert argv.count("role:archi") == 1
    assert argv.count("role:engin") == 1
    assert argv.count("role:rev") == 1
    assert argv.count("broker") == 1


def test_one_role_failure_others_attempted_and_nonzero(tmp_path: Path) -> None:
    """(3): one role fails → exit non-zero, but the other three are still attempted."""
    result, argv, log_text, _broker = _run(tmp_path, fail_role="engin")
    assert result.returncode != 0
    assert "role:archi" in argv and "role:engin" in argv and "role:rev" in argv
    assert "broker" in argv  # broker still attempted after a role failure
    assert (
        "engin FAIL" in log_text and "archi OK" in log_text and "broker OK" in log_text
    )


def test_broker_failure_nonzero_nothing_persisted(tmp_path: Path) -> None:
    """A broker mint failure → exit non-zero, and no broker file is written."""
    result, _argv, log_text, broker_file = _run(tmp_path, fail_broker=True)
    assert result.returncode != 0
    assert "broker FAIL" in log_text
    assert not broker_file.exists()


def test_token_lands_in_dest_not_log(tmp_path: Path) -> None:
    """(4): the stdout 'token' lands in the dest file, NEVER in the log."""
    _result, _argv, log_text, broker_file = _run(tmp_path)
    assert broker_file.read_text(encoding="utf-8").strip() == "BROKER_TOKEN_SENTINEL"
    assert "BROKER_TOKEN_SENTINEL" not in log_text
    assert "ROLE_STDOUT_SENTINEL" not in log_text


def test_no_token_on_stdout(tmp_path: Path) -> None:
    """(5): the wrapper is silent on success — nothing token-shaped on stdout."""
    result, _argv, _log, _broker = _run(tmp_path)
    assert "BROKER_TOKEN_SENTINEL" not in result.stdout
    assert "ROLE_STDOUT_SENTINEL" not in result.stdout
    assert result.stdout.strip() == ""


def test_custom_roles_honored(tmp_path: Path) -> None:
    """(6): BST_ROLES is honored (data-driven role iteration); broker always refreshed."""
    result, argv, _log, _broker = _run(tmp_path, roles="archi")
    assert result.returncode == 0
    assert argv.count("role:archi") == 1
    assert "role:engin" not in argv and "role:rev" not in argv
    assert "broker" in argv
