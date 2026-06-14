#!/bin/bash
# refresh-role-tokens.sh — cron-safe retained wrapper re-minting ALL token files
# in one pass: the three per-role bot tokens (keys/.gh-token-{archi,engin,rev} via
# role-token.sh, which self-writes) PLUS the bst-sa-agent broker token
# (keys/.gh-token via agent-token.sh, which emits on stdout). Ends the manual
# hourly re-mints (OS-1 / #232) and SUPERSEDES the #185 broker-only cron.
#
# Cron-safety & security:
#   - set -u (NOT set -e): attempt all four mints, collect failures, never abort
#     the rest on one failure; exit non-zero ONLY on a real mint failure.
#   - set +x: never trace commands (would expose mint internals); no token is ever
#     echoed. A mint token transits stdout → its dest file ONLY (role-token.sh
#     self-writes; the broker via _mint_to); the wrapper is SILENT on success.
#   - Per-token status logged to a rotating log OUTSIDE keys/ (BST_ROLE_TOKEN_LOG,
#     default /tmp/...): only the ISO timestamp + role + OK|FAIL[: <stderr>] — the
#     mint tokens go to stdout, errors to stderr, so the log holds NO token.
#   - Tokens stay 640 vily:bst-agent (role-token.sh + the broker chgrp/chmod).
#
# Testable seam: the role list, mint commands, keys dir, and log path are all
# env-overridable (defaulting to the real ones), so a test runs this against MOCK
# mints with no network / no real keys (see tests/test_refresh_role_tokens.py).
set -u
set +x

ROLES="${BST_ROLES:-archi engin rev}"
KEYS_DIR="${BST_KEYS_DIR:-/opt/bst-sa/keys}"
ROLE_TOKEN_CMD="${BST_ROLE_TOKEN_CMD:-${KEYS_DIR}/role-token.sh}"
BROKER_MINT_CMD="${BST_BROKER_MINT_CMD:-${KEYS_DIR}/agent-token.sh}"
LOG_FILE="${BST_ROLE_TOKEN_LOG:-/tmp/bst-role-token-refresh.log}"
BROKER_FILE="${KEYS_DIR}/.gh-token"

ERR_TMP="${TMPDIR:-/tmp}/bst-role-token-refresh.err.$$"
trap 'rm -f "$ERR_TMP" "$BROKER_FILE.refresh.tmp"' EXIT

_log() {
    # Append one status line (ISO-ts + message). Only status/stderr — never a token.
    printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" >> "$LOG_FILE" 2>/dev/null || true
}

_err_tail() {
    # First ~200 chars of captured stderr, newlines flattened. Token-free: mint
    # tokens transit stdout, only errors land on stderr.
    tr '\n' ' ' < "$ERR_TMP" 2>/dev/null | cut -c1-200
}

_mint_to() {
    # _mint_to <dest> <generator-cmd...> — for a mint that EMITS on stdout: capture
    # stdout (the token) to a tmp in the dest dir, atomic-mv to <dest>, group-fix +
    # 640. Returns non-zero (writing nothing) on a failed/empty mint. The token
    # transits stdout → tmp → dest ONLY — never the wrapper's stdout or the log.
    local dest="$1"
    shift
    local tmp="$dest.refresh.tmp"
    if "$@" > "$tmp" 2>"$ERR_TMP" && [ -s "$tmp" ]; then
        mv -f "$tmp" "$dest"
        chgrp bst-agent "$dest" 2>/dev/null || true
        chmod 640 "$dest" 2>/dev/null || true
        return 0
    fi
    rm -f "$tmp"
    return 1
}

# Rotate the log at ~1 MB (single generation) so cron logging never grows unbounded.
if [ -f "$LOG_FILE" ]; then
    _size=$(wc -c < "$LOG_FILE" 2>/dev/null || echo 0)
    if [ "${_size:-0}" -gt 1048576 ]; then
        mv -f "$LOG_FILE" "$LOG_FILE.1" 2>/dev/null || true
    fi
fi

failures=""

# --- the three per-role tokens ---------------------------------------------
# role-token.sh self-writes keys/.gh-token-<role> (640 vily:bst-agent) AND echoes
# the token on stdout — so discard stdout (>/dev/null) to keep the wrapper silent.
for role in $ROLES; do
    if "$ROLE_TOKEN_CMD" "$role" >/dev/null 2>"$ERR_TMP"; then
        _log "$role OK"
    else
        _log "$role FAIL: $(_err_tail)"
        failures="$failures $role"
    fi
done

# --- the broker token (bst-sa-agent) ---------------------------------------
# agent-token.sh emits the broker token on stdout → atomic-write to keys/.gh-token.
if _mint_to "$BROKER_FILE" "$BROKER_MINT_CMD"; then
    _log "broker OK"
else
    _log "broker FAIL: $(_err_tail)"
    failures="$failures broker"
fi

if [ -n "$failures" ]; then
    # One-line, TOKEN-FREE stderr summary so cron MAILTO surfaces a real failure.
    printf 'refresh-role-tokens: mint FAILED for:%s (see %s)\n' "$failures" "$LOG_FILE" >&2
    exit 1
fi
exit 0
