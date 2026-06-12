#!/bin/sh
# install-token-cron.sh — PRINT the vily user-cron that refreshes the gh broker
# token every ~50 min (#185). This is an OPERATOR-SIDE helper that runs on the
# vily host (vily owns the signing key → no sudo): it shows EXACTLY what to
# install and whether it is already installed. It NEVER mutates the crontab and
# ALWAYS exits 0 — adoption is a separate, deliberate operator step.
#
# Atomic write (tmp + mv on the same filesystem) so the shim never reads a
# half-written broker. Operator +1 group-fix: keys/ is vily:vily (NOT setgid
# bst-agent), so the atomic mv yields a vily:vily file the bst-agent shim
# cannot read — the cron line therefore ENDS with an explicit
# `chgrp bst-agent` + `chmod 640` so adoption can't silently break read access.
set -eu

MARKER='# bst-sa token-broker refresh (#185)'
KEYS_DIR="${BST_KEYS_DIR:-/opt/bst-sa/keys}"
TOKEN_FILE="$KEYS_DIR/.gh-token"
TMP_FILE="$TOKEN_FILE.tmp"
# Log OUTSIDE the secrets dir (REV §6): a `.log` in keys/ is NOT covered by the
# `keys/*.gh-token` broker ignore, so it would be committable, and it captures
# the token-minting script's stderr — a #136 secret-at-rest risk. Keep stderr
# (not 2>/dev/null) so a stale-broker outage stays diagnosable, but land it in a
# non-secret location (overridable via BST_GH_TOKEN_LOG).
LOG_FILE="${BST_GH_TOKEN_LOG:-/tmp/bst-gh-token-refresh.log}"
TOKEN_SH="$KEYS_DIR/agent-token.sh"

# The exact cron line. umask 027 → new file 640; atomic mv; then the group-fix.
CRON_LINE="*/50 * * * * umask 027; $TOKEN_SH > $TMP_FILE 2>>$LOG_FILE && mv -f $TMP_FILE $TOKEN_FILE && chgrp bst-agent $TOKEN_FILE && chmod 640 $TOKEN_FILE  $MARKER"

if crontab -l 2>/dev/null | grep -Fq "$MARKER"; then
    echo "install-token-cron: already installed (marker present) — nothing to do."
    exit 0
fi

echo "install-token-cron: NOT installed. Review, then install with:"
echo
echo "  (crontab -l 2>/dev/null; echo '$CRON_LINE') | crontab -"
echo
echo "Alternative one-time setup (lets new files inherit the group, so the"
echo "per-run chgrp becomes redundant — the cron line keeps it regardless):"
echo "  chgrp bst-agent $KEYS_DIR && chmod g+s $KEYS_DIR"
exit 0
