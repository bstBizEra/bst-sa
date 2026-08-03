#!/usr/bin/env bash
# BST-SA: win-hosts.sh
# Add an entry to the Windows hosts file from WSL.
# Primary path: gsudo (triggers UAC once, user must be at Windows desktop).
# Usage: win-hosts.sh "127.0.0.1 gitea.bst.local"

set -euo pipefail

ENTRY=${1:-}
if [[ -z "$ENTRY" ]]; then
    echo "Usage: $0 \"<ip> <hostname>\"" >&2
    exit 1
fi

HOSTS=/mnt/c/Windows/System32/drivers/etc/hosts
GSUDO="/mnt/c/Program Files/gsudo/Current/gsudo.exe"

# Already there?
if grep -qF "$ENTRY" "$HOSTS" 2>/dev/null; then
    echo "Already in hosts: $ENTRY"
    exit 0
fi

# Derive just the hostname for the idempotency check
HOSTNAME=$(echo "$ENTRY" | awk '{print $2}')

if grep -qF "$HOSTNAME" "$HOSTS" 2>/dev/null; then
    echo "Hostname $HOSTNAME already mapped (different IP?) — check manually:"
    grep "$HOSTNAME" "$HOSTS" | tr -d '\r'
    exit 0
fi

echo "Adding to hosts: $ENTRY"
"$GSUDO" powershell.exe -NoProfile -NonInteractive \
    -Command "Add-Content -Path 'C:\Windows\System32\drivers\etc\hosts' -Value \"\`n${ENTRY}\"" 2>&1 | tr -d '\r'

# Verify
sleep 1
if grep -qF "$ENTRY" "$HOSTS" 2>/dev/null; then
    echo "Confirmed in hosts: $ENTRY"
else
    echo "Write may have silently failed — run manually in elevated PowerShell:" >&2
    echo "  Add-Content 'C:\Windows\System32\drivers\etc\hosts' \"\`n${ENTRY}\"" >&2
    exit 1
fi
