#!/usr/bin/env bash
# BST-SA PreToolUse gate — invoked by Claude Code before every tool call.
# Reads PreToolUse JSON from stdin; exits 0 (allow) or 1 (block).
# Requires BST_MANIFEST_PATH and BST_OPERATOR_PUBKEY_PATH in the environment.
set -euo pipefail
exec uv run python -m bst_coffee.l0.hook_gate "$@"
