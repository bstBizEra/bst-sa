# Playbook: the git-worktree lifecycle, as git actually defines it

> Grounded in the official reference — <https://git-scm.com/docs/git-worktree> —
> read on 2026-08-04 against git 2.34.1, and checked against this repo's ten
> live worktrees. Companion to `worktree-freshness.md` (staleness as a `drive()`
> precondition) and `fenced-pane-operations.md` (the `bst-agent` fence).
> Evidence base: `docs/research/git-worktree-substrate-2026-08.md`.

## Why read this

BST-SA's seats *are* linked worktrees. Every worktree in this repo was created
by hand, which is why the ten of them disagree with each other. The reference
manual answers most of what the hand-rolled procedures were guessing at — and it
contradicts one claim the Stage-0 survey made. That correction is §5.

## 1. The verbs, and the two that BST-SA never uses

| verb | what it does | BST-SA status |
| --- | --- | --- |
| `add` | create a linked worktree | used, by hand, inconsistently |
| `list` | enumerate — `--porcelain` adds `locked` / `prunable` lines | **unused** |
| `lock` / `unlock` | prevent prune, move and delete | **never used — 0 of 10 locked** |
| `move` | relocate, updating administrative files | unused |
| `remove` | delete worktree *and* its admin files | unused (people `rm -rf`) |
| `prune` | drop admin files of **missing** worktrees | unused |
| `repair` | re-link after a manual move | unused |

The two that matter most here are the two never used: `lock` and `remove`.

## 2. Create it locked, in one step

<!-- context: operator -->
```bash
git worktree add --lock --reason "bst-sa seat 1 (fenced)" agents/1 <branch>
```

`--lock` on `add` is **not** the same as `lock` afterwards. The manual is
explicit that it is

> the equivalent of `git worktree lock` after `git worktree add`, but **without
> a race condition**.

A locked worktree cannot be pruned, moved, or deleted. For `agents/1-3` that is
the property wanted: a seat should not vanish because someone ran `prune` in a
cleanup pass. **None of this repo's three seats is locked today.**

Other flags worth knowing rather than rediscovering:

- `-b` / `-B <branch>` — create (or reset) the branch with the worktree. Without
  `-b`/`-B`/`--detach`, git creates a branch named after `basename <path>`,
  which is how a directory called `.wt-gate1` would silently mint a branch of
  that name.
- `--detach` — no branch at all. `agents/3` and `.rev_pr396_wt` are in this
  state.
- `--relative-paths` (or `worktree.useRelativePaths`) — store the link
  relatively, so moving the whole tree does not dangle it.
- `--orphan` — empty index, unborn branch.
- `-f` twice — overrides a *locked* worktree. Two `-f` is the "I know" signal.

## 3. Remove it with `remove`, not `rm -rf`

```bash
git worktree remove agents/2/.wt-gate1     # clean trees only
git worktree remove -f <path>              # unclean; -f twice if locked
```

`remove` deletes the working tree **and** its `$GIT_DIR/worktrees/<id>` entry.
`rm -rf` deletes only the first, leaving a dangling entry that git will carry
until it expires (§5).

If the tree was moved rather than deleted, the fix is not `prune`:

```bash
git worktree repair              # run in the main worktree if IT moved
git worktree repair <path>...    # run anywhere, naming moved linked trees
```

## 4. Where the metadata actually lives

```text
$GIT_DIR/worktrees/<id>/
    gitdir             → absolute path back to the working tree
    locked             → presence blocks prune; contents are the --reason text
    config.worktree    → per-worktree config, iff extensions.worktreeConfig
```

`<id>` is the basename of the worktree path, plus a digit on collision. Inside a
linked worktree, `.git` is a **file**, not a directory, and it names both
`$GIT_DIR` (per-worktree) and `$GIT_COMMON_DIR` (shared: refs, objects,
`worktrees/`).

**This distinction is load-bearing for the pre-push gate.** W2 looks for rebase
state, which lives in the per-worktree dir (`--git-dir`); W6 scans metadata
modes, which live under the common dir (`--git-common-dir`). Conflating them
broke both — see the `_resolve` helper in `scripts/pre-push-gate.sh`.

It is also why `core.sharedRepository` does not save you:
`git worktree add` creates `$GIT_DIR/worktrees/<id>/` at `2755` with the setting
in full force, then writes `COMMIT_EDITMSG` and `rebase-merge/` into it during
normal work. **The setting governs modes on refs, index, logs and new object
dirs — not on linked-worktree metadata.** Scan for the property; never trust the
setting (`AGENTS.md:68`).

## 5. Correction: git *does* reap, but only one thing

`docs/research/git-worktree-substrate-2026-08.md` §2 lists the reap stage as
having **no** mechanism. That is wrong, and the manual says so:

> If a working tree is deleted without using `git worktree remove`, then its
> associated administrative files … will eventually be removed automatically
> (see `gc.worktreePruneExpire` in git-config), or you can run
> `git worktree prune` …

So git reaps **administrative files of worktrees whose directory is missing**,
on `gc`, after `gc.worktreePruneExpire` — **unset in this repo, so the default
`3.months.ago` applies**. Confirmed: `git worktree prune --dry-run -v` currently
reports nothing, because every one of the ten directories still exists.

What git deliberately never reaps, and what BST-SA therefore still owns:

- worktrees that **exist** but whose work is finished (9 of 10 here);
- **branches** — ~110 local, most merged;
- anything at all, if the worktree is `lock`ed.

The corrected claim: *provisioning is unowned; reaping is partially owned by git
for exactly one case, and unowned for the cases BST-SA actually accumulates.*

## 6. Read the fleet with `--porcelain`, not with `stat`

```bash
git worktree list --porcelain
```

emits `worktree` / `HEAD` / `branch` or `detached`, plus a `locked` line (with
reason) and a `prunable` line (with reason) **when they apply** — which is why
this repo's output shows neither: nothing is locked and nothing is prunable.
Use `-z` for NUL-terminated parsing.

Any future `W7` reap check should read this, not reimplement prunability.

## 7. What git says about what this repo does

The manual's `BUGS` section, verbatim:

> Multiple checkout in general is still experimental, and the support for
> submodules is incomplete. **It is NOT recommended to make multiple checkouts
> of a superproject.**

BST-SA runs ten checkouts, five of them **nested inside another worktree**
(`agents/2/.wt-*`, `agents/3/.rev_pr396_wt`). Nesting is not a documented
pattern — the manual neither blesses nor forbids it. This repo has no submodules,
so the specific warning does not bite, but "still experimental" is the upstream
posture toward the feature the entire agent fence is built on. Treat surprises as
expected, and prefer flat sibling worktrees over nested ones absent a reason.

Also documented: `move` cannot relocate the main worktree, nor a linked worktree
containing submodules.

## 8. Hooks: where the lifecycle can actually be gated

From <https://git-scm.com/docs/githooks>, read 2026-08-04.

**`post-checkout` fires on `git worktree add`.** The manual is explicit —
it runs after `checkout`, `switch`, `clone`, *and* `git worktree add` unless
`--no-checkout` is given, with three arguments: previous HEAD ref, new HEAD ref,
and `1` for a branch checkout. **This is the missing provisioning moment.** It
cannot *abort* the creation ("cannot affect the outcome … other than that the
hook's exit status becomes the exit status"), but the `wt-engin2` failure was a
mode, not a policy breach — and a mode can be fixed the instant the directory
exists rather than warned about at the next push.

**A hook without the executable bit is silently ignored.** Verbatim: *"Hooks
that don't have the executable bit set are ignored."* No warning, no exit code —
the gate simply stops existing. `.git/hooks/pre-push` is `-rwxrwxr-x` today;
nothing checks that it stays so.

**Hooks are not copied by `clone`.** They come from the template directory at
`init` only. So a fresh clone has *no* pre-push gate until
`scripts/install-git-hooks.sh` runs — the same "lost on re-clone" hazard as
`core.sharedRepository`, and equally invisible to CI.

**`core.hooksPath` relocates them** — which makes `git -c core.hooksPath=…` one
more arbitrary-code vector matching `git *`, alongside `-c alias.*`. See #426.

**`pre-push` receives the refs on stdin**, one per line:

```text
<local-ref> SP <local-object-name> SP <remote-ref> SP <remote-object-name> LF
```

with an all-zeroes object name for a ref that does not yet exist remotely, and
`(delete)` as `<local-ref>` for a deletion. This repo's gate ignores stdin
entirely, so it cannot currently tell a branch creation from a force-delete.

**`reference-transaction` is the strongest gate available** and is unused here:
it fires on every ref update, and a non-zero exit in the `preparing` or
`prepared` state **aborts the transaction**. `pre-push` guards one command;
`reference-transaction` guards every ref write, including those made by a
worktree operation.

**Hooks run with the working directory set** to the root of the working tree
(except push-side hooks, which run in `$GIT_DIR`) — which is why the gate must
resolve `--git-dir` and `--git-common-dir` rather than assume `$REPO_ROOT/.git`.

## 9. The `safe.directory` hole

Measured 2026-08-04. `~/.gitconfig` contains:

```text
safe.directory = /opt/bst-sa/agents/2
```

`agents/1` and `agents/3` refuse a `vily` git command with *"detected dubious
ownership"*; `agents/2` does not, because of that line. All three are
`bst-agent:bst-agent`. **The fence holds for two seats and has a hole in the
third, asymmetrically, and nothing reports it.**

`AGENTS.md:68` names this exact mechanism: *"Never patch around it with blanket
`safe.directory` from the wrong user — that defeats the fence."* The entry is
not blanket, which is presumably how it felt acceptable at the time.

Note also that `sg bst-agent` does **not** clear the error: `sg` changes the
*group*, and git's ownership check is on the *owner* uid. `sg` is required for
mode-correct writes to the shared `.git` (rule 68), and is not a substitute for
running as the owning user inside a seat worktree.

Checkable, cheaply: no `safe.directory` value may point inside `/opt/bst-sa`.

## 10. Porcelain vs plumbing, and the one place it already bit

From <https://git-scm.com/docs/git#_git_commands>, verbatim:

> The interface (input, output, set of options and the semantics) to these
> low-level commands are meant to be a lot more stable than Porcelain level
> commands, because these commands are primarily for **scripted use**. The
> interface to Porcelain commands on the other hand are **subject to change** in
> order to improve the end user experience.

What this repo actually scripts against, counted 2026-08-04:

| command | layer | sites |
| --- | --- | --- |
| `git diff` | porcelain | 28 (the scope guards) |
| `git rev-parse` | **plumbing** | 3 (the pre-push gate) |
| `git ls-files` | **plumbing** | 3 |
| `git remote`, `config` | ancillary | 6 |
| `push`, `switch`, `show`, `log`, `add`, `init` | porcelain | 6 |

**This is a documented risk, not a live defect, and it should not be turned into
a 28-site migration.** Git is not about to change `git diff --name-only`, and
rewriting working guards to `diff-tree` would be the over-engineering the Lean
gate exists to prevent. The gate's structural resolution already uses `rev-parse`
(`--git-dir`, `--git-common-dir`), which is the right instinct in the place it
matters most.

**Where it already cost something** is subtler than interface churn. `git branch
--merged origin/main` reports this repo's live worktree branches as *unmerged*.
They are merged. The repo squash-merges, so branch commits are never ancestors of
`main`. Porcelain answered the question a human asks — *is this an ancestor?* —
rather than the one a script needs — *did this content ship?* The working test is
plumbing-shaped:

> **Operator-run.** The pipeline is illustrative: a fenced seat may not run it
> as written, because L0 denies shell `|` (AGENTS.md, bare-prefix rule). A seat
> splits it into two calls.

<!-- context: operator -->
```bash
git diff --diff-filter=A --name-only origin/main..."$branch" \
  | while read -r f; do git cat-file -e "origin/main:$f" || echo "MISSING $f"; done
```

**Rule of thumb: reach for plumbing when a script must be *right*, not when it
must merely run.** Ref questions (`rev-parse`, `for-each-ref`, `show-ref`,
`cat-file`, `merge-base --is-ancestor`, `check-ref-format`) are where the
distinction pays; `git diff --name-only` in a test is not.

Two plumbing commands worth knowing exist here: `git check-ref-format` validates
a branch name before you create it, and `git hook run <name>` invokes a hook the
way git itself does.

## 11. Checklist

Creating a seat:

- [ ] `git worktree add --lock --reason "<why>" <path> <branch>` — one step
- [ ] path is inside `/opt/bst-sa` (see the fence discussion in the Stage-0 research)
- [ ] owner is the seat user; run under `sg bst-agent` (`AGENTS.md:68`)
- [ ] `$GIT_DIR/worktrees/<id>` is group-writable — `git` will not do this for you

Retiring one:

- [ ] `git worktree unlock <path>` if locked
- [ ] `git worktree remove <path>` — **not** `rm -rf`
- [ ] delete the branch if merged (`gh pr merge --delete-branch` covers remote)
- [ ] `git fetch --prune origin` to drop stale remote-tracking refs

Diagnosing:

- [ ] `git worktree list --porcelain` — locked/prunable, authoritative
- [ ] `git worktree prune --dry-run -v` — what git would drop
- [ ] `bash scripts/pre-push-gate.sh` — W2 rebase state, W6 metadata modes
- [ ] `git worktree repair` if a tree was moved by hand

## Provenance

Source — <https://git-scm.com/docs/git-worktree> and
<https://git-scm.com/cheat-sheet>, read 2026-08-04; verified against git 2.34.1
and this repo's ten worktrees. Agent — Claude (operator seat).
Related: #404, #413, #420, #424, #426; `AGENTS.md:61,67,68`;
`docs/research/git-worktree-substrate-2026-08.md`.
