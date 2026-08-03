#!/usr/bin/env bash
# refresh-gitea-mirror.sh — re-arm the bstGitea pull-mirror of BizEraERP/bst-sa.
#
# Root cause it fixes (found 2026-07-08, team-exercise #1): the mirror's remote
# URL embeds a GitHub App installation token (oauth2:ghs_...) which expires in
# ~1h, so the 8h mirror cron fails forever and SILENTLY (mirror-sync returns
# 200 and stamps mirror_updated while fetch fails). This script re-mints a
# fresh App token via the existing broker (keys/agent-token.sh), rewrites the
# server-side remote URL, triggers a sync, and VERIFIES main actually advanced
# to the GitHub head — fail-loud, never fail-silent.
#
# Run as vily (key material is vily-600). Safe to re-run any time.
# Suggested cron (vily):  17 * * * * /opt/bst-sa/scripts/refresh-gitea-mirror.sh >> /tmp/gitea-mirror-refresh.log 2>&1
set -euo pipefail

REPO_CFG="/mnt/c/laragon/www/bstGitea/data/gitea-repositories/bst-sa/bst-sa.git/config"
GITEA="http://localhost:3030"
PAT_FILE="/opt/bst-sa/keys/gitea-pat-agent"
UPSTREAM="github.com/bstBizEra/bst-sa"

[ -f "$REPO_CFG" ] || { echo "FATAL: server-side repo config not found: $REPO_CFG"; exit 1; }

TOK=$(bash /opt/bst-sa/keys/agent-token.sh)
[ -n "$TOK" ] || { echo "FATAL: agent-token.sh returned empty token"; exit 1; }

git config --file "$REPO_CFG" remote.origin.url "https://oauth2:${TOK}@${UPSTREAM}"
echo "remote URL re-armed with fresh App token"

PAT=$(cat "$PAT_FILE")
curl -sf -X POST -H "Authorization: token $PAT" "$GITEA/api/v1/repos/bst-sa/bst-sa/mirror-sync" > /dev/null
echo "mirror-sync triggered; waiting for fetch..."

GH_HEAD=$(curl -sf -H "Authorization: Bearer $TOK" \
  "https://api.github.com/repos/bstBizEra/bst-sa/commits/main" | python3 -c "import json,sys; print(json.load(sys.stdin)['sha'])")

for i in $(seq 1 12); do
  sleep 5
  LOCAL_HEAD=$(curl -sf -H "Authorization: token $PAT" \
    "$GITEA/api/v1/repos/bst-sa/bst-sa/branches/main" | python3 -c "import json,sys; print(json.load(sys.stdin)['commit']['id'])")
  if [ "$LOCAL_HEAD" = "$GH_HEAD" ]; then
    echo "OK: mirror main == GitHub main ($GH_HEAD)"
    exit 0
  fi
done
echo "FAIL: mirror main=$LOCAL_HEAD but GitHub main=$GH_HEAD after 60s — sync still broken"
exit 1
