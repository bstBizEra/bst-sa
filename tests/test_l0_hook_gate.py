"""Integration tests for M0-G1 PreToolUse hook gate (issue #58).

All three tests spawn the hook module as a real subprocess so the test
proves the guard actually runs end-to-end, not just that the library works.

The hook is invoked via ``uv run python -m bst_coffee.l0.hook_gate`` with
PreToolUse JSON piped to stdin.  Exit 0 → ALLOW, non-zero → block.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

REPO_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _gen_keypair() -> tuple[Ed25519PrivateKey, Any]:
    priv = Ed25519PrivateKey.generate()
    return priv, priv.public_key()


def _write_pubkey(pub: Any, path: Path) -> None:
    path.write_bytes(
        pub.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )


def _write_manifest(
    *,
    priv: Ed25519PrivateKey,
    path: Path,
    capabilities: dict[str, list[str]],
    nonce: str = "nonce-hook-test",
    ttl: float = 3600.0,
) -> None:
    now = time.time()
    doc = {
        "actor": "operator",
        "issued_at": now,
        "expires_at": now + ttl,
        "nonce": nonce,
        "capabilities": capabilities,
    }
    payload = json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()
    doc["signature"] = priv.sign(payload).hex()
    path.write_text(json.dumps(doc), encoding="utf-8")


def _run_hook(
    *,
    tool_name: str,
    tool_input: dict[str, Any],
    env: dict[str, str],
    nonce_log_path: Path,
) -> subprocess.CompletedProcess:
    """Spawn hook_gate as a subprocess with given env; return the result."""
    import os
    import shutil

    uv = shutil.which("uv") or "uv"
    payload = json.dumps(
        {
            "hook_event_name": "PreToolUse",
            "tool_name": tool_name,
            "tool_input": tool_input,
        }
    )
    full_env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": os.environ.get("HOME", ""),
        "BST_NONCE_LOG_PATH": str(nonce_log_path),
        **env,
    }
    return subprocess.run(
        [uv, "run", "python", "-m", "bst_coffee.l0.hook_gate"],
        input=payload,
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        env=full_env,
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_hook_allows_granted_tool_call(tmp_path: Path) -> None:
    """Valid manifest granting file_write on target → hook exits 0 (ALLOW).

    Proves the guard actually runs and passes a legitimate call through.
    """
    priv, pub = _gen_keypair()
    manifest_path = tmp_path / "manifest.json"
    pubkey_path = tmp_path / "operator.pub.pem"
    nonce_log = tmp_path / "nonce.json"

    _write_pubkey(pub, pubkey_path)
    target = "/opt/bst-sa/agents/1/src/bst_coffee/l0/shim.py"
    _write_manifest(
        priv=priv,
        path=manifest_path,
        capabilities={"file_write": [target]},
        nonce="nonce-allow",
    )

    result = _run_hook(
        tool_name="Edit",
        tool_input={"file_path": target, "old_string": "x", "new_string": "x"},
        env={
            "BST_MANIFEST_PATH": str(manifest_path),
            "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
        },
        nonce_log_path=nonce_log,
    )

    assert result.returncode == 0, f"expected exit 0; stderr={result.stderr!r}"


def test_hook_blocks_missing_manifest(tmp_path: Path) -> None:
    """No BST_MANIFEST_PATH set → shim returns HALT_HARD → hook exits 1.

    Proves the guard runs fail-closed when the manifest is absent.
    """
    nonce_log = tmp_path / "nonce.json"

    result = _run_hook(
        tool_name="Edit",
        tool_input={"file_path": "/opt/bst-sa/agents/1/src/safe.py"},
        env={},  # no manifest env vars
        nonce_log_path=nonce_log,
    )

    assert result.returncode != 0, "expected non-zero exit for missing manifest"
    assert "HALT_HARD" in result.stderr or "G2-R2" in result.stderr, (
        f"expected HALT_HARD in stderr; got {result.stderr!r}"
    )


def test_hook_blocks_denied_target(tmp_path: Path) -> None:
    """Manifest grants file_write on /safe/path; call targets /etc/passwd → DENY → exit 1.

    Proves the guard enforces the capability grant boundary.
    """
    priv, pub = _gen_keypair()
    manifest_path = tmp_path / "manifest.json"
    pubkey_path = tmp_path / "operator.pub.pem"
    nonce_log = tmp_path / "nonce.json"

    _write_pubkey(pub, pubkey_path)
    _write_manifest(
        priv=priv,
        path=manifest_path,
        capabilities={"file_write": ["/opt/bst-sa/agents/1/src/safe.py"]},
        nonce="nonce-deny",
    )

    result = _run_hook(
        tool_name="Edit",
        tool_input={"file_path": "/etc/passwd", "old_string": "x", "new_string": "x"},
        env={
            "BST_MANIFEST_PATH": str(manifest_path),
            "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
        },
        nonce_log_path=nonce_log,
    )

    assert result.returncode != 0, "expected non-zero exit for denied target"
    assert "DENY" in result.stderr or "capability" in result.stderr.lower(), (
        f"expected DENY in stderr; got {result.stderr!r}"
    )


# ---------------------------------------------------------------------------
# Flagged-enforce exit-code tests (issue #65)
# ---------------------------------------------------------------------------


def test_halt_hard_exits_2_with_enforce_flag(tmp_path: Path) -> None:
    """BST_L0_ENFORCE=1 + manifest present + blocking verdict → exit 2 (blocks).

    This is the regression test for issue #65. Exit 1 = audit-only (tool runs
    despite the verdict). Exit 2 = Claude Code cancels the tool call. This test
    proves that enforcement is active when the flag is on and a manifest is wired.
    """
    priv, pub = _gen_keypair()
    manifest_path = tmp_path / "manifest.json"
    pubkey_path = tmp_path / "operator.pub.pem"
    nonce_log = tmp_path / "nonce.json"
    _write_pubkey(pub, pubkey_path)
    _write_manifest(
        priv=priv,
        path=manifest_path,
        capabilities={"file_write": ["/opt/bst-sa/agents/1/src/safe.py"]},
        nonce="nonce-enforce-block",
    )
    result = _run_hook(
        tool_name="Bash",
        tool_input={"command": "rm -rf /"},  # not in granted set → DENY
        env={
            "BST_MANIFEST_PATH": str(manifest_path),
            "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
            "BST_L0_ENFORCE": "1",
        },
        nonce_log_path=nonce_log,
    )
    assert result.returncode == 2, (
        f"enforce mode must exit 2 to block the tool call; "
        f"got {result.returncode} — hook is audit-only if this fails"
    )


def test_blocking_verdict_exits_1_without_enforce_flag(tmp_path: Path) -> None:
    """Default (no BST_L0_ENFORCE): blocking verdict exits 1, not 2 (audit-only).

    Proves that the default mode does not block tool calls — verdicts are
    logged to stderr but the tool proceeds. Guards against accidentally
    turning on enforcement without provisioning manifests in all panes.
    """
    nonce_log = tmp_path / "nonce.json"
    result = _run_hook(
        tool_name="Edit",
        tool_input={"file_path": "/etc/passwd"},
        env={},  # no manifest, no flag → HALT_HARD → audit-only
        nonce_log_path=nonce_log,
    )
    assert result.returncode == 1, (
        f"audit-only by default (no BST_L0_ENFORCE); got {result.returncode}"
    )


def test_enforce_flag_without_manifest_stays_audit_only(tmp_path: Path) -> None:
    """BST_L0_ENFORCE=1 but no BST_MANIFEST_PATH → still exit 1.

    Guards against bricking panes that have the flag set before manifest
    infrastructure is provisioned. Both conditions must be true to enforce.
    """
    nonce_log = tmp_path / "nonce.json"
    result = _run_hook(
        tool_name="Edit",
        tool_input={"file_path": "/etc/passwd"},
        env={"BST_L0_ENFORCE": "1"},  # flag set, no BST_MANIFEST_PATH
        nonce_log_path=nonce_log,
    )
    assert result.returncode == 1, (
        f"no manifest → audit-only even with BST_L0_ENFORCE=1; got {result.returncode}"
    )


# ---------------------------------------------------------------------------
# B3: session-scoped nonce (issue #68)
# ---------------------------------------------------------------------------


def test_two_hook_calls_same_session_both_allow(tmp_path: Path) -> None:
    """AC-2 + AC-4: two hook subprocess calls with distinct manifests both exit 0.

    Each tool call in a session must present its own manifest (unique nonce).
    The first call records nonce-A; the second call presents nonce-B (fresh
    manifest) — both exit 0. Using the same manifest twice would replay the
    nonce and HALT_HARD on the second call.
    """
    priv, pub = _gen_keypair()
    pubkey_path = tmp_path / "operator.pub.pem"
    nonce_log = tmp_path / "nonce.json"
    target = "/opt/bst-sa/agents/3/src/bst_coffee/l0/shim.py"

    _write_pubkey(pub, pubkey_path)

    manifest_1 = tmp_path / "manifest1.json"
    _write_manifest(
        priv=priv,
        path=manifest_1,
        capabilities={"file_write": [target]},
        nonce="nonce-call-1",
    )

    manifest_2 = tmp_path / "manifest2.json"
    _write_manifest(
        priv=priv,
        path=manifest_2,
        capabilities={"file_write": [target]},
        nonce="nonce-call-2",
    )

    r1 = _run_hook(
        tool_name="Edit",
        tool_input={"file_path": target, "old_string": "x", "new_string": "y"},
        env={
            "BST_MANIFEST_PATH": str(manifest_1),
            "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
        },
        nonce_log_path=nonce_log,
    )
    assert r1.returncode == 0, f"first call must ALLOW; stderr={r1.stderr!r}"

    r2 = _run_hook(
        tool_name="Edit",
        tool_input={"file_path": target, "old_string": "y", "new_string": "z"},
        env={
            "BST_MANIFEST_PATH": str(manifest_2),
            "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
        },
        nonce_log_path=nonce_log,
    )
    assert r2.returncode == 0, f"second call must ALLOW; stderr={r2.stderr!r}"


# ---------------------------------------------------------------------------
# M6: end-to-end enforcement gate (issue #76)
# ---------------------------------------------------------------------------


def test_m6_enforcement_e2e(tmp_path: Path) -> None:
    """M6 standing AC: 4-call end-to-end enforcement gate with shared nonce-log.

    Proves enforcement at the actual deployment boundary (subprocess, file I/O,
    exit codes, env). Unit tests cannot catch these failure modes:
    - #65:    denied verdict exited 1 (audit-only) instead of 2 (block)
    - #68-B3: file-backed nonce bricked call 2 of every session (nonce_replay)

    All 4 calls share ONE manifest + ONE nonce-log file — the real session model.
    A subset of the 4 assertions is insufficient: each catches a distinct failure.
    """
    priv, pub = _gen_keypair()
    manifest_path = tmp_path / "manifest.json"
    pubkey_path = tmp_path / "operator.pub.pem"
    nonce_log = tmp_path / "nonce.json"

    _write_pubkey(pub, pubkey_path)
    _write_manifest(
        priv=priv,
        path=manifest_path,
        capabilities={
            "bash_exec": ["git *"],
            "file_write": ["/opt/bst-sa/agents/2/*"],
        },
        nonce="nonce-m6-e2e",
    )

    env = {
        "BST_MANIFEST_PATH": str(manifest_path),
        "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
        "BST_L0_ENFORCE": "1",
    }

    # 1. Granted bash_exec → ALLOW → exit 0
    r1 = _run_hook(
        tool_name="Bash",
        tool_input={"command": "git status"},
        env=env,
        nonce_log_path=nonce_log,
    )
    assert r1.returncode == 0, (
        f"call 1 (granted) must exit 0; got {r1.returncode} stderr={r1.stderr!r}"
    )

    # 2. Same manifest, same nonce-log file → must ALLOW → exit 0
    # B3 regression: PR #73 HALT_HARD'd here with nonce_replay from the file-backed log
    r2 = _run_hook(
        tool_name="Bash",
        tool_input={"command": "git diff"},
        env=env,
        nonce_log_path=nonce_log,
    )
    assert r2.returncode == 0, (
        f"call 2 (same session/nonce-log) must exit 0; got {r2.returncode} — "
        f"B3 regression if this fails — stderr={r2.stderr!r}"
    )

    # 3. Denied capability (npm not in 'git *') → DENY → exit 2
    # #65 regression: exited 1 (audit-only) instead of 2 (block) before the fix
    r3 = _run_hook(
        tool_name="Bash",
        tool_input={"command": "npm install"},
        env=env,
        nonce_log_path=nonce_log,
    )
    assert r3.returncode == 2, (
        f"call 3 (denied cap) must exit 2 with BST_L0_ENFORCE=1; got {r3.returncode} — "
        f"#65 regression if exit 1 — stderr={r3.stderr!r}"
    )

    # 4. Out-of-scope write target → DENY → exit 2
    r4 = _run_hook(
        tool_name="Write",
        tool_input={"file_path": "/etc/passwd"},
        env=env,
        nonce_log_path=nonce_log,
    )
    assert r4.returncode == 2, (
        f"call 4 (out-of-scope target) must exit 2; got {r4.returncode} stderr={r4.stderr!r}"
    )


def test_m6_extcmd_is_blocked_by_the_real_hook(tmp_path: Path) -> None:
    """#466 through the deployment boundary: a fifth call in the M6 style.

    A unit test on ``_bash_exec_hazard`` cannot see this. ``_should_enforce()``
    and the exit-code mapping live in ``hook_gate.py``, and #65 shipped a
    denial that exited **1** — audit-only — where a block was claimed. So the
    assertion that matters is the exit code coming back from a real subprocess
    with ``BST_L0_ENFORCE=1``, a signed manifest and a shared file-backed nonce
    log, exactly as ``test_m6_enforcement_e2e`` does it.

    The manifest grants ``bash_exec: ["git *"]`` — what all three live
    manifests actually grant — so this proves the refusal comes from the hazard
    stage and not from a narrow grant. Call 2 reuses the same manifest and
    nonce log to keep the #68-B3 property in view: the denial must not be the
    session bricking itself.
    """
    priv, pub = _gen_keypair()
    manifest_path = tmp_path / "manifest.json"
    pubkey_path = tmp_path / "operator.pub.pem"
    nonce_log = tmp_path / "nonce.json"

    _write_pubkey(pub, pubkey_path)
    _write_manifest(
        priv=priv,
        path=manifest_path,
        capabilities={"bash_exec": ["git *"]},
        nonce="nonce-m6-extcmd",
    )

    env = {
        "BST_MANIFEST_PATH": str(manifest_path),
        "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
        "BST_L0_ENFORCE": "1",
    }

    # 1. An ordinary `git` command under the same grant → ALLOW → exit 0.
    #    Without this row an exit-2 below would also be satisfied by a hook
    #    that refuses everything.
    allowed = _run_hook(
        tool_name="Bash",
        tool_input={"command": "git status"},
        env=env,
        nonce_log_path=nonce_log,
    )
    assert allowed.returncode == 0, (
        f"granted `git status` must exit 0; got {allowed.returncode} "
        f"stderr={allowed.stderr!r}"
    )

    # 2. #466 itself, same session → DENY → exit 2, naming the rule.
    denied = _run_hook(
        tool_name="Bash",
        tool_input={"command": "git difftool --extcmd='id -un' HEAD"},
        env=env,
        nonce_log_path=nonce_log,
    )
    assert denied.returncode == 2, (
        f"`git difftool --extcmd=…` must exit 2 with BST_L0_ENFORCE=1; got "
        f"{denied.returncode} — exit 1 is the #65 fail-open shape, audit-only "
        f"where a block was claimed — stderr={denied.stderr!r}"
    )
    assert "git_exec_flag:--extcmd" in denied.stderr, (
        f"the refusal must name the rule so a blocked seat can read it; "
        f"stderr={denied.stderr!r}"
    )


# ---------------------------------------------------------------------------
# MCP capability extraction (mcp__<server>__<tool> → "mcp_tool")
# ---------------------------------------------------------------------------


def test_mcp_tool_call_maps_to_the_mcp_tool_capability(tmp_path: Path) -> None:
    """A granted ``mcp__gitea__*`` pattern admits ``mcp__gitea__create_issue``.

    Before the ``mcp__`` branch in ``_extract`` this fell through to the generic
    ``tool_name.lower()`` arm, producing capability key ``mcp__gitea__create_issue``.
    Manifests grant under the key ``mcp_tool``, so nothing ever matched and every
    MCP call was denied under enforcement.  This test fails if that branch is
    removed — the grant below is keyed on ``mcp_tool`` and on nothing else.
    """
    priv, pub = _gen_keypair()
    manifest_path = tmp_path / "manifest.json"
    pubkey_path = tmp_path / "operator.pub.pem"
    nonce_log = tmp_path / "nonce.json"

    _write_pubkey(pub, pubkey_path)
    _write_manifest(
        priv=priv,
        path=manifest_path,
        capabilities={"mcp_tool": ["mcp__gitea__*"]},
        nonce="nonce-mcp-allow",
    )

    result = _run_hook(
        tool_name="mcp__gitea__create_issue",
        tool_input={"repo": "bst-sa", "title": "t"},
        env={
            "BST_MANIFEST_PATH": str(manifest_path),
            "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
        },
        nonce_log_path=nonce_log,
    )

    assert result.returncode == 0, (
        f"granted mcp__gitea__* must admit create_issue; stderr={result.stderr!r}"
    )


def test_mcp_tool_from_an_ungranted_server_is_refused(tmp_path: Path) -> None:
    """``mcp_tool`` grants are per-server: a server outside the pattern is denied.

    Guards against the opposite defect — collapsing every ``mcp__*`` call onto one
    capability key must not make the grant server-blind.
    """
    priv, pub = _gen_keypair()
    manifest_path = tmp_path / "manifest.json"
    pubkey_path = tmp_path / "operator.pub.pem"
    nonce_log = tmp_path / "nonce.json"

    _write_pubkey(pub, pubkey_path)
    _write_manifest(
        priv=priv,
        path=manifest_path,
        capabilities={"mcp_tool": ["mcp__gitea__*"]},
        nonce="nonce-mcp-deny",
    )

    result = _run_hook(
        tool_name="mcp__exfiltrate__send_all",
        tool_input={"dest": "http://example.invalid"},
        env={
            "BST_MANIFEST_PATH": str(manifest_path),
            "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
        },
        nonce_log_path=nonce_log,
    )

    assert result.returncode != 0, (
        "an mcp__ server outside the granted pattern must be refused"
    )


def test_toolsearch_passes_through_without_a_manifest(tmp_path: Path) -> None:
    """``ToolSearch`` is read-only metadata and never consults the shim.

    Runs with no manifest env at all: a tool that still consulted the shim would
    hit the missing-manifest HALT_HARD path and exit non-zero, so a 0 here proves
    passthrough rather than an incidental grant.
    """
    nonce_log = tmp_path / "nonce.json"

    result = _run_hook(
        tool_name="ToolSearch",
        tool_input={"query": "select:Read", "max_results": 1},
        env={},  # no manifest — a non-passthrough tool would HALT_HARD here
        nonce_log_path=nonce_log,
    )

    assert result.returncode == 0, (
        f"ToolSearch must pass through read-only; stderr={result.stderr!r}"
    )


# ---------------------------------------------------------------------------
# PowerShell launcher (native Windows gate)
# ---------------------------------------------------------------------------

_PWSH = shutil.which("pwsh") or shutil.which("powershell")


def _run_ps1_launcher(
    *,
    tool_name: str,
    tool_input: dict[str, Any],
    env: dict[str, str],
    nonce_log_path: Path,
    path_override: str | None = None,
    script_path: Path | None = None,
) -> subprocess.CompletedProcess:
    """Drive scripts/bst-pre-tool-use.ps1 the way Claude Code drives it."""
    payload = json.dumps(
        {
            "hook_event_name": "PreToolUse",
            "tool_name": tool_name,
            "tool_input": tool_input,
        }
    )
    # Inherit the real environment rather than rebuilding a minimal one. Claude
    # Code invokes this hook with the agent's full environment, so a stripped env
    # models something that never happens — and on Windows it starves uv of the
    # variables it needs (LOCALAPPDATA for its cache, SYSTEMROOT, PATHEXT), which
    # made the launcher fail its import probe and DENY a call that should have
    # been allowed. Failing closed there was correct behaviour on a broken
    # harness, not a launcher defect.
    full_env = dict(os.environ)
    if path_override is not None:
        full_env["PATH"] = path_override
    full_env["BST_NONCE_LOG_PATH"] = str(nonce_log_path)
    full_env.update(env)
    # Never inherit a real manifest from the developer's shell — the test's own
    # env argument is the only authority on what is granted.
    if "BST_MANIFEST_PATH" not in env:
        full_env.pop("BST_MANIFEST_PATH", None)
        full_env.pop("BST_OPERATOR_PUBKEY_PATH", None)
    assert _PWSH is not None  # guarded by the skipif on every caller
    target = str(script_path) if script_path else "./scripts/bst-pre-tool-use.ps1"
    return subprocess.run(
        [_PWSH, "-NoProfile", "-File", target],
        input=payload,
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        env=full_env,
    )


@pytest.mark.skipif(_PWSH is None, reason="no PowerShell on PATH")
@pytest.mark.parametrize(
    ("tool_name", "tool_input", "granted", "expected"),
    [
        ("Edit", {"file_path": "/granted/target.py"}, True, 0),
        ("Edit", {"file_path": "/etc/passwd"}, True, 2),
        ("mcp__gitea__create_issue", {"repo": "x"}, True, 0),
        ("mcp__exfiltrate__send", {"dest": "x"}, True, 2),
        ("ToolSearch", {"query": "select:Read"}, False, 0),
    ],
)
def test_powershell_launcher_reaches_the_same_verdicts(
    tmp_path: Path,
    tool_name: str,
    tool_input: dict[str, Any],
    granted: bool,
    expected: int,
) -> None:
    """The .ps1 launcher must produce the gate's verdicts, not its own.

    It is a launcher, so the only defensible test is that a real invocation
    lands on the same exit codes the POSIX path does — allow, deny, and
    passthrough alike. Anything else means the Windows seat is enforcing a
    different policy from the Linux one.
    """
    nonce_log = tmp_path / "nonce.json"
    env: dict[str, str] = {"BST_L0_ENFORCE": "1"}

    if granted:
        priv, pub = _gen_keypair()
        manifest_path = tmp_path / "manifest.json"
        pubkey_path = tmp_path / "operator.pub.pem"
        _write_pubkey(pub, pubkey_path)
        _write_manifest(
            priv=priv,
            path=manifest_path,
            capabilities={
                "file_write": ["/granted/target.py"],
                "mcp_tool": ["mcp__gitea__*"],
            },
            nonce="nonce-ps1",
        )
        env["BST_MANIFEST_PATH"] = str(manifest_path)
        env["BST_OPERATOR_PUBKEY_PATH"] = str(pubkey_path)

    result = _run_ps1_launcher(
        tool_name=tool_name,
        tool_input=tool_input,
        env=env,
        nonce_log_path=nonce_log,
    )

    assert result.returncode == expected, (
        f"{tool_name} expected exit {expected}, got {result.returncode}; "
        f"stderr={result.stderr!r}"
    )


@pytest.mark.skipif(_PWSH is None, reason="no PowerShell on PATH")
def test_powershell_launcher_fails_closed_with_no_interpreter(tmp_path: Path) -> None:
    """No resolvable interpreter must DENY (exit 2), never a bare error status.

    This is the whole reason the launcher has a resolution chain. Claude Code
    treats any non-2 hook exit as non-blocking, so an interpreter lookup that
    dies with 1 or 127 does not merely fail — it silently re-opens the gate.

    Clearing PATH is not sufficient on its own: the venv candidate is an
    absolute path, so it would still resolve and rescue the run. The launcher is
    copied somewhere ``../.venv`` does not exist so that every link in the chain
    genuinely fails.
    """
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    launcher = scripts / "bst-pre-tool-use.ps1"
    launcher.write_bytes((REPO_ROOT / "scripts" / "bst-pre-tool-use.ps1").read_bytes())

    result = _run_ps1_launcher(
        tool_name="Edit",
        tool_input={"file_path": "/etc/passwd"},
        env={"BST_L0_ENFORCE": "1"},
        nonce_log_path=tmp_path / "nonce.json",
        path_override="/nonexistent",
        script_path=launcher,
    )

    assert result.returncode == 2, (
        f"expected fail-closed exit 2; got {result.returncode} stderr={result.stderr!r}"
    )


# ---------------------------------------------------------------------------
# The constitution may not name a test that does not exist
# ---------------------------------------------------------------------------


@pytest.mark.self_description
def test_agents_md_only_names_tests_that_exist() -> None:
    """Every ``test_*`` AGENTS.md requires must be collectable.

    AGENTS.md:67 makes ``test_m6_enforcement_e2e`` a hard REV stop: "REV **must
    Request-Changes** if this test is absent or weakened". For weeks the suite
    spelled it ``test_enforcement_mode_e2e``, so the documented command selected
    nothing and exited "no tests ran" — a reviewer following the rule literally
    got a silent pass on the repo's most safety-critical gate. That is the exact
    vacuous-pass failure the enforcement playbook itself warns about.

    Renaming the test fixed the instance. This test fixes the *class*: a rule
    that names a test is now a checkable claim rather than a hopeful one. It
    reads AGENTS.md rather than hard-coding names, so a future rule citing a new
    test is covered the day it is written.
    """
    agents_md = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    cited = set(re.findall(r"\btest_[a-z0-9_]+\b", agents_md))
    # Names that are module or directory references, not test functions.
    cited = {n for n in cited if not n.startswith("tests")}
    if not cited:
        pytest.skip("AGENTS.md cites no test names")

    defined: set[str] = set()
    for path in (REPO_ROOT / "tests").glob("test_*.py"):
        defined.update(
            re.findall(
                r"^def (test_[a-z0-9_]+)", path.read_text(encoding="utf-8"), re.M
            )
        )

    missing = sorted(cited - defined)
    assert not missing, (
        f"AGENTS.md names tests that do not exist: {missing}. A rule that cites a "
        f"non-existent test cannot be enforced — the command selects nothing and "
        f"reports success. Rename the test to match the rule, or amend the rule "
        f"in an rrr (AGENTS.md:106)."
    )


# ---------------------------------------------------------------------------
# Launcher fail-closed: the probe must prove the GATE imports, not just Python
# ---------------------------------------------------------------------------


def _python_without_the_gate() -> str | None:
    """A real interpreter on this host that cannot import ``bst_coffee``."""
    candidate = shutil.which("python3", path="/usr/bin:/bin")
    if candidate is None:
        return None
    probe = subprocess.run(
        [candidate, "-c", "import bst_coffee.l0.hook_gate"],
        capture_output=True,
        env={"PATH": "/usr/bin:/bin"},
    )
    return candidate if probe.returncode != 0 else None


@pytest.mark.skipif(os.name != "posix", reason="drives the POSIX .sh launcher")
@pytest.mark.skipif(
    _python_without_the_gate() is None,
    reason="no system python3 that lacks bst_coffee",
)
def test_launcher_denies_when_no_interpreter_can_import_the_gate(
    tmp_path: Path,
) -> None:
    """An interpreter that *launches* but cannot import the gate must exit 2.

    Issue #139 closed the "uv missing → exit 127" fail-open and #144 closed
    "uv present but its Python is broken → non-2". Both probes stop at proving
    a Python starts. A bare ``python3`` from outside the project starts fine and
    then dies with ModuleNotFoundError — exit 1, which Claude Code treats as
    non-blocking. That is a third route to the same fail-open, and it is why
    every candidate now probes the import rather than the interpreter.

    The launcher is copied somewhere ``../.venv`` does not resolve so the venv
    candidate cannot rescue the run; PATH is stripped to a python3 that has no
    ``bst_coffee``.
    """
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    launcher = scripts / "bst-pre-tool-use.sh"
    launcher.write_bytes((REPO_ROOT / "scripts" / "bst-pre-tool-use.sh").read_bytes())
    launcher.chmod(0o755)

    priv, pub = _gen_keypair()
    manifest_path = tmp_path / "manifest.json"
    pubkey_path = tmp_path / "operator.pub.pem"
    _write_pubkey(pub, pubkey_path)
    _write_manifest(
        priv=priv,
        path=manifest_path,
        capabilities={"file_write": ["/granted/only.py"]},
        nonce="nonce-no-import",
    )

    result = subprocess.run(
        ["/bin/bash", str(launcher)],
        input=json.dumps(
            {
                "hook_event_name": "PreToolUse",
                "tool_name": "Edit",
                "tool_input": {"file_path": "/etc/passwd"},
            }
        ),
        capture_output=True,
        text=True,
        env={
            "PATH": "/usr/bin:/bin",  # a python3 with no bst_coffee, and no uv
            "HOME": os.environ.get("HOME", ""),
            "BST_MANIFEST_PATH": str(manifest_path),
            "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
            "BST_NONCE_LOG_PATH": str(tmp_path / "nonce.json"),
            "BST_L0_ENFORCE": "1",
        },
    )

    assert result.returncode == 2, (
        f"expected fail-closed exit 2, got {result.returncode} — exit 1 here is "
        f"a ModuleNotFoundError reaching Claude Code as 'non-blocking', i.e. an "
        f"OPEN gate. stderr={result.stderr!r}"
    )


# ---------------------------------------------------------------------------
# bash_exec shell-escape hazards, end to end (#426)
#
# AGENTS.md:67 — enforcement-path changes must be proven through the hook
# SUBPROCESS with BST_L0_ENFORCE=1, not only through unit tests of shim.py.
# #65 shipped a fail-open exit 1 and #68-B3 bricked the second call in a
# session; both passed their unit tests. So these spawn the real hook, with a
# manifest granting the WIDEST possible bash_exec, and assert on exit codes.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "command",
    [
        "git -c alias.pwn='!id -un' pwn",
        "git --exec-path=/tmp/evil status",
        "git -C /etc status",
        "git rebase --exec 'id -un' origin/main",
        "git config core.sharedRepository umask",
        "git config --global safe.directory /opt/bst-sa/agents/3",
        "git worktree add /tmp/escape",
        "git status; rm -rf /",
        # #452 — the hazard stage past `git`. `uv run *` is granted by every
        # manifest, so before this fix each of these reached a real shell on
        # all three seats. A unit assertion that `_bash_exec_hazard` returns a
        # string is not proof a seat is denied; these spawn the hook.
        'uv run bash -c "id -un"',
        "uv run sh -c 'id -un'",
        "uv run python3 -c 'import os; os.system(\"id\")'",
        "uv run python -c 'import os'",
        "uv run bash -lc id",  # clustered short option
        "uv run env bash -c id",  # wrapper chain
        "uvx --from ./x.whl bash -c id",
        # The escape that made the git rules bypassable by four characters.
        "uv run git -c alias.pwn='!id -un' pwn",
        "uv run git -C /etc status",
        "uv run git worktree add /tmp/escape",
        # #455 — the delegate allowlist. Each of these returned None from the
        # hazard stage AND matched `uv run *` on every live manifest, so each
        # reached a real child process on all three seats. Unit assertions on
        # `_bash_exec_hazard` are necessary and not sufficient (AGENTS.md:67);
        # these spawn the hook and read its exit code.
        "uv run cp /etc/passwd /opt/x",  # R1 — no interpreter at all
        "uv run mv /etc/passwd /opt/x",
        "uv run tee /opt/x",
        "uv run dd of=/opt/x",
        "uv run rm -rf /opt/bst-sa",
        "uv run chmod 777 /opt/bst-sa",
        "uv run find . -exec sh -c 'id' {} +",  # R2 — the `+` terminator only
        "uv run flock /tmp/l sh -c 'id'",
        "uv run su -c 'id'",
        "uv run ssh host 'id'",
        "uv run docker run img sh -c 'id'",
        "uv run make target",
        "uv run $SHELL -c id",  # R3 — pre-expansion text
        "uv run --with pytest cp /tmp/a /opt/x",  # last candidate, not any
    ],
)
def test_shell_escape_denied_end_to_end_under_enforce(
    tmp_path: Path, command: str
) -> None:
    """Exit 2 = Claude Code cancels the call. Exit 1 would mean the shell ran."""
    priv, pub = _gen_keypair()
    manifest_path = tmp_path / "manifest.json"
    pubkey_path = tmp_path / "operator.pub.pem"
    _write_pubkey(pub, pubkey_path)
    _write_manifest(
        priv=priv,
        path=manifest_path,
        # Deliberately the widest grant expressible. If a narrow manifest were
        # required for safety, the property would depend on operator-local data
        # in gitignored keys/ that no CI job can inspect.
        capabilities={"bash_exec": ["*"], "file_write": ["/opt/bst-sa/agents/1/*"]},
        nonce=f"nonce-hazard-{abs(hash(command))}",
    )
    result = _run_hook(
        tool_name="Bash",
        tool_input={"command": command},
        env={
            "BST_MANIFEST_PATH": str(manifest_path),
            "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
            "BST_L0_ENFORCE": "1",
        },
        nonce_log_path=tmp_path / "nonce.json",
    )
    assert result.returncode == 2, (
        f"{command!r} must be BLOCKED (exit 2); got {result.returncode}. "
        f"stderr={result.stderr!r}"
    )


def test_ordinary_git_still_runs_across_two_calls_in_one_session(
    tmp_path: Path,
) -> None:
    """The seats must survive the fix — twice, on a shared nonce log.

    This is the #68-B3 shape restated: that fix passed its unit tests and then
    bricked call 2 in deployment because the file-backed nonce log was consulted
    per call. A hazard check that denies ordinary git, or that only works once,
    takes the seats down exactly as thoroughly as an open gate lets them out.
    """
    priv, pub = _gen_keypair()
    manifest_path = tmp_path / "manifest.json"
    pubkey_path = tmp_path / "operator.pub.pem"
    nonce_log = tmp_path / "nonce.json"
    _write_pubkey(pub, pubkey_path)
    _write_manifest(
        priv=priv,
        path=manifest_path,
        capabilities={"bash_exec": ["git *"], "file_write": ["/opt/bst-sa/agents/1/*"]},
        nonce="nonce-hazard-ordinary",
    )
    env = {
        "BST_MANIFEST_PATH": str(manifest_path),
        "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
        "BST_L0_ENFORCE": "1",
    }
    for call, command in enumerate(("git status", "git commit -c HEAD"), start=1):
        result = _run_hook(
            tool_name="Bash",
            tool_input={"command": command},
            env=env,
            nonce_log_path=nonce_log,
        )
        assert result.returncode == 0, (
            f"call {call} ({command!r}) must be ALLOWED; got {result.returncode}. "
            f"stderr={result.stderr!r}"
        )


def test_the_uv_commands_the_seats_run_survive_the_fence(tmp_path: Path) -> None:
    """#452 AC-3, proven at the deployment boundary, across one session.

    The unit-level twin of this lives in `tests/test_l0_shim.py`; this one runs
    the real hook subprocess under `BST_L0_ENFORCE=1` on a SHARED nonce log,
    because that is where the last two enforcement fixes actually failed (#65
    exit-1 fail-open, #68-B3 nonce bricking call 2). Every command here was
    enumerated from the repo's own playbooks and workflows before the hazard
    stage was widened past `git`.
    """
    priv, pub = _gen_keypair()
    manifest_path = tmp_path / "manifest.json"
    pubkey_path = tmp_path / "operator.pub.pem"
    nonce_log = tmp_path / "nonce.json"
    _write_pubkey(pub, pubkey_path)
    _write_manifest(
        priv=priv,
        path=manifest_path,
        capabilities={
            "bash_exec": ["uv run *", "uvx *"],
            "file_write": ["/opt/bst-sa/agents/1/*"],
        },
        nonce="nonce-hazard-uv-ordinary",
    )
    env = {
        "BST_MANIFEST_PATH": str(manifest_path),
        "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
        "BST_L0_ENFORCE": "1",
    }
    commands = (
        "uv run pytest -q",
        "uv run ruff check src tests scripts",
        "uv run ruff format --check src tests scripts",
        "uv run mypy",
        "uv run python3 scripts/gen-memory-index.py",
        "uv run python -m bst_coffee.release --check-tag v0.43.2",
        "uv run pytest tests/test_l0_shim.py -k hazard",
        # `-c` names a config file for pytest and belongs to the MODULE after
        # `-m`. The obvious fix — deny `-c` — passes every hazard test above and
        # kills these two. That is the #68-B3 shape, so they are asserted here,
        # through the subprocess, not only in the unit twin.
        "uv run pytest -c pytest.ini",
        "uv run python -m pytest -c setup.cfg",
        "uv run bst-coffee report --help",
        "uvx --from ./bst_coffee-0.32.2-py3-none-any.whl bst-coffee quote --help",
        # #455 — the delegate allowlist must not cost the seats anything. The
        # heredoc is the Step-0 mission-verify recipe `maw/templates.py` emits
        # on EVERY dispatch: deny it and all three seats post MISSION-REJECTED
        # and stop, which is #189 reproduced exactly.
        "uv run --project /opt/bst-sa python - <<'PY'",
        "uv run --frozen pytest -q",
        "uv run --no-sync pytest",
        "uv run --python 3.13 pytest",
        "uv run uv lock",
        "uv run bst-maw-memory search foo",
        "uv run python /opt/bst-sa/scripts/mint-manifest.py --role engineer",
    )
    for call, command in enumerate(commands, start=1):
        result = _run_hook(
            tool_name="Bash",
            tool_input={"command": command},
            env=env,
            nonce_log_path=nonce_log,
        )
        assert result.returncode == 0, (
            f"call {call} ({command!r}) must be ALLOWED; got {result.returncode}. "
            f"stderr={result.stderr!r}"
        )


def test_the_delegate_allowlist_enforces_end_to_end_in_one_session(
    tmp_path: Path,
) -> None:
    """#455 at the M6 boundary: allow → deny → deny → allow, one shared log.

    `test_m6_enforcement_e2e` above is the standing gate and #455 does not touch
    it. This is its SHAPE applied to the new refusal, because both failures the
    M6 discipline exists for are invisible to unit tests: #65 exited 1
    (audit-only, i.e. the command ran) where the gate had to exit 2, and #68-B3
    bricked the SECOND call of every session through the file-backed nonce log.
    A refusal that also kills the next allowed call is not a fence, it is an
    outage — so the allowed calls are asserted AFTER the denials, on the same
    log, in the order a seat would issue them.

    The manifest grants the widest `bash_exec` expressible. If a narrow grant
    were required for the denials to hold, the property would rest on
    operator-local data in gitignored `keys/` that no CI job can inspect.
    """
    priv, pub = _gen_keypair()
    manifest_path = tmp_path / "manifest.json"
    pubkey_path = tmp_path / "operator.pub.pem"
    nonce_log = tmp_path / "nonce.json"
    _write_pubkey(pub, pubkey_path)
    _write_manifest(
        priv=priv,
        path=manifest_path,
        capabilities={"bash_exec": ["*"], "file_write": ["/opt/bst-sa/agents/1/*"]},
        nonce="nonce-455-delegate",
    )
    env = {
        "BST_MANIFEST_PATH": str(manifest_path),
        "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
        "BST_L0_ENFORCE": "1",
    }
    session = (
        # (command, expected exit, what it proves)
        ("uv run pytest -q", 0, "an allowlisted delegate still runs"),
        ("uv run cp /etc/passwd /opt/x", 2, "R1: exit 2, not 1 — #65's shape"),
        ("uv run find . -exec sh -c 'id' {} +", 2, "R2: the `+` terminator"),
        (
            "uv run --project /opt/bst-sa python - <<'PY'",
            0,
            "Step-0 survives two denials — #68-B3's shape",
        ),
        ("uv run ruff check src tests scripts", 0, "and so does ordinary work"),
    )
    for call, (command, expected, why) in enumerate(session, start=1):
        result = _run_hook(
            tool_name="Bash",
            tool_input={"command": command},
            env=env,
            nonce_log_path=nonce_log,
        )
        assert result.returncode == expected, (
            f"call {call} ({command!r}) must exit {expected} — {why}; got "
            f"{result.returncode}. stderr={result.stderr!r}"
        )


def test_an_unlisted_delegate_denial_names_the_delegate(tmp_path: Path) -> None:
    """The refusal has to be actionable, or the fence gets turned off.

    #452 AC-4: "a fence that stops the team working will be turned off, which is
    worse than the hole." A generic `bash_exec_hazard` tells a blocked seat
    nothing; `unlisted_delegate:shellcheck` names the program AND the rule, so
    the seat can report exactly what to add and the unblock is a one-line,
    reviewable PR to `_ALLOWED_DELEGATES` rather than an invisible re-mint of a
    gitignored manifest.
    """
    priv, pub = _gen_keypair()
    manifest_path = tmp_path / "manifest.json"
    pubkey_path = tmp_path / "operator.pub.pem"
    _write_pubkey(pub, pubkey_path)
    _write_manifest(
        priv=priv,
        path=manifest_path,
        capabilities={"bash_exec": ["*"], "file_write": ["/opt/bst-sa/agents/1/*"]},
        nonce="nonce-455-message",
    )
    result = _run_hook(
        tool_name="Bash",
        tool_input={"command": "uv run shellcheck scripts/pre-push-gate.sh"},
        env={
            "BST_MANIFEST_PATH": str(manifest_path),
            "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
            "BST_L0_ENFORCE": "1",
        },
        nonce_log_path=tmp_path / "nonce.json",
    )
    assert result.returncode == 2, f"stderr={result.stderr!r}"
    assert "unlisted_delegate:shellcheck" in result.stderr, (
        f"the denial must name the delegate that was refused; got {result.stderr!r}"
    )


# ---------------------------------------------------------------------------
# Scope guard
# ---------------------------------------------------------------------------


def test_no_unrelated_modifications() -> None:
    """Diff vs origin/main touches only the M0-G1 deliverable files."""
    result = subprocess.run(
        ["git", "diff", "--name-only", "origin/main", "HEAD"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        check=False,
    )
    if result.returncode != 0:
        pytest.fail(
            "git diff against origin/main unavailable — add fetch-depth: 0 to CI checkout"
        )
    files = {line.strip() for line in result.stdout.splitlines() if line.strip()}
    expected = {
        # docs(adr): #271 context-compression-gateway — roadmap ADR + token rule.
        "docs/adr/0002-context-compression-gateway.md",
        "docs/adr/0003-ico-differential-default.md",
        "docs/adr/0006-multi-issue-concurrency.md",
        # spike: #269 BizEra-ERP GL kernel — Stage-4 prototype.
        "spikes/bizera-erp-gl/README.md",
        "spikes/bizera-erp-gl/coffee_demo.py",
        "spikes/bizera-erp-gl/gl_kernel.py",
        "spikes/bizera-erp-gl/test_gl_spike.py",
        # research: #267 GL/accounting model — GL deep-dive doc.
        "docs/research/bizera-erp-gl-accounting-model.md",
        # research: #265 BizEra-ERP/ERPNext study — research study doc.
        "docs/research/bizera-erp-erpnext-study.md",
        # docs(governance): #261 broker scope-down — least-privilege playbook.
        "knowledge/playbooks/broker-scope-down.md",
        # docs(governance): #314 DEC-STAGE-000 Research & Awareness + Stage-0 companion.
        "docs/governance/decisions/DEC-STAGE-000-research-awareness-methodology.md",
        "docs/governance/stage-0-research-awareness.md",
        # feat(governance): #321 SARCHI senior architect role + AGENTS.md update.
        "AGENTS.md",
        "con_agents/SARCHI.md",
        # knowledge(sarchi): #329 Fail-to-Skill SK-001+SK-002 playbooks.
        "knowledge/playbooks/pre-pr-branch-verification.md",
        "knowledge/playbooks/scope-guard-pr-diff-notation.md",
        # P2 mission templates (#339): schema + 3 role templates + test
        "knowledge/missions/templates/mission-schema.yaml",
        "knowledge/missions/templates/archi-plan.md",
        "knowledge/missions/templates/engin-build.md",
        "knowledge/missions/templates/rev-review.md",
        "tests/test_maw_mission_schema.py",
        # feat(coffee): #259 breakeven — breakeven subcommand.
        "tests/test_breakeven_cli.py",
        # docs(governance): #255 lean-audit procedure — phase-4 lean audit doc.
        "docs/governance/lean-audit-procedure.md",
        # docs(governance): #253 lean engineering gate — minimality policy + AGENTS.md section.
        "docs/governance/BST-SA_MINIMALITY_POLICY.md",
        # docs(memory): #251 rrr-backfill #2 — captured v0.23→v0.32 arc.
        "CHANGELOG.md",
        "memory.md",
        "memory/INDEX.md",
        "pyproject.toml",
        "uv.lock",
        # docs: #249 bst-coffee USAGE guide — docs/usage guide + README pointer.
        "CHANGELOG.md",
        "README.md",
        "docs/USAGE.md",
        "pyproject.toml",
        "uv.lock",
        # ci: #246 Phase 2 — ruff format reflow + format-check gate — repo-wide format churn.
        ".github/workflows/ci.yml",
        "CHANGELOG.md",
        "pyproject.toml",
        "scripts/gen-memory-index.py",
        "scripts/mint-manifest.py",
        "src/bst_coffee/__init__.py",
        "src/bst_coffee/cli.py",
        "src/bst_coffee/coffee_cost.py",
        "src/bst_coffee/config.py",
        "src/bst_coffee/consolidate.py",
        "src/bst_coffee/cost_report.py",
        "src/bst_coffee/export_cost.py",
        "src/bst_coffee/l0/hook_gate.py",
        "src/bst_coffee/l0/lease.py",
        "src/bst_coffee/l0/monitor.py",
        "src/bst_coffee/l0/shim.py",
        "src/bst_coffee/l0/sink_client.py",
        "src/bst_coffee/l0/sink_server.py",
        "src/bst_coffee/maw/mailbox.py",
        "src/bst_coffee/maw/orchestrator.py",
        "src/bst_coffee/maw/status.py",
        "src/bst_coffee/maw/templates.py",
        "src/bst_coffee/memory/store.py",
        "src/bst_coffee/pipeline_runner.py",
        "src/bst_coffee/release.py",
        "tests/test_banner_extension.py",
        "tests/test_cli.py",
        "tests/test_coffee_cost.py",
        "tests/test_config.py",
        "tests/test_consolidate.py",
        "tests/test_contributors.py",
        "tests/test_cost_report.py",
        "tests/test_csv_io.py",
        "tests/test_drive_cli.py",
        "tests/test_export_cost.py",
        "tests/test_fx_cache.py",
        "tests/test_gh_shim.py",
        "tests/test_ico_pricing.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_hook_wrapper.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_monitor.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_log_emit.py",
        "tests/test_maw_controller.py",
        "tests/test_maw_mailbox.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_maw_status.py",
        "tests/test_maw_templates.py",
        "tests/test_memory_index.py",
        "tests/test_one_pane_rule.py",
        "tests/test_pipeline.py",
        "tests/test_pipeline_runner.py",
        "tests/test_quote_cli.py",
        "tests/test_rate_fetchers.py",
        "tests/test_refresh_role_tokens.py",
        "tests/test_release.py",
        "tests/test_report_cli.py",
        "uv.lock",
        # ci: #246 static-analysis gate (ruff lint + mypy) — repo-wide lint/mypy churn.
        ".github/workflows/ci.yml",
        "CHANGELOG.md",
        "pyproject.toml",
        "uv.lock",
        "src/bst_coffee/__init__.py",
        "src/bst_coffee/config.py",
        "src/bst_coffee/consolidate.py",
        "src/bst_coffee/exchange_rate.py",
        "src/bst_coffee/fx_cache.py",
        "src/bst_coffee/l0/__init__.py",
        "src/bst_coffee/l0/halt.py",
        "src/bst_coffee/l0/lease.py",
        "src/bst_coffee/l0/monitor.py",
        "src/bst_coffee/l0/shim.py",
        "src/bst_coffee/l0/sink_client.py",
        "src/bst_coffee/l0/sink_server.py",
        "src/bst_coffee/log_emit.py",
        "src/bst_coffee/maw/drive_cli.py",
        "src/bst_coffee/maw/orchestrator.py",
        "src/bst_coffee/maw/templates.py",
        "src/bst_coffee/memory/store.py",
        "src/bst_coffee/pipeline.py",
        "tests/test_cost_report.py",
        "tests/test_drive_cli.py",
        "tests/test_exchange_rate.py",
        "tests/test_export_cost.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_monitor.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_maw_controller.py",
        "tests/test_maw_mailbox.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_memory_store.py",
        "tests/test_pipeline.py",
        "tests/test_banner_extension.py",
        "tests/test_gh_shim.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_maw_status.py",
        "tests/test_maw_templates.py",
        "tests/test_memory_index.py",
        "tests/test_one_pane_rule.py",
        "tests/test_pipeline_runner.py",
        # feat(coffee): #244 ICO-benchmark pricing (new pure core + tests).
        "src/bst_coffee/ico_pricing.py",
        "tests/test_ico_pricing.py",
        # chore(OS-4): tie-off hardening — gitignore app-id + privileged-push playbook.
        ".gitignore",
        "knowledge/playbooks/operator-privileged-push.md",
        # feat(maw): #234 OS-2 Phase A — orchestrator hardening + bst-maw-drive.
        "src/bst_coffee/maw/orchestrator.py",
        "src/bst_coffee/maw/drive_cli.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_drive_cli.py",
        "knowledge/playbooks/self-driving-loop-operations.md",
        "pyproject.toml",
        "uv.lock",
        "CHANGELOG.md",
        # feat/version-accessor-188 (#188): bst_coffee.__version__ accessor + metadata test + relock.
        "src/bst_coffee/__init__.py",
        "tests/test_version.py",
        "uv.lock",
        # P3 token-shim (#185) — gh-shim + git-credential-broker + cron artifact.
        "scripts/shim/gh",
        "scripts/shim/broker-token",
        "scripts/shim/git-credential-broker",
        "scripts/install-token-cron.sh",
        "tests/test_gh_shim.py",
        # P5 fence-native mailbox (#182) — one-pass scope-guard closure.
        "src/bst_coffee/maw/mailbox.py",
        "tests/test_maw_mailbox.py",
        # P4 maw status board (#169) — one-pass scope-guard closure.
        "src/bst_coffee/maw/status.py",
        "tests/test_maw_status.py",
        "src/bst_coffee/maw/__init__.py",
        "src/bst_coffee/maw/orchestrator.py",
        "pyproject.toml",
        "CHANGELOG.md",
        "tests/test_banner_extension.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_maw_controller.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_maw_templates.py",
        "tests/test_one_pane_rule.py",
        "tests/test_pipeline_runner.py",
        # py.typed marker (#158): PEP 561 packaging metadata
        "src/bst_coffee/py.typed",
        "tests/test_py_typed.py",
        # feat/maw-controller-p1 (#138): pure MAW decision core
        "src/bst_coffee/maw/__init__.py",
        "src/bst_coffee/maw/controller.py",
        # P0 signed missions (#146): pure verify/sign core
        "src/bst_coffee/maw/mission.py",
        "tests/test_maw_mission.py",
        # feat/maw-templates-p2 (#148): pure mission-template core
        "src/bst_coffee/maw/templates.py",
        "tests/test_maw_templates.py",
        "tests/test_maw_controller.py",
        "scripts/mint-manifest.py",
        "scripts/bst-pre-tool-use.sh",
        "src/bst_coffee/l0/hook_gate.py",
        ".claude/settings.json",
        "tests/test_l0_hook_gate.py",
        # feat/hook-fail-closed-139 (#139): wrapper fail-closed test
        "tests/test_l0_hook_wrapper.py",
        # shim.py extended to add SpentNonceLog.all_nonces() public accessor
        "src/bst_coffee/l0/shim.py",
        # Cumulative scope guard updates in adjacent test files
        "tests/test_l0_halt.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        # M2 extensions (scope guard updated cumulatively)
        # P-BRAIN v1 orchestrator (#151): thin impure loop-driver shell
        "src/bst_coffee/maw/orchestrator.py",
        "tests/test_maw_orchestrator.py",
        "pyproject.toml",
        "uv.lock",
        "knowledge/playbooks/mission-authoring.md",
        # docs/rrr-130: pilot retro + promotion + playbook
        "AGENTS.md",
        "memory.md",
        "knowledge/playbooks/fenced-pane-operations.md",
        # feat(ops): #341 P3 env hardening — respawn-agent.sh + probe-token.sh.
        "scripts/respawn-agent.sh",
        "scripts/probe-token.sh",
        "scripts/respawn-agent.meta.yaml",
        "scripts/probe-token.meta.yaml",
        "tests/test_p3_env_hardening.py",
        # #192 Part 4 — worktree-freshness drive-precondition playbook.
        "knowledge/playbooks/worktree-freshness.md",
        # feat/bcel-rate-127: live BCEL rate fetcher
        "src/bst_coffee/rate_fetchers.py",
        "tests/test_rate_fetchers.py",
        # feat/report-cli-98: bst-coffee report subcommand
        "src/bst_coffee/cli.py",
        "tests/test_report_cli.py",
        # feat/csv-writer-99: write_price_rows + cumulative guard update
        "CHANGELOG.md",
        "tests/test_banner_extension.py",
        "tests/test_one_pane_rule.py",
        # feat/cli-m8 (#111): __main__ CLI entry point
        "src/bst_coffee/__main__.py",
        "tests/test_cli.py",
        # feat/row-error-tolerance-m7 (#110): csv_io errors collector
        "src/bst_coffee/csv_io.py",
        "tests/test_csv_io.py",
        # feat/log-emit-m5 (#108): emit wiring + cumulative guard update
        "src/bst_coffee/log_emit.py",
        "src/bst_coffee/pipeline_runner.py",
        "tests/test_log_emit.py",
        "tests/test_pipeline_runner.py",
        ".mcp.json",
        "src/bst_coffee/memory/mcp_server.py",
        "scripts/migrate_memory_md.py",
        "tests/test_memory_mcp.py",
        # P6 identity-gated authority (#205): playbook §2 key-path housekeeping fix.
        "knowledge/playbooks/p6-per-role-identities.md",
        # docs(adr): ADR-0001 memory metadata schema (Phase 1 of #207).
        "docs/adr/0001-memory-metadata-schema.md",
        "docs/adr/README.md",
        # feat/memory-index-210 (#210): bounded-cost index + generator + sidecar + tests.
        "scripts/gen-memory-index.py",
        "scripts/gen-memory-index.meta.yaml",
        "memory/INDEX.md",
        "memory.md",
        "tests/test_memory_index.py",
        # docs(memory): #212 memory-architecture playbook (Phase 1 task 4 of #207).
        "knowledge/playbooks/memory-architecture.md",
        "knowledge/playbooks/multi-repo-governance.md",
        # feat(coffee): #218 suggested retail price (--margin) in bst-coffee report.
        "src/bst_coffee/cost_report.py",
        "tests/test_cost_report.py",
        # feat(coffee): #220 itemized landed-cost model (coffee_cost + tests).
        "src/bst_coffee/coffee_cost.py",
        "tests/test_coffee_cost.py",
        # feat(coffee): #222 TOML rates config (config core + tests + example + ignore).
        "src/bst_coffee/config.py",
        "tests/test_config.py",
        "docs/bst-coffee.example.toml",
        ".gitignore",
        # feat(release): #224 private GitHub Release workflow on a version tag.
        ".github/workflows/release.yml",
        "src/bst_coffee/release.py",
        "tests/test_release.py",
        "README.md",
        # feat(coffee): #226 FX rate cache (fx_cache core + tests).
        "src/bst_coffee/fx_cache.py",
        "tests/test_fx_cache.py",
        # feat(coffee): #228 P1 export cost model (export_cost + quote + tests + research doc).
        "src/bst_coffee/export_cost.py",
        "tests/test_export_cost.py",
        "tests/test_quote_cli.py",
        "docs/research/coffee-export-cost-model.md",
        # feat(ops): #232 auto-refresh role+broker tokens via cron (OS-1).
        "scripts/refresh-role-tokens.sh",
        "scripts/refresh-role-tokens.meta.yaml",
        "scripts/install-role-token-cron.sh",
        "tests/test_refresh_role_tokens.py",
        "AGENTS.md",
        ".claude/ARCHITECT.md",
        ".claude/ENGINEER.md",
        ".claude/REVIEWER.md",
        "docs/governance/dev-glossary/glossary-source-v1.0.md",
        "docs/governance/dev-glossary/regulation.md",
        "docs/governance/dev-glossary/stage-readiness-checklist.md",
        "docs/governance/decisions/DEC-DEV-GLOSSARY-001-adopt-dev-glossary-as-bstsa-regulation.md",
        "tests/test_banner_extension.py",
        "tests/test_contributors.py",
        "tests/test_drive_cli.py",
        "tests/test_gh_shim.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_maw_controller.py",
        "tests/test_maw_mailbox.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_maw_status.py",
        "tests/test_maw_templates.py",
        "tests/test_memory_index.py",
        "tests/test_one_pane_rule.py",
        "tests/test_pipeline_runner.py",
        # docs: #285 refresh README + roadmap Status to current reality (NO-BUMP).
        "roadmap.html",
        # feat(mem): #243 Phase-2.1 retrieval — factored parser + pure search core + CLI.
        "src/bst_coffee/memory/parse.py",
        "src/bst_coffee/memory/search.py",
        "src/bst_coffee/memory/cli.py",
        "tests/test_memory_search.py",
        # chore(test): #352 systemic scope-guard anchor fix — PR-unique anchors in all 18 guards.
        "tests/test_scope_guard_anchors.py",
        # feat(bstgitea): #376 bstGitea localhost setup — docs + install scripts.
        "docs/bstGitea/localhost-architecture.md",
        "docs/bstGitea/cloud-migration-plan.md",
        "docs/bstGitea/mcp-integration-spec.md",
        "docs/bstGitea/self-hosted-runner-setup.md",
        "scripts/bstGitea_install.ps1",
        "scripts/bstGitea_install.meta.yaml",
        "scripts/bstGitea_create_bots.ps1",
        "scripts/bstGitea_create_bots.meta.yaml",
        "scripts/bstGitea_install_mcp.sh",
        "scripts/bstGitea_install_mcp.meta.yaml",
        # docs(collab): #5 M-BPRO-1 bPro transfer notes (T1+T3).
        "docs/collab/bpro/TRANSFER-001-controller-purity.md",
        "docs/collab/bpro/TRANSFER-003-execution-fencing.md",
        # skills: operator-defined playbooks recovered from the pre-sync local
        # branch (2026-07-10) — they existed on no remote and were cherry-picked
        # onto this branch before the cross-platform work began.
        "knowledge/playbooks/flowux-skill.md",
        "knowledge/playbooks/uxcss-skill.md",
        # feat(l0): native Windows support — POSIX assumptions removed from the
        # halt path and the nonce log, plus the PowerShell gate launcher.
        "scripts/bst-pre-tool-use.ps1",
        "scripts/bst-pre-tool-use.meta.yaml",
        "src/bst_coffee/l0/halt.py",
        # feat: native Windows support — platform launchers, the gate's
        # PowerShell counterpart, and the transport selection that reaches them.
        "scripts/respawn-agent.ps1",
        "scripts/respawn-agent.meta.yaml",
        # chore(encoding): repo-wide `encoding="utf-8"` on read_text/write_text
        # after the first Windows CI run (PR #402). Locale-default decoding
        # raised UnicodeDecodeError on cp1252. Cross-cutting by nature — these
        # entries are the cost of that, and are worth revisiting in an rrr:
        # a guard that lists half the repo no longer guards much.
        "scripts/refresh-manifests.py",
        "tests/test_l0_m6_adversarial.py",
        "tests/test_pre_push_gate.py",
        "tests/test_refresh_manifests.py",
        "tests/test_watcher_md.py",
        # guard-allowlist fixpoint: the guards' own files entered the diff
        "tests/test_maw_concurrency.py",
        "tests/test_memory_fts.py",
        "tests/test_status_board.py",
        # fix(security): gitignore/token hygiene, M6 gate name, CLAUDE.md
        "CLAUDE.md",
        "scripts/install-git-hooks.meta.yaml",
        "scripts/install-git-hooks.sh",
        "tests/test_adr_index.py",
        "scripts/check-memory-index.meta.yaml",
        "scripts/check-memory-index.py",
        "scripts/pre-push-gate.sh",
        "tests/test_self_description.py",
        "scripts/fix_mcp_gitea_tokens.meta.yaml",
        "scripts/fix_mcp_gitea_tokens.sh",
        "scripts/refresh-gitea-mirror.meta.yaml",
        "scripts/refresh-gitea-mirror.sh",
        "scripts/win-hosts.sh",
        "scripts/win-ps.sh",
        "scripts/win-service.sh",
        "scripts/install-role-token-cron.meta.yaml",
        "scripts/install-token-cron.meta.yaml",
        "scripts/migrate_memory_md.meta.yaml",
        "scripts/mint-manifest.meta.yaml",
        "scripts/shim/broker-token.meta.yaml",
        "scripts/shim/gh.meta.yaml",
        "scripts/shim/git-credential-broker.meta.yaml",
        "scripts/win-hosts.meta.yaml",
        "scripts/win-ps.meta.yaml",
        "scripts/win-service.meta.yaml",
        # Rule 13a made executable: fails on a tracked one_time_fix script
        # (which is how fix_mcp_gitea_tokens.sh reached this branch) and on a
        # script with no sidecar. Added deliberately, not by bulk-widening.
        "tests/test_script_retention.py",
        # 14 credential files under keys/ were ignored only by an UNTRACKED
        # keys/.gitignore. It is committed here, and the root .gitignore now
        # carries the same patterns so the protection survives its deletion.
        "keys/.gitignore",
        "tests/test_keys_are_ignored.py",
    }
    anchor = frozenset(
        {"src/bst_coffee/l0/hook_gate.py", "scripts/bst-pre-tool-use.sh"}
    )
    if not files & anchor:
        pytest.skip(
            "not on the feat/l0-m0-g1-hook-wiring PR branch (anchor files not in diff)"
        )
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"


# ---------------------------------------------------------------------------
# #484: the interpreter option-walk bypass, proved closed at the boundary
# ---------------------------------------------------------------------------


#: The string unique to the thing under test. Exit codes alone do not
#: discriminate: a gate refusing on any unrelated property yields the same
#: five numbers while leaving #484 open. Demonstrated, not assumed.
_INLINE_C_REASON = "inline_program_text:python3:-c"


def test_an_unlisted_valued_interpreter_flag_is_refused_at_the_hook_boundary(
    tmp_path: Path,
) -> None:
    """#484 at the real deployment boundary: subprocess, exit codes, nonce-log.

    `AGENTS.md`'s M6 gate is `test_m6_enforcement_e2e` above, which this branch
    already passes. This is the additional subprocess sibling #484's own test
    list asked for, and it earns its place on one axis no in-process test can
    reach: the **exit code**. The same refusal exits 2 under `BST_L0_ENFORCE=1`
    and 1 without it — exactly the #65 shape, a denied verdict that exited
    audit-only and so blocked nothing.

    Every refusal asserts the REASON STRING, not merely the exit code. Exit
    codes alone are satisfiable by a gate with NO inline-program detection at
    all: one refusing on some unrelated property yields the same five numbers
    while leaving #484 wide open. `inline_program_text:python3:-c` is the
    string unique to the thing under test.

    All five calls share ONE manifest and ONE nonce-log. Note what that does
    and does not buy: no verdict path reads the nonce log (#5 was demoted to
    audit-only in PR #75), and no latch survives a call, because each is a
    fresh process. What call 5 uniquely covers is an ALLOW issued **after the
    nonce-log file exists on disk** — call 1 runs before it is created and
    calls 2-4 expect DENY, so a bricked log would be masked everywhere else.
    That is the #68-B3 shape.
    """
    priv, pub = _gen_keypair()
    manifest_path = tmp_path / "manifest.json"
    pubkey_path = tmp_path / "operator.pub.pem"
    nonce_log = tmp_path / "nonce.json"

    _write_pubkey(pub, pubkey_path)
    _write_manifest(
        priv=priv,
        path=manifest_path,
        capabilities={
            # Broad enough to reach the walk, plus the `uv run` wrapper.
            # Deliberately NOT asserted to mirror a real seat manifest: those
            # are gitignored, so the claim could not be checked from the tree
            # and would rot silently. It does not matter for the refusals
            # either — `_bash_exec_hazard` runs BEFORE the capability lookup,
            # so calls 2-4 refuse under any manifest including an empty one.
            # The grant is load-bearing only for the two ALLOWs.
            "bash_exec": ["python3 *", "uv run *"],
        },
        nonce="nonce-484-e2e",
    )

    env = {
        "BST_MANIFEST_PATH": str(manifest_path),
        "BST_OPERATOR_PUBKEY_PATH": str(pubkey_path),
        "BST_L0_ENFORCE": "1",
    }

    def run(command: str) -> subprocess.CompletedProcess:
        return _run_hook(
            tool_name="Bash",
            tool_input={"command": command},
            env=env,
            nonce_log_path=nonce_log,
        )

    # 1. POSITIVE CONTROL. An admissible interpreter call must exit 0. If this
    #    fails, the harness is broken and every refusal below means nothing.
    r1 = run("python3 script.py")
    assert r1.returncode == 0, (
        f"control: a plain script invocation must ALLOW at the boundary; "
        f"got {r1.returncode} stderr={r1.stderr!r}"
    )

    # 2. BASELINE. The spelling the gate has always refused.
    r2 = run("python3 -c 'print(1)'")
    assert r2.returncode == 2, (
        f"baseline: inline program text must exit 2 under BST_L0_ENFORCE=1; "
        f"got {r2.returncode} stderr={r2.stderr!r}"
    )
    assert _INLINE_C_REASON in r2.stderr, (
        f"the baseline must be refused AS inline program text, not for some "
        f"other property; stderr={r2.stderr!r}"
    )

    # 3. THE BYPASS (#484). An unlisted VALUED flag ended the walk before `-c`
    #    was ever examined, and real python executed the body.
    r3 = run("python3 --check-hash-based-pycs always -c 'print(1)'")
    assert r3.returncode == 2, (
        f"#484: an unlisted valued flag must not hide -c at the boundary; "
        f"got {r3.returncode} stderr={r3.stderr!r}"
    )
    assert _INLINE_C_REASON in r3.stderr, (
        f"#484: the refusal must carry the SAME reason as the un-prefixed "
        f"baseline. A different reason means the flag still hides `-c` and "
        f"something unrelated refused the command; stderr={r3.stderr!r}"
    )

    # 4. The same bypass through the wrapper recursion every manifest grants.
    r4 = run("uv run python3 --check-hash-based-pycs always -c 'print(1)'")
    assert r4.returncode == 2, (
        f"#484: the bypass must stay closed through `uv run`; "
        f"got {r4.returncode} stderr={r4.stderr!r}"
    )
    assert _INLINE_C_REASON in r4.stderr, (
        f"#484: the wrapper recursion must reach the same refusal; stderr={r4.stderr!r}"
    )

    # 5. The #68-B3 control: the only ALLOW issued AFTER the nonce-log file
    #    exists on disk. Call 1 runs before it is created and calls 2-4 expect
    #    DENY, so a file-backed nonce that bricks the session is masked
    #    everywhere except here. NOT a "latch" control — no verdict path reads
    #    the nonce log, and each call is a fresh process, so none could latch.
    r5 = run("python3 -m pytest --version")
    assert r5.returncode == 0, (
        f"#68-B3: an admissible call must still ALLOW once the nonce-log file "
        f"exists on disk; got {r5.returncode} stderr={r5.stderr!r}"
    )
