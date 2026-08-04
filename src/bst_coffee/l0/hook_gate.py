"""PreToolUse hook gate — invoked by scripts/bst-pre-tool-use.sh.

Reads Claude Code PreToolUse JSON from stdin, maps the tool call to a
(capability, target) pair, consults the ToolShim, and exits 0 (ALLOW) or
1 (block).

Capability mapping
------------------
Claude Code tools map to the shim's semantic capability grammar:

  Edit, Write, NotebookEdit  →  "file_write",  tool_input["file_path"]
  Bash                       →  "bash_exec",   tool_input["command"]
  <other>                    →  tool_name.lower(), json(tool_input)

Read-only tools (Read, Glob, Grep, LS, WebSearch, WebFetch, TodoRead,
NotebookRead) pass through without consulting the shim.

Nonce persistence
-----------------
The shim's SpentNonceLog is in-memory; the hook spawns a fresh process per
call.  To maintain replay protection across calls in the same Claude Code
session, spent nonces are persisted to BST_NONCE_LOG_PATH (default:
/tmp/bst-nonce-{PPID}.json).  The file is created on first ALLOW and read
on every subsequent invocation.

Mapping gap
-----------
Bash command strings are used verbatim as the target, and the capability
matcher is ``fnmatch``.  Semantic Bash intent extraction (e.g. gh_pr_create →
repo) is still a follow-up (M0-G1 note).

This note used to end "Operators must grant exact commands (e.g.
``bash_exec: ["git status"]``)" — an instruction, to a human, with nothing
enforcing it.  The shipped manifests granted ``git *``, which admits
``git -c alias.x='!sh' x``: arbitrary shell, and therefore every other
capability plus the ``file_write`` fence.  The gap was documented and then
walked into, because a docstring is not a mechanism.

Since #426 the shim refuses shell-escape forms in ``_bash_exec_hazard`` BEFORE
consulting any capability, so no grant — however broad, and however
un-reviewable, given ``keys/`` is gitignored — can authorize them.  Narrow
grants remain good practice and are now defence in depth rather than the thing
holding the line.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

from bst_coffee.l0.shim import SpentNonceLog, ToolShim, Verdict

# Tools whose calls are read-only — always pass through.
_PASSTHROUGH_TOOLS = frozenset(
    {
        "Read",
        "Glob",
        "Grep",
        "LS",
        "WebSearch",
        "WebFetch",
        "TodoRead",
        "NotebookRead",
        "TodoWrite",  # metadata only, no file mutation
        "ToolSearch",  # deferred-tool schema loader; read-only metadata
    }
)


def _extract(tool_name: str, tool_input: dict) -> tuple[str, str]:
    """Map a Claude Code tool call to (capability, target) for the shim."""
    if tool_name in ("Edit", "Write", "NotebookEdit"):
        return "file_write", str(tool_input.get("file_path", ""))
    if tool_name == "Bash":
        return "bash_exec", str(tool_input.get("command", ""))
    # MCP tools (mcp__<server>__<tool>) → capability "mcp_tool", target = tool name.
    # Manifests grant patterns like "mcp__gitea__*" under the "mcp_tool" key.
    if tool_name.startswith("mcp__"):
        return "mcp_tool", tool_name.lower()
    return tool_name.lower(), json.dumps(tool_input, sort_keys=True)


# ---------------------------------------------------------------------------
# File-backed nonce log (persists across per-call hook processes)
# ---------------------------------------------------------------------------


def _should_enforce() -> bool:
    """Return True only when BST_L0_ENFORCE=1 and a manifest path is configured.

    Requires both conditions so that panes without a wired manifest stay in
    audit-only mode even if the flag is set — prevents bricking sessions that
    haven't had manifest infrastructure provisioned yet.
    """
    return os.environ.get("BST_L0_ENFORCE") == "1" and bool(
        os.environ.get("BST_MANIFEST_PATH")
    )


def _nonce_log_path() -> Path:
    env_path = os.environ.get("BST_NONCE_LOG_PATH")
    if env_path:
        return Path(env_path)
    ppid = os.getppid()
    # tempfile.gettempdir() rather than a literal "/tmp": on Windows there is no
    # /tmp, so the literal produced an unwritable path, _save_nonce_log()
    # swallowed the OSError, and replay protection silently degraded to
    # single-call scope. Resolves to /tmp on POSIX, %TEMP% on Windows.
    return Path(tempfile.gettempdir()) / f"bst-nonce-{ppid}.json"


def _load_nonce_log() -> SpentNonceLog:
    path = _nonce_log_path()
    log = SpentNonceLog()
    if path.exists():
        try:
            spent = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(spent, list):
                for nonce in spent:
                    log.record(nonce)
        except (json.JSONDecodeError, OSError):
            pass
    return log


def _save_nonce_log(log: SpentNonceLog) -> None:
    path = _nonce_log_path()
    spent = list(log.all_nonces())
    tmp = path.with_suffix(".tmp")
    try:
        tmp.write_text(json.dumps(spent), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------


def main() -> int:
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw)
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"bst-hook: invalid JSON from stdin: {exc}", file=sys.stderr)
        return 2 if _should_enforce() else 1  # fail-closed

    tool_name: str = payload.get("tool_name", "")
    tool_input: dict = payload.get("tool_input", {})

    if tool_name in _PASSTHROUGH_TOOLS:
        return 0

    capability, target = _extract(tool_name, tool_input)
    nonce_log = _load_nonce_log()

    shim = ToolShim.from_env(nonce_log=nonce_log)
    _save_nonce_log(
        nonce_log
    )  # nonce recorded at session init; persist before first call
    result = shim.check_call(tool=capability, target=target)

    if result.verdict is Verdict.ALLOW:
        return 0

    reason = result.reason or result.trigger_clause or result.verdict.name
    print(
        f"bst-hook: {result.verdict.name} — {capability} on {target!r} [{reason}]",
        file=sys.stderr,
    )
    return (
        2 if _should_enforce() else 1
    )  # exit 2 blocks in Claude Code; exit 1 is audit-only


if __name__ == "__main__":
    sys.exit(main())
