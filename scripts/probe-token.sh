#!/usr/bin/env bash
# Token health probe for bst-agent sessions.
# Reads keys/.gh-token (broker file, 640 vily:bst-agent, gitignored).
# Exit 0 = token valid. Exit 1 = stale or missing.
# Usage: bash scripts/probe-token.sh || echo "Token stale — run OS-1 cron"
# BST_REPO_ROOT override allows test harness to inject a fake root.
REPO_ROOT="${BST_REPO_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
TOKEN_FILE="$REPO_ROOT/keys/.gh-token"

if [ ! -f "$TOKEN_FILE" ]; then
    echo "BST-PROBE: keys/.gh-token not found" >&2
    exit 1
fi

TOKEN=$(cat "$TOKEN_FILE")
if [ -z "$TOKEN" ]; then
    echo "BST-PROBE: keys/.gh-token is empty" >&2
    exit 1
fi

if GH_TOKEN="$TOKEN" gh auth status --hostname github.com >/dev/null 2>&1; then
    echo "BST-PROBE: token valid"
    exit 0
else
    echo "BST-PROBE: token stale — re-run OS-1 cron: bash scripts/refresh-role-tokens.sh" >&2
    exit 1
fi
