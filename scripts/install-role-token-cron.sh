#!/bin/sh
# install-role-token-cron.sh — PRINT the vily user-cron that refreshes ALL token
# files (the three per-role bot tokens + the bst-sa-agent broker) every 30 min via
# refresh-role-tokens.sh (OS-1 / #232). Sibling of the #185 install-token-cron.sh:
# an OPERATOR-SIDE helper that runs on the vily host (vily owns the signing keys →
# no sudo). It NEVER mutates the crontab and ALWAYS exits 0 — adoption is a
# separate, deliberate operator step.
#
# This SUPERSEDES the #185 broker-only cron: refresh-role-tokens.sh re-mints the
# broker too, so the operator should remove the old broker line (printed below) to
# avoid a redundant double-mint.
set -eu

MARKER='# bst-sa role+broker token refresh (#232)'
OLD_BROKER_MARKER='# bst-sa token-broker refresh (#185)'
SCRIPT="${BST_REFRESH_SCRIPT:-/opt/bst-sa/scripts/refresh-role-tokens.sh}"

# Every 30 min — even cadence, ~2× headroom under the ~1h token expiry. umask 027
# → new files 640; refresh-role-tokens.sh / role-token.sh also set perms explicitly.
CRON_LINE="*/30 * * * * umask 027; $SCRIPT  $MARKER"

if crontab -l 2>/dev/null | grep -Fq "$MARKER"; then
    echo "install-role-token-cron: already installed (marker present) — nothing to do."
    exit 0
fi

echo "install-role-token-cron: NOT installed. Review, then install with:"
echo
echo "  (crontab -l 2>/dev/null; echo '$CRON_LINE') | crontab -"
echo
echo "NOTE: this refreshes the BROKER token too, so it supersedes the #185 cron."
echo "Remove the old broker line (it would just double-mint) — find it with:"
echo "  crontab -l | grep -F '$OLD_BROKER_MARKER'"
echo "then re-install the crontab without that line."
exit 0
