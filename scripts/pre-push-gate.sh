#!/usr/bin/env bash
# pre-push-gate.sh — 6-check gate before pushing or opening a PR.
#
# Checks (all independent; all failures reported before exit):
#   W2  stale-rebase-state   .git/rebase-merge or .git/rebase-apply must not exist
#   W4  INDEX-freshness      memory.md staged → memory/INDEX.md must also be staged
#   W3  mergeability-API     --pr N: gh api repos/.../pulls/N mergeable_state=clean
#   W5  L0-manifest-expiry   ADVISORY: countdown to manifest expiry (never blocks)
#   W6  shared-repo-mode     ADVISORY: core.sharedRepository must stay group-sharing
#   W8  safe-directory       ADVISORY: no safe.directory entry may point inside the repo
#
# Usage: bash scripts/pre-push-gate.sh [--pr <PR_NUMBER>]
# Exit:  0 = all enabled checks pass.  1 = one or more checks failed.
#
# Test injection overrides (env vars):
#   BST_REPO_ROOT    repo root (default: dirname of this script /..)
#   BST_GIT_DIR      .git directory for W2 rebase detection (default: REPO_ROOT/.git)
#   BST_STAGED_FILES newline-sep staged filenames for W4 (overrides git diff --cached)
#   BST_MERGEABLE    mergeable_state string for W3 (overrides gh api call)
#   BST_REPO         owner/repo slug for W3 (default: bstBizEra/bst-sa)
#   BST_MANIFEST_EXIT exit code for W5 (overrides check-manifest-expiry.py)
#   BST_SHARED_MODE   core.sharedRepository value for W6 (overrides git config)
#   BST_SAFE_DIRS     newline-sep safe.directory values for W8 (overrides git config)
set -u

REPO_ROOT="${BST_REPO_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
REPO="${BST_REPO:-bstBizEra/bst-sa}"

# In a LINKED WORKTREE `.git` is a file, not a directory — and every fenced seat
# pushes from one (agents/1-3 are worktrees; the installed pre-push hook passes
# no BST_REPO_ROOT, so the gate resolves to the worktree root). Assuming
# "$REPO_ROOT/.git" made W2's `[ -d … ]` false there, so it never fired for the
# seats it was written for, and W6's scan skipped with no output at all.
#
# Two different directories are needed, and conflating them re-breaks W2:
#   per-worktree gitdir  → rebase state lives here      (--git-dir)
#   common gitdir        → refs, objects, worktrees/    (--git-common-dir)
_resolve() {  # $1 = rev-parse flag; echoes an absolute path, or nothing
    local d
    d="$(cd "$REPO_ROOT" 2>/dev/null && git rev-parse "$1" 2>/dev/null)" || return 0
    [ -n "$d" ] || return 0
    case "$d" in /*) printf '%s' "$d" ;; *) printf '%s/%s' "$REPO_ROOT" "$d" ;; esac
}
GIT_DIR_PATH="${BST_GIT_DIR:-$(_resolve --git-dir)}"
GIT_COMMON_DIR="${BST_GIT_COMMON_DIR:-$(_resolve --git-common-dir)}"
[ -n "$GIT_DIR_PATH" ] || GIT_DIR_PATH="$REPO_ROOT/.git"
PR_NUM=""
FAILED=0

while [[ $# -gt 0 ]]; do
    case "$1" in
        --pr) PR_NUM="$2"; shift 2 ;;
        *) printf 'BST-GATE: unknown flag: %s\nUsage: %s [--pr <PR_NUMBER>]\n' "$1" "$0" >&2
           exit 2 ;;
    esac
done

# ── W2: stale-rebase-state ─────────────────────────────────────────────────────
if [ -d "$GIT_DIR_PATH/rebase-merge" ] || [ -d "$GIT_DIR_PATH/rebase-apply" ]; then
    printf 'BST-GATE [FAIL] W2: stale rebase state in %s — abort or complete before pushing\n' \
        "$GIT_DIR_PATH" >&2
    FAILED=1
else
    printf 'BST-GATE [OK]   W2: no stale rebase state\n'
fi

# ── W4: INDEX-freshness ─────────────────────────────────────────────────────────
if [ -n "${BST_STAGED_FILES+x}" ]; then
    STAGED="$BST_STAGED_FILES"
else
    STAGED="$(git -C "$REPO_ROOT" diff --name-only --cached 2>/dev/null)" || STAGED=""
fi

memory_staged=false
index_staged=false
while IFS= read -r f; do
    [ "$f" = "memory.md" ]       && memory_staged=true
    [ "$f" = "memory/INDEX.md" ] && index_staged=true
done <<< "$STAGED"

if $memory_staged; then
    if $index_staged; then
        printf 'BST-GATE [OK]   W4: memory/INDEX.md staged alongside memory.md\n'
    # "INDEX staged" was a proxy for "INDEX fresh", and the proxy is wrong for any
    # memory.md edit outside the indexed sections — the Status header or the
    # promoted-rules ledger, say. Regenerating then produces no diff, so there is
    # nothing to stage and the check became unsatisfiable: the only way past it was
    # --no-verify, which disables W2 and W3 as well. A gate that can only be
    # obeyed by being switched off is worse than no gate.
    #
    # So test the intent directly: regenerate into a scratch copy and compare. A
    # matching index IS fresh, whether or not this commit touched it.
    # Delegate to test_index_is_fresh — the suite ALREADY renders over the real
    # memory.md and asserts byte-equality with the committed index. Reimplementing
    # that here would be a second implementation of one contract, which is exactly
    # what scripts/shim/broker-token's header warns against ("no second place for
    # the read to silently differ"). The gate's value is firing earlier, not
    # checking differently. ~0.5s.
    #
    # gen-memory-index.py deliberately NOT used: it always writes, so a check
    # calling it would rewrite the real index as a side effect of asking a
    # question.
    #
    # cd to this script's own project — `uv run` needs the project, and REPO_ROOT
    # is overridable for tests.
    elif w4_here="$(cd "$(dirname "$0")/.." && pwd)" \
        && command -v uv >/dev/null 2>&1 \
        && (cd "$w4_here" && uv run pytest tests/test_memory_index.py::test_index_is_fresh -q) >/dev/null 2>&1; then
        printf 'BST-GATE [OK]   W4: memory/INDEX.md is current (test_index_is_fresh)\n'
    else
        printf 'BST-GATE [FAIL] W4: memory.md staged and memory/INDEX.md is stale — regen: uv run python scripts/gen-memory-index.py\n' >&2
        FAILED=1
    fi
else
    printf 'BST-GATE [SKIP] W4: memory.md not staged — INDEX freshness skipped\n'
fi

# ── W3: mergeability-API ────────────────────────────────────────────────────────
if [ -n "$PR_NUM" ]; then
    if [ -n "${BST_MERGEABLE+x}" ]; then
        MERGEABLE="$BST_MERGEABLE"
    else
        MERGEABLE="$(gh api "repos/$REPO/pulls/$PR_NUM" --jq '.mergeable_state' 2>/dev/null)" \
            || MERGEABLE="unknown"
    fi
    if [ "$MERGEABLE" = "clean" ]; then
        printf 'BST-GATE [OK]   W3: PR #%s mergeable_state=clean\n' "$PR_NUM"
    else
        printf 'BST-GATE [FAIL] W3: PR #%s mergeable_state=%s (need: clean)\n' \
            "$PR_NUM" "$MERGEABLE" >&2
        FAILED=1
    fi
else
    printf 'BST-GATE [SKIP] W3: --pr not supplied — mergeability check skipped\n'
fi

# ── W5: L0-manifest-expiry ──────────────────────────────────────────────────────
# ADVISORY ONLY — never sets FAILED. Manifest expiry has nothing to do with the
# push being made, and only the operator holds the key to clear it, so failing
# here would block an agent on something it cannot fix and teach --no-verify —
# which would disable W2, W3 and W4 too (see the note in W4).
#
# Reporting is the whole point: all three manifests sat 19 days expired before a
# human noticed (#405), because the only prompt was a calendar reminder. A line
# on every push is small, but unlike a reminder it cannot be missed silently.
#
# The checker's codes start at 10 on purpose. They used to be 0/1/2/3, and 2 is
# ALSO python3's code for a missing script and argparse's for a bad flag — so a
# renamed script made this warden announce "an L0 manifest has EXPIRED" without
# having opened anything, and send the operator to re-sign a healthy fence.
# Anything outside the known set now reads as "the checker broke", not as news
# about the manifests.
if [ -n "${BST_MANIFEST_EXIT+x}" ]; then
    MANIFEST_EXIT="$BST_MANIFEST_EXIT"          # test injection
    MANIFEST_OUT=""
elif [ ! -f "$REPO_ROOT/scripts/check-manifest-expiry.py" ]; then
    MANIFEST_EXIT="missing"
    MANIFEST_OUT=""
else
    MANIFEST_OUT="$(cd "$REPO_ROOT" && python3 scripts/check-manifest-expiry.py --quiet 2>&1)"
    MANIFEST_EXIT=$?
fi
case "$MANIFEST_EXIT" in
    0)  printf 'BST-GATE [OK]   W5: L0 manifests valid\n' ;;
    10) printf 'BST-GATE [WARN] W5: an L0 manifest expires soon — operator: uv run python scripts/refresh-manifests.py\n%s\n' \
            "$MANIFEST_OUT" >&2 ;;
    11) printf 'BST-GATE [WARN] W5: an L0 manifest has EXPIRED — the fenced seats cannot write until the operator re-signs\n%s\n' \
            "$MANIFEST_OUT" >&2 ;;
    12) printf 'BST-GATE [SKIP] W5: no manifests present (keys/ is gitignored) — expiry not checked\n' ;;
    13) printf 'BST-GATE [SKIP] W5: the keys directory exists but cannot be read — expiry NOT checked. "Cannot see the fence" is not "no fence here"\n' >&2 ;;
    missing)
        printf 'BST-GATE [SKIP] W5: scripts/check-manifest-expiry.py not found — expiry NOT checked (this is a checker fault, not a manifest verdict)\n' >&2 ;;
    *)  printf 'BST-GATE [SKIP] W5: expiry checker malfunctioned (exit %s) — expiry NOT checked, manifests say nothing either way\n%s\n' \
            "$MANIFEST_EXIT" "$MANIFEST_OUT" >&2 ;;
esac

# ── W6: shared-repo-mode ────────────────────────────────────────────────────────
# ADVISORY, same reasoning as W5.
#
# /opt/bst-sa/.git is shared between the operator (vily) and the fenced seats
# (bst-agent). `core.sharedRepository` was never set, so every file git created
# took the writer's umask — and an operator write left 32 directories and 357
# files group-unwritable, including refs/heads/feat/. A fenced ENGIN seat could
# not have created a feat/ branch at all: it would have failed at `git branch`,
# nowhere near anything that looks like a permissions problem (#413).
#
# That is also why AGENTS.md:68 exists as human discipline — the tool was never
# told the repository is shared, so the only safeguard was somebody remembering.
# Now that it IS told, this checks the setting is still there. The setting lives
# in .git/config, which is untracked: a fresh clone or a re-init silently loses
# it, and nothing else in the repo would notice.
if [ -n "${BST_SHARED_MODE+x}" ]; then
    SHARED_MODE="$BST_SHARED_MODE"              # test injection
else
    SHARED_MODE="$(cd "$REPO_ROOT" && git config --get core.sharedRepository 2>/dev/null)"
fi
#
# The octal forms are checked digit by digit, not by shape. The first version
# matched [0-7][0-7][0-7]* and so reported OK for `0640` and `0600` — legal git
# values whose GROUP field carries no write bit, i.e. precisely the #413 state
# this warden exists to catch. Verified: a repo with core.sharedRepository=0640
# creates refs/heads/feat as drwxr-s---, the same shape that blocked a fenced
# seat at `git branch`. The trailing * also passed `777junk`.
# git's vocabulary, matched the way git matches it. Only the BOOLEANS are
# case-insensitive (`git_parse_maybe_bool` → strcasecmp); the named modes go
# through plain strcmp. Lower-casing the whole value made `GROUP`, `ALL` and
# `World` read as [OK] on repositories where every git command dies with
# "fatal: bad boolean config value" — the healthiest possible verdict over a
# repo git refuses to touch. Verified against git 2.34.1, one fresh repo per
# value: group/all/true/TRUE/yes/on/2/umask/0660/0620 work; GROUP/ALL/World and
# 0060 are fatal.
_w6_warn() {
    printf 'BST-GATE [WARN] W6: %s Fix: git config core.sharedRepository group  (see #413)\n' "$1" >&2
}
case "$SHARED_MODE" in
    group|all|world|everybody)
        printf 'BST-GATE [OK]   W6: core.sharedRepository=%s\n' "$SHARED_MODE" ;;
    umask)
        _w6_warn "core.sharedRepository=umask means NOT shared — the fenced seats will fail to create refs." ;;
    "") _w6_warn "core.sharedRepository is unset — new git metadata will not be group-writable, and the fenced seats will fail to create refs." ;;
    *)
        SHARED_LC="$(printf '%s' "$SHARED_MODE" | tr '[:upper:]' '[:lower:]')"
        case "$SHARED_LC" in
            true|yes|on)
                printf 'BST-GATE [OK]   W6: core.sharedRepository=%s\n' "$SHARED_MODE" ;;
            false|no|off)
                _w6_warn "core.sharedRepository=$SHARED_MODE means NOT shared." ;;
            *[!0-7]*)
                _w6_warn "core.sharedRepository=$SHARED_MODE is not a value git accepts — every git command in that repo will fatal." ;;
            *)  # Numeric. 0/1/2 are the umask/group/everybody aliases; anything
                # larger is an octal mode, and git REQUIRES the owner field to be
                # rw (it dies on 0060) while the group field must be rw for a seat
                # to create a ref — write alone yields drwx-wS---, which the group
                # cannot enter. Checking only the group bits called 0060 healthy.
                W6_N="$(( 8#$SHARED_LC ))"
                if [ "$W6_N" -le 2 ]; then
                    if [ "$W6_N" -eq 0 ]; then
                        _w6_warn "core.sharedRepository=$SHARED_MODE means umask — NOT shared."
                    else
                        printf 'BST-GATE [OK]   W6: core.sharedRepository=%s\n' "$SHARED_MODE"
                    fi
                elif [ "$(( W6_N & 8#0600 ))" -ne "$(( 8#0600 ))" ]; then
                    _w6_warn "core.sharedRepository=$SHARED_MODE leaves the OWNER without rw — git itself fatals on this value."
                elif [ "$(( W6_N & 8#0060 ))" -ne "$(( 8#0060 ))" ]; then
                    _w6_warn "core.sharedRepository=$SHARED_MODE does not give the group BOTH read and write — the fenced seats cannot create refs."
                else
                    printf 'BST-GATE [OK]   W6: core.sharedRepository=%s (owner rw, group rw)\n' "$SHARED_MODE"
                fi ;;
        esac ;;
esac

# The setting is not the property. `core.sharedRepository` is applied to refs,
# the index, logs and new object dirs — but NOT to linked-worktree metadata:
# `git worktree add` creates .git/worktrees/<name>/ at 2755 even with the
# setting in full force, and then writes COMMIT_EDITMSG and rebase-merge/ into
# it during normal work. This repo's whole operating model is agent worktrees
# under agents/1-3, so a seat in a coach-created worktree cannot commit.
#
# Found the hard way: a worktree created 12 minutes AFTER the #413 fix was the
# only group-unwritable directory left in .git, while W6 printed OK over it.
# So scan for the property rather than trusting the setting. ~40ms over 375 dirs.
if [ -z "$GIT_COMMON_DIR" ] || [ ! -d "$GIT_COMMON_DIR" ]; then
    printf 'BST-GATE [SKIP] W6: could not resolve the common git dir — metadata modes NOT scanned\n' >&2
else
    # Group needs rw on a directory to create a ref: -perm -g+w alone passes
    # 2720, which the group cannot enter. Report the TOTAL and show the first
    # few — the incident behind this was "32 directories and 357 files", and a
    # truncated list with no count cannot tell 5 from 500.
    # `\( … \)` matters: -o binds looser than the implicit -a, and an unparenthesised
    # form silently changes what -type d applies to.
    # `printf '%s\n'` matters too: with plain '%s' a one-line result carries no
    # newline, wc -l returns 0, and a SINGLE bad directory reports as none — which
    # is exactly the shape of the incident this scans for (one worktree dir).
    UNWRITABLE="$(find "$GIT_COMMON_DIR" -type d \( ! -perm -g+w -o ! -perm -g+r \) 2>/dev/null | sort -u)"
    if [ -n "$UNWRITABLE" ]; then
        UNWRITABLE_N="$(printf '%s\n' "$UNWRITABLE" | wc -l)"
    else
        UNWRITABLE_N=0
    fi
    if [ "$UNWRITABLE_N" -gt 0 ]; then
        printf 'BST-GATE [WARN] W6: %s git metadata director%s the fenced seats cannot use (the setting does not cover linked worktrees — see #413); first few:\n%s\n' \
            "$UNWRITABLE_N" "$([ "$UNWRITABLE_N" -eq 1 ] && echo y || echo ies)" \
            "$(printf '%s' "$UNWRITABLE" | head -5)" >&2
    else
        printf 'BST-GATE [OK]   W6: all %s directories under %s are group rw\n' \
            "$(find "$GIT_COMMON_DIR" -type d 2>/dev/null | wc -l)" "$GIT_COMMON_DIR"
    fi
fi

# ── W8: safe.directory must not name a path inside this repo ───────────────────
#
# The fence around agents/1-3 is a POSIX user: the worktrees are owned by
# `bst-agent`, so a coach-shell git command inside one dies with "detected
# dubious ownership". That refusal IS the fence.
#
# A single `safe.directory` line disables it for one path, silently and
# asymmetrically. Measured 2026-08-04: ~/.gitconfig named agents/2, so seats 1
# and 3 refused a vily git command and seat 2 accepted it — all three owned by
# bst-agent, nothing reporting the difference. AGENTS.md:68 names this exact
# mechanism ("never patch around it with blanket safe.directory from the wrong
# user"). The entry was not blanket, which is presumably how it felt fine to
# whoever hit the error and wanted to get on with the task. That is the failure
# mode: a fence bypassed one path at a time, by the person it constrains, at
# the moment it does its job.
#
# It lives in untracked ~/.gitconfig, outside the repo, so CI can never see it —
# the same blind spot as core.sharedRepository (W6) and the gitignored manifests
# (#426). This gate is the only surface that sees operator-local state.
#
# All THREE scopes are read. A system-scope entry would be invisible to
# `--global`, and "I only checked where I expected it" is how the last three of
# these went unnoticed.
if [ -n "${BST_SAFE_DIRS+x}" ]; then
    SAFE_DIRS="$BST_SAFE_DIRS"                  # test injection
else
    SAFE_DIRS="$(
        { git config --system --get-all safe.directory 2>/dev/null
          git config --global --get-all safe.directory 2>/dev/null
          git config --local  --get-all safe.directory 2>/dev/null
        } | sort -u
    )"
fi
W8_HITS=""
if [ -n "$SAFE_DIRS" ]; then
    while IFS= read -r entry; do
        [ -n "$entry" ] || continue
        case "$entry" in
            # `*` disables the check globally — worse than naming this repo.
            '*') W8_HITS="$W8_HITS$entry (disables ownership checking everywhere)
" ;;
            "$REPO_ROOT"|"$REPO_ROOT"/*) W8_HITS="$W8_HITS$entry
" ;;
        esac
    done <<EOF
$SAFE_DIRS
EOF
fi
if [ -n "$W8_HITS" ]; then
    printf 'BST-GATE [WARN] W8: safe.directory names %s path(s) inside this repo, so the bst-agent ownership fence is off for them while it holds elsewhere (see #429, AGENTS.md:68):\n%s' \
        "$(printf '%s' "$W8_HITS" | grep -c .)" "$W8_HITS" >&2
    printf 'BST-GATE [WARN] W8: remove with  git config --global --unset-all safe.directory <path>\n' >&2
else
    printf 'BST-GATE [OK]   W8: no safe.directory entry points inside %s\n' "$REPO_ROOT"
fi

exit "$FAILED"
