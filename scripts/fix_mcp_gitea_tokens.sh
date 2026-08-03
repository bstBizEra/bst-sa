#!/usr/bin/env bash
# BST-SA: wire per-seat Gitea PATs into agent MCP configs.
# Run once as root or bst-agent.
set -euo pipefail

SCRATCH=/tmp/claude-1000/-opt/1ebfc05c-4d91-4122-86b8-b666b25e1bad/scratchpad

cp "$SCRATCH/a1.json" /opt/bst-sa/agents/1/.mcp.json && echo "agent 1 (ARCHI) updated"
cp "$SCRATCH/a3.json" /opt/bst-sa/agents/3/.mcp.json && echo "agent 3 (REV) updated"

echo "Verifying..."
python3 -c "
import json
for n,f in [(1,'/opt/bst-sa/agents/1/.mcp.json'),(3,'/opt/bst-sa/agents/3/.mcp.json')]:
    d=json.load(open(f))
    tok=d['mcpServers']['gitea']['env']['GITEA_TOKEN']
    print(f'  agent {n}: {tok[:8]}...')
"
