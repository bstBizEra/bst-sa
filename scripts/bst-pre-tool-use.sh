#!/usr/bin/env bash
# BST-SA PreToolUse gate — invoked by Claude Code before every tool call.
# Reads PreToolUse JSON from stdin; exits 0 (allow) or 2 (block / DENY).
# Requires BST_MANIFEST_PATH and BST_OPERATOR_PUBKEY_PATH in the environment.
#
# Fail-closed interpreter resolution (issue #139): under the fenced bst-agent
# panes `uv` may be off PATH. A bare `exec uv …` then dies 127, which Claude
# Code treats as a non-blocking hook exit — the L0 gate fails OPEN. So we
# resolve an interpreter via the chain uv -> project .venv/bin/python -> python3
# BEFORE exec; if NONE resolves we DENY (exit 2) loudly — never 127, never
# proceed. When an interpreter resolves, exec preserves hook_gate's own exit
# code (incl. 2 = DENY).
#
# Hardening (issue #144): `command -v uv` only proves the LAUNCHER exists. If
# uv is on PATH but its managed Python is missing/corrupt/network-gated, an
# `exec uv run …` exits non-2 (typically 1) — which Claude Code again treats as
# non-blocking → fails OPEN, the same doctrine violation via a different
# trigger. So the uv branch now runs a cheap pre-flight probe (`uv run python
# -c ''`) that proves a Python actually LAUNCHES; on failure we fall through to
# .venv/bin/python then python3, and DENY (exit 2) only if the whole chain has
# no working interpreter. The probe is if-guarded (part of the `if` condition),
# so a failing probe yields a false test and falls through — it never aborts
# under `set -e` (an uncaught abort would exit non-2 and RE-OPEN the gate).
set -euo pipefail

# Resolve the project venv python relative to this script (scripts/ -> repo root),
# using only bash builtins so it works even with an empty PATH.
here="${BASH_SOURCE[0]%/*}"
if [ "$here" = "${BASH_SOURCE[0]}" ]; then
    # BASH_SOURCE had no slash (invoked as a bare name) — treat as cwd.
    here="."
fi
venv_py="${here}/../.venv/bin/python"

# `command -v` returns non-zero when not found; placing it in the `if` test
# keeps `set -e` from aborting on a missing candidate. The `&& uv run python
# -c ''` probe (issue #144) likewise sits inside the `if` condition: if uv's
# managed Python is broken the probe exits non-zero, the compound test is false,
# and we fall through to the next candidate — never an abort, never a non-2
# pass-through that would fail OPEN.
#
# Third trigger (found 2026-08-02): the #144 probe proves a Python *launches*,
# not that it can IMPORT the gate. A bare `python3` on PATH from outside the
# project resolves and runs, then dies with ModuleNotFoundError: no module
# named 'bst_coffee' — exit 1, which Claude Code again treats as non-blocking,
# so the gate fails OPEN through a third route neither #139 nor #144 closed.
# Every candidate below therefore probes the IMPORT, not the interpreter. A
# candidate that cannot import the gate is not a candidate.
probe='import bst_coffee.l0.hook_gate'
if command -v uv >/dev/null 2>&1 && uv run python -c "$probe" >/dev/null 2>&1; then
    exec uv run python -m bst_coffee.l0.hook_gate "$@"
elif [ -x "$venv_py" ] && "$venv_py" -c "$probe" >/dev/null 2>&1; then
    exec "$venv_py" -m bst_coffee.l0.hook_gate "$@"
elif command -v python3 >/dev/null 2>&1 && python3 -c "$probe" >/dev/null 2>&1; then
    exec python3 -m bst_coffee.l0.hook_gate "$@"
fi

# No interpreter resolved — fail CLOSED. Exit 2 so Claude Code blocks the tool
# call; never exit 127 (which would let the call proceed unenforced) and never
# exit 1 (which a ModuleNotFoundError would otherwise produce).
echo "BST L0 FAIL-CLOSED: no python interpreter can import the gate (tried uv, ${venv_py}, python3) — denying tool call" >&2
exit 2
