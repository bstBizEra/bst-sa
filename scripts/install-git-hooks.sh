#!/usr/bin/env bash
# install-git-hooks.sh — wire the repo's own gates into git.
#
# scripts/pre-push-gate.sh has existed, been tested (tests/test_pre_push_gate.py)
# and carried a .meta.yaml for weeks, while .git/hooks stayed completely empty —
# not even the .sample files. The gate was written and never armed, so W2/W4 were
# enforced only when someone remembered to run them by hand.
#
# What is installed
#   pre-push -> scripts/pre-push-gate.sh
#     W2  refuse to push from a stale rebase state (.git/rebase-merge|apply)
#     W4  memory.md staged without memory/INDEX.md staged
#     (W3, the mergeability API check, needs a --pr number and is therefore a
#      manual/PR-time check; the hook runs the two that need no argument.)
#
# What is deliberately NOT installed
#   A commit-msg hook enforcing `[TASK-XXX]`. The global BST rules ask for that
#   format, but this repo has consistently chosen Conventional Commits — 54 of
#   the last 60 commits on main are Conventional and 3 are [TASK-XXX]. Wiring a
#   hook against the convention the repo does not use would reject correct work.
#   That divergence is a governance question for an rrr, not for an installer.
#
# Idempotent and non-destructive: an existing hook that is not ours is left in
# place and reported, never overwritten — clobbering an operator's own hook to
# install a convenience is not a trade this script gets to make.
#
# Usage: bash scripts/install-git-hooks.sh [--force] [--uninstall]
# Exit:  0 installed or already current · 1 refused (foreign hook present)
set -euo pipefail

REPO_ROOT="${BST_REPO_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
HOOKS_DIR="${BST_HOOKS_DIR:-$(cd "$REPO_ROOT" && git rev-parse --git-path hooks)}"
MARKER="# installed by scripts/install-git-hooks.sh"
FORCE=0
UNINSTALL=0

while [[ $# -gt 0 ]]; do
    case "$1" in
        --force) FORCE=1; shift ;;
        --uninstall) UNINSTALL=1; shift ;;
        *) echo "usage: $0 [--force] [--uninstall]" >&2; exit 2 ;;
    esac
done

mkdir -p "$HOOKS_DIR"
target="$HOOKS_DIR/pre-push"

if [[ "$UNINSTALL" == 1 ]]; then
    if [[ -f "$target" ]] && grep -qF "$MARKER" "$target"; then
        rm -f "$target"
        echo "removed $target"
    else
        echo "nothing to remove at $target (not ours)"
    fi
    exit 0
fi

# Refuse to clobber a hook we did not write.
if [[ -f "$target" ]] && ! grep -qF "$MARKER" "$target" && [[ "$FORCE" != 1 ]]; then
    echo "REFUSED: $target exists and was not installed by this script." >&2
    echo "Inspect it, then re-run with --force to replace it." >&2
    exit 1
fi

cat > "$target" <<'HOOK'
#!/usr/bin/env bash
# installed by scripts/install-git-hooks.sh
#
# Runs the repo's pre-push gate. Fails the push on a non-zero exit, which is the
# point: a gate that warns and proceeds is a log line, not a gate.
set -uo pipefail
root="$(git rev-parse --show-toplevel)"
gate="$root/scripts/pre-push-gate.sh"

# A missing gate must not silently allow the push — but neither should it block
# a clone that legitimately predates the script. Report loudly and allow, so the
# absence is visible rather than either silent or fatal.
if [[ ! -f "$gate" ]]; then
    echo "pre-push: $gate not found — gate SKIPPED (hook is stale?)" >&2
    exit 0
fi

bash "$gate"
HOOK

chmod +x "$target"
echo "installed $target -> scripts/pre-push-gate.sh"
echo "verify with: git rev-parse --git-path hooks"
