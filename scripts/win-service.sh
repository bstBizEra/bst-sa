#!/usr/bin/env bash
# BST-SA: win-service.sh
# Manage Windows services from WSL via pre-registered elevated scheduled task.
# Usage: win-service.sh <status|start|stop|restart> <service-name>
# status: no elevation needed.  start/stop/restart: uses BST_RestartService task.

set -euo pipefail

ACTION=${1:-status}
SERVICE=${2:-gitea}

case "$ACTION" in
    status)
        sc.exe query "$SERVICE" 2>&1 | grep -i "STATE" | tr -d '\r' | xargs
        ;;
    start|stop|restart)
        echo "${ACTION} ${SERVICE}" > /mnt/c/tmp/bst_service_action.txt
        schtasks.exe /Run /TN "BST_RestartService" > /dev/null
        echo "Triggered: ${ACTION} ${SERVICE}"
        sleep 3
        sc.exe query "$SERVICE" 2>&1 | grep -i "STATE" | tr -d '\r' | xargs
        ;;
    *)
        echo "Usage: $0 <status|start|stop|restart> <service-name>" >&2
        exit 1
        ;;
esac
