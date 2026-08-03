#!/usr/bin/env bash
# BST-SA: win-ps.sh
# Run a PowerShell command or .ps1 file from WSL bash.
# Usage:
#   win-ps.sh cmd  "Get-Date"
#   win-ps.sh file "C:\scripts\deploy.ps1" [-Arg value ...]
#   win-ps.sh elev "Restart-Service gitea"    # elevated via gsudo

set -euo pipefail

MODE=${1:-cmd}
shift

GSUDO=/mnt/c/Program\ Files/gsudo/Current/gsudo.exe

case "$MODE" in
    cmd)
        powershell.exe -NoProfile -NonInteractive -Command "$*" 2>&1 | tr -d '\r'
        ;;
    file)
        WIN_PATH=$(wslpath -w "$1" 2>/dev/null || echo "$1")
        shift
        powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$WIN_PATH" "$@" 2>&1 | tr -d '\r'
        ;;
    elev)
        "$GSUDO" powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$*" 2>&1 | tr -d '\r'
        ;;
    *)
        echo "Usage: $0 <cmd|file|elev> <command-or-path> [args...]" >&2
        exit 1
        ;;
esac
