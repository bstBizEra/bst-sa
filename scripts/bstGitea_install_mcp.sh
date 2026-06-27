#!/usr/bin/env sh
# bstGitea_install_mcp.sh — install gitea-mcp (Gitea MCP server binary) to PATH
#
# Install strategy (attempted in order):
#   1. Official Go binary — gitea.com/gitea/gitea-mcp releases
#        Native Go binary, no runtime deps, officially maintained by the Gitea team.
#   2. npm fallback — @amonstack/gitea-mcp (third-party, Jun 2026)
#        Requires Node.js ≥18 + npm. Broader tool count possible but provenance is
#        amonstack, not the Gitea project. Verify tool list before production use.
#
# Usage:
#   sudo sh bstGitea_install_mcp.sh
#
#   To install without sudo (user-local):
#   mkdir -p ~/.local/bin
#   INSTALL_DIR=$HOME/.local/bin sh bstGitea_install_mcp.sh
#   (ensure ~/.local/bin is on PATH)

set -e

INSTALL_DIR="${INSTALL_DIR:-/usr/local/bin}"
BIN="${INSTALL_DIR}/gitea-mcp"

# ── Step 1: Detect OS and arch ────────────────────────────────────────────
echo '[1/6] Detecting OS and architecture ...'
OS_RAW="$(uname -s)"
ARCH_RAW="$(uname -m)"

case "$OS_RAW" in
    Linux)  OS=linux  ;;
    Darwin) OS=darwin ;;
    *)
        echo "ERROR: Unsupported OS: $OS_RAW" >&2
        exit 1
        ;;
esac

case "$ARCH_RAW" in
    x86_64)           ARCH=amd64 ;;
    aarch64 | arm64)  ARCH=arm64 ;;
    *)
        echo "ERROR: Unsupported arch: $ARCH_RAW" >&2
        exit 1
        ;;
esac

echo "  OS: $OS  arch: $ARCH"

# ── Step 2: Check for existing installation ──────────────────────────────────────
echo '[2/6] Checking for existing gitea-mcp ...'
if command -v gitea-mcp >/dev/null 2>&1; then
    EXISTING="$(command -v gitea-mcp)"
    VERSION_OUT="$(gitea-mcp --version 2>&1 || echo '(version flag not supported)')"
    echo "  Already installed: $EXISTING"
    echo "  Version: $VERSION_OUT"
    echo "  Remove it or set INSTALL_DIR to a different directory to reinstall."
    exit 0
fi
echo '  Not found — proceeding with install.'

# ── try_official_binary ─────────────────────────────────────────────────────
# Returns 0 on success (binary installed), 1 on any failure.
# Sets INSTALL_METHOD in the outer scope on success.
try_official_binary() {
    API_URL='https://gitea.com/api/v1/repos/gitea/gitea-mcp/releases?limit=1'
    echo "  Fetching latest release from $API_URL ..."

    RAW="$(curl -sf "$API_URL" 2>/dev/null)" || {
        echo '  WARNING: gitea.com API unreachable.'
        return 1
    }

    # Parse tag_name from JSON — handles both compact and pretty-printed output.
    TAG="$(printf '%s' "$RAW" \
        | tr -d '\n\r\t ' \
        | grep -o '"tag_name":"[^"]*"' \
        | head -1 \
        | sed 's/"tag_name":"//;s/".*//')"

    if [ -z "$TAG" ]; then
        echo '  WARNING: Could not parse release tag from API response.'
        return 1
    fi
    echo "  Latest tag: $TAG"

    BINARY_NAME="gitea-mcp-${OS}-${ARCH}"
    DOWNLOAD_URL="https://gitea.com/gitea/gitea-mcp/releases/download/${TAG}/${BINARY_NAME}"
    echo "  Downloading $DOWNLOAD_URL ..."

    TMP_BIN="$(mktemp)"
    # shellcheck disable=SC2064
    trap "rm -f '$TMP_BIN'" EXIT

    if ! curl -fSL "$DOWNLOAD_URL" -o "$TMP_BIN" 2>/dev/null; then
        echo '  WARNING: Binary download failed.'
        echo "  The release asset name may differ — check manually:"
        echo "  https://gitea.com/gitea/gitea-mcp/releases"
        return 1
    fi

    install -m 755 "$TMP_BIN" "$BIN"
    trap - EXIT
    rm -f "$TMP_BIN"

    INSTALL_METHOD="official binary — gitea.com/gitea/gitea-mcp ${TAG}"
    return 0
}

# ── Step 3: Attempt official binary ─────────────────────────────────────────────
echo '[3/6] Trying official Go binary from gitea.com/gitea/gitea-mcp ...'
INSTALL_METHOD=''

if try_official_binary; then
    echo "  Official binary installed → $BIN"
else
    # ── Step 4: npm fallback ──────────────────────────────────────────────
    echo ''
    echo '[4/6] Official binary unavailable — falling back to npm (@amonstack/gitea-mcp)'
    echo ''
    echo '  ┌─ COVERAGE TRADE-OFFS ───────────────────────────────────┐'
    echo '  │ Official binary   native Go, no runtime deps, Gitea-team      │'
    echo '  │ npm fallback      @amonstack/gitea-mcp (third-party, Jun 2026)│'
    echo '  │                   requires Node.js ≥18; broader tool count     │'
    echo '  │                   possible — verify with: gitea-mcp list-tools │'
    echo '  └───────────────────────────────────────────────────────────────'
    echo ''

    if ! command -v npm >/dev/null 2>&1; then
        echo 'ERROR: npm is not installed and the official binary was unavailable.' >&2
        echo '       Options:' >&2
        echo '         a) Install Node.js ≥18, then re-run this script.' >&2
        echo '         b) Download the binary manually from:' >&2
        echo '            https://gitea.com/gitea/gitea-mcp/releases' >&2
        exit 1
    fi

    npm install -g @amonstack/gitea-mcp
    INSTALL_METHOD='npm — @amonstack/gitea-mcp (third-party; verify tool provenance)'
fi

# ── Step 5: Verify ────────────────────────────────────────────────────────────────
echo '[5/6] Verifying installation ...'
if ! command -v gitea-mcp >/dev/null 2>&1; then
    echo "ERROR: gitea-mcp not on PATH after install." >&2
    echo "       If INSTALL_DIR=$INSTALL_DIR is not in your PATH, add it:" >&2
    echo "         export PATH=\"$INSTALL_DIR:\$PATH\"" >&2
    exit 1
fi
VERSION_OUT="$(gitea-mcp --version 2>&1 || echo '(--version not supported by this build)')"
echo "  Binary : $(command -v gitea-mcp)"
echo "  Version: $VERSION_OUT"
echo "  Method : $INSTALL_METHOD"

# ── Step 6: Next steps ─────────────────────────────────────────────────────────────
echo ''
echo '[6/6] NEXT STEPS'
echo '────────────────────────────────────────────────────────────────────'
echo '  1. Export env vars before starting the MCP server:'
echo ''
echo "       export GITEA_BASE_URL='http://localhost:3030'"
echo "       export GITEA_TOKEN='\$(cat /opt/bst-sa/keys/gitea-pat-<seat>)'"
echo ''
echo '  2. Confirm connectivity:'
echo ''
echo '       gitea-mcp --version'
echo ''
echo '  3. Wire into Claude Code (~/.claude/settings.json, mcpServers key):'
echo ''
echo '       "gitea": {'
echo '         "command": "gitea-mcp",'
echo '         "args":    ["stdio"],'
echo '         "env": {'
echo '           "GITEA_BASE_URL": "http://localhost:3030",'
echo '           "GITEA_TOKEN":    "<bot-PAT>"'
echo '         }'
echo '       }'
echo ''
echo '  4. See docs/bstGitea/mcp-integration-spec.md §2 for the full'
echo '     config reference, tool coverage matrix, and PAT scope requirements.'
echo '────────────────────────────────────────────────────────────────────'
echo ''
echo "Done. Installed via: $INSTALL_METHOD"
