# Research: git and git-worktree as the substrate of the agent fence

> **Status:** research artifact (Stage 0). No code, no rule changes. It exists to
> give a later ADR an evidence base instead of an argument.
> **Measured:** 2026-08-04, on `/opt/bst-sa` at `b3492d9`, git 2.34.1, WSL2.
> **Author:** Claude (operator seat), at the founder's direction.

## Why this exists

BST-SA's agent fence is built out of git. Three seats are linked worktrees; the
security boundary is a POSIX user (`bst-agent`); the audit trail is the commit
log; the L0 manifest grants `git *` as a capability. Git is not a tool this
system uses — it is the material the system is made of.

Yet across seven ADRs there is no ADR about git, and the accumulated knowledge
sits in three operational playbooks that each answer "how do I do X" without ever
stating what must be true. This session alone produced four git-shaped defects
(`AGENTS.md:68`, the `core.sharedRepository` amendment, W6, `wt-engin2`), which
is the signal that the model is missing rather than the checks.

## Method, and what it cannot show

Everything below was measured on the live repository, not inferred. Where a
measurement is weak, that is stated. Two corrections were made during the work
and are recorded because they change how much the numbers are worth:

- A first pass asked whether each worktree branch's content had reached `main` by
  checking the first file in its diff. For two branches that file was
  `pyproject.toml`, which exists in `main` unconditionally — the check proved
  nothing and would have returned a false clean. Redone against
  `--diff-filter=A` (files the branch *adds*).
- `git branch --merged origin/main` reports the four live worktree branches as
  unmerged. They are merged. The repo squash-merges, so branch commits are never
  ancestors of `main`; **ancestry is the wrong question in a squash-merge repo**
  and any lifecycle check built on `--merged` will be wrong in the unsafe
  direction.

**Not established here:** none of the security findings in §4 were exercised
through a live fenced seat, because tmux was down for the whole session. They are
proven at the level of the capability grammar and the matcher — the code paths
were read and the primitives executed — not by a seat performing them end to end.
§6 names the test that would settle it.

## 1. The fleet as measured

Ten worktrees:

| path | branch | owner:group | note |
| --- | --- | --- | --- |
| `/opt/bst-sa` | `main` | `vily:vily` | coach/operator root |
| `agents/1` | `adr/differential-default` | `bst-agent` | seat |
| `agents/2` | `rrr-383-merge` | `bst-agent` | seat |
| `agents/3` | *(detached)* | `bst-agent` | seat |
| `agents/2/.wt-bpro1` | `engin/m-bpro-1/…` | `bst-agent` | **nested in a seat** |
| `agents/2/.wt-gate1` | `engin/m-gate-1/…` | `bst-agent` | **nested in a seat** |
| `agents/2/.wt-mloop1` | `engin/m-loop-1/…` | `bst-agent` | **nested in a seat** |
| `agents/2/.wt-mtok1` | `engin/m-tok-1/…` | `bst-agent` | **nested in a seat** |
| `agents/3/.rev_pr396_wt` | *(detached)* | `bst-agent` | **nested in a seat** |
| `/tmp/claude-1000/…/wt-engin2` | `docs/freeze-legacy-progress-log` | `vily:vily` | **outside the repo and outside the fence** |

Half the fleet is nested inside another worktree. One member lives outside
`/opt/bst-sa` altogether, owned by the wrong user, on a branch whose PR (#419)
merged hours earlier. Its `.git/worktrees/wt-engin2` metadata directory was
`drwxr-sr-x` — the single group-unwritable directory in the entire `.git` — which
is what W6 was written to catch and did catch, on the day it was being audited.

Ref state:

- **~110 local branches**, of which the 7 attached to worktrees all have
  `remote=GONE` except one.
- **238 commits reachable from no `origin/*` ref.**

That number invites alarm and does not deserve it. Checked against
`--diff-filter=A`, every file added by each of the four live worktree branches is
present in `origin/main`. These are squash-merge residue: the content shipped,
the original SHAs did not. **The `git-canonical` HARD INVARIANT is intact — no
work is at risk.** What the number actually measures is that nothing in this
system has ever reaped anything.

## 2. The lifecycle, and where it is unowned

Five stages. For each: the invariant that must hold, a failure that actually
happened, and what checks it today.

| stage | invariant | observed failure | mechanism today |
| --- | --- | --- | --- |
| **provision** | metadata group-writable; owner = the seat that will use it; path inside the fence | `wt-engin2` created `2755 vily:vily` in `/tmp` | **none** — W6 notices later, at push |
| **assign** | seat owns its worktree; L0 manifest unexpired | manifests sat 19 days expired (#405); cross-user gitdir refusals (rule 68) | W5, advisory |
| **work** | no stale rebase state; not far behind `main` | `agents/2` was 47 commits behind and stalled the self-driving loop | W2 (rebase only); freshness is a playbook, not a check |
| **publish** | branch pushed before the PR is opened; scope guards updated | SK-002: `gh pr create` → "No commits between main and branch" | W3 (mergeability only) |
| **reap** | worktree removed, branch deleted, refs pruned | 9 stale worktrees, ~110 branches, 238 dangling commits | **partial — git's, not ours** (see below) |

**Provisioning is unowned outright.** There is no gate at the moment of
creation, only a W6 warning at the next push — which is why a worktree can exist
for hours in a state that would block a seat.

> **Correction, 2026-08-04**, after reading the official reference
> (<https://git-scm.com/docs/git-worktree>). The row above originally read
> **none** for reap. That was wrong. Git reaps the administrative files of
> worktrees **whose directory is missing**, on `gc`, after
> `gc.worktreePruneExpire` — unset here, so the default `3.months.ago` applies —
> and `git worktree prune` does it on demand. What git deliberately never reaps
> is what this repo actually accumulates: worktrees that still **exist** but are
> finished (9 of 10), and **branches** (~110). Nor does `git worktree list
> --porcelain`'s `prunable` field flag them, since their directories are all
> present. The accurate claim is *reaping is owned by git for one case and by
> nobody for the cases that matter here*. Operational detail:
> `knowledge/playbooks/git-worktree-lifecycle.md`.

## 3. Why `core.sharedRepository` cannot be the answer

Recorded here because it was asserted, corrected, and re-asserted within twelve
hours, and the correction is the load-bearing part.

`core.sharedRepository=group` governs **modes, not ownership**, and git applies
it to refs, the index, logs and new object directories — but **not to
linked-worktree metadata**. `git worktree add` creates `.git/worktrees/<name>/`
at `2755` with the setting in full force, then writes `COMMIT_EDITMSG` and
`rebase-merge/` into it during normal work. Since `agents/1-3` are worktrees, a
seat in a coach-created worktree still cannot commit.

It also lives in untracked `.git/config`, so it is lost on re-clone and CI can
never verify it — a fresh checkout has correct modes by construction.

**Consequence for any design: the setting is not the property.** A check must
scan for the property. W6 now does.

## 4. The security finding: `git *` is not a git capability

This is the most consequential thing the survey turned up, and it is not about
worktrees — worktrees are one instance of it.

`keys/manifest-agent1.json` grants:

```json
"capabilities": {
  "bash_exec":  ["git *", "gh issue *", "gh pr *", "gh run *", "uv run *"],
  "file_write": ["/opt/bst-sa/agents/1/*"],
  "mcp_tool":   ["mcp__gitea__*"]
}
```

The `file_write` fence is precise: a seat may write only inside its own worktree.
The matcher in `shim.py` is:

```python
normalized = _normalize_target(target)          # .strip().casefold()
for pattern in granted_targets:
    if fnmatch.fnmatch(normalized, _normalize_target(pattern)):
```

with the only structural filter being `_is_ambiguous_target()`, which returns
`"//" in target`. For `bash_exec` the target is the **raw command string**
(`hook_gate.py:65`). So `fnmatch("<anything starting with 'git '>", "git *")`
is the entire check.

Three consequences, in increasing order of severity:

1. **`git worktree add <path outside the fence>`** matches `git *`. It places a
   complete working copy of the repository at an arbitrary path, and subsequent
   git writes into that copy are git's writes, not `file_write` calls — so the
   `/opt/bst-sa/agents/1/*` fence does not see them. `wt-engin2` is this shape,
   arrived at innocently from an unfenced session.
2. **`git config core.sharedRepository umask`** matches `git *`, and disables the
   property the whole multi-seat arrangement depends on. W6 is advisory and would
   report it at the *next* push, after the damage.
3. **`git -c alias.X='!<shell>' X` executes arbitrary shell.** Verified on this
   machine:

   ```
   $ git -c alias.zzprobe='!echo ARBITRARY_SHELL_RAN; id -un' zzprobe
   ARBITRARY_SHELL_RAN
   vily
   ```

   The string begins with `git `, so it matches `git *` and is ALLOWED. Every
   other entry in `bash_exec` — and the `file_write` fence itself — is downstream
   of a shell the grant already admits.

**The finding is not that an agent would do this.** It is that `AGENTS.md`
describes `file_write` as a fence and `bash_exec` as an allowlist, and neither
description survives a grant of `git *`. A boundary that holds only because
nobody has tested it is the same defect class this session has been clearing all
day: a written claim with no mechanical consequence.

The shim's own docstring already knows:

> **Mapping gap** — Bash command strings are used verbatim as the target.
> Operators must grant exact commands (e.g. `bash_exec: ["git status"]`).
> Semantic Bash intent extraction is a follow-up (M0-G1 note).

The follow-up was never done, and the manifests in `keys/` grant the wildcard the
docstring warns against. **The gap was documented and then walked into.**

## 5. What a design has to decide

Stated as open questions, not answers — an ADR resolves these, this document does
not.

1. **Is `git` a capability or a family of them?** The honest grammar is
   `git.read` / `git.write-local` / `git.write-remote` / `git.config`, with
   `worktree add`, `config`, and `-c alias.*` as distinct grants. That is real
   work; the cheap 80% is a denylist of `-c`, `--exec-path`, `alias.`,
   `worktree add`, `config` on top of the existing prefix match.
2. **Where does provisioning live?** One path (`scripts/wt-add.sh`) that creates
   a worktree under the fence with the right owner and mode, versus hardening
   every caller. There is currently **no code path in this repo that creates a
   worktree** — every one was made by hand, which is why they disagree.
   Whatever is built must use `git worktree add --lock`, which the manual states
   is `lock` "**without a race condition**"; locking afterwards is a second
   step that can lose.
3. **Should the three seats be locked?** `lock` blocks prune, move *and*
   delete. **0 of 10 worktrees here are locked**, so a cleanup pass that removes
   a seat directory and prunes would take the seat with it. Against that:
   a locked worktree needs `unlock` (or `-f` twice) to retire, which is friction
   on a path the loop uses often. This is a real trade, not an oversight to
   correct silently.
4. **What is the reap rule?** Not `--merged` (§Method). The defensible test is
   *the remote branch is gone AND every file the branch adds is present in
   `origin/main`* — the check used in §1, which is squash-safe.
5. **Nested worktrees: intended or accidental?** Five exist. `agents/` is
   gitignored wholesale (`.gitignore:81`), so they are invisible to status. No
   document mentions the pattern.
6. **Does the fence hold on Windows?** The user fence, POSIX modes and `sg
   bst-agent` are WSL2-only by design (`CLAUDE.md`), while the L0 gate now runs
   natively on Windows (#402). What replaces the fence there is undefined.

## 6. Proposed staging (Lean ladder, first rung that suffices)

Assets that already exist and should be extended rather than replaced: the W2–W6
pre-push gate, `worktree-freshness.md`, `fenced-pane-operations.md`,
`pre-pr-branch-verification.md` (SK-002).

- **Stage 0 — this document.** Done.
- **Stage 1 — ADR-0008**, resolving §5. SARCHI-gated. No code.
- **Stage 2 — mechanical, inside the existing gate:**
  - `W7 reap`: report worktrees whose branch is gone from `origin` and whose
    added files are all in `main`. Report only; never delete.
  - `scripts/wt-add.sh`: the one new path — provision under the fence, correct
    owner and mode, refuse a target outside `/opt/bst-sa`.
  - Manifest grants narrowed from `git *`, with the M6 subprocess gate as the
    acceptance test (this is enforcement-path work per `AGENTS.md:67`).
- **Stage 3 — gated.** Only if 0–2 prove insufficient. No daemon, no registry, no
  database. The minimality ladder's first question is whether it needs to exist.

**The test that settles §4**, and which must exist before any claim that the
fence holds: a live fenced seat, `BST_L0_ENFORCE=1`, attempting
`git -c alias.x='!id -un' x` and `git worktree add /tmp/escape`. Both must be
DENIED. Until that test runs, §4 is a reading of the code, and this document says
so rather than rounding it up.

## Provenance

Source — operator survey of `/opt/bst-sa` on 2026-08-04, at `b3492d9`, git
2.34.1. Every table entry is reproducible with the commands in the session log.
Related: #404, #405, #413, #420, #423, #424; `AGENTS.md:61,67,68`; `memory.md`
rrr entries 2026-08-03 through 2026-08-04.
