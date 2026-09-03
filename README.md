# BST-SA

A disciplined **multi-agent software workflow**: a three-agent team (Architect → Engineer → Reviewer) ships
**one real task at a time** through a tight GitHub loop, with CI as the fitness function and a human as the
final approver.

> The tool is the starting line, not the finish. The goal is one real, merged change a user can use.

## Using the coffee tool

The shipped product is **`bst-coffee`**, a CLI for costing and pricing a green-coffee
export out of Laos (EXW / FOB / DAP-bonded build-up + ICO-benchmark margin analysis).
See **[docs/USAGE.md](docs/USAGE.md)** for install, the full `quote` flag reference, the
delivery modes, config, and a worked margin example.

## How it works

| Agent | Job |
|-------|-----|
| **Architect** | Reads the issue, posts a plan + test list, waits for approval. Plans — doesn't build. |
| **Engineer** | Branches, writes code + tests, opens a PR. Codes — doesn't review. |
| **Reviewer** | Checks the PR against the plan (CI must be green). Approve / Request Changes. |

The full loop: **Issue → Plan (approve) → Code + PR → CI → Review → Merge → Retrospective (`rrr`).**

Rules every agent follows live in **[AGENTS.md](AGENTS.md)** (the constitution). Per-agent prompts live in
[.claude/](.claude/). The visual plan is **[roadmap.html](roadmap.html)** (open it in a browser).

## Repo layout

```
bst-sa/
├── README.md                  # this file
├── AGENTS.md                  # the constitution — shared rules
├── roadmap.html               # visual roadmap (Phase 0 → 3)
├── pyproject.toml             # uv project (distribution name: bst_coffee)
├── src/bst_coffee/             # Python package (importable as `bst_coffee`)
├── tests/                     # pytest suite
├── .claude/
│   ├── ARCHITECT.md           # planner role prompt
│   ├── ENGINEER.md            # implementer role prompt
│   └── REVIEWER.md            # reviewer role prompt
└── .github/workflows/ci.yml   # CI fitness function (pytest)
```

> `.agents/agents.yaml` and the per-agent git worktrees are created by `maw init` during Phase 0 setup.

## Quickstart (Phase 0 — Tool Ready)

Requires WSL2 + [`uv`](https://docs.astral.sh/uv/), `git`, `gh`, and `tmux`. The
three-agent loop is WSL2-only by design — see [Platform support](#platform-support).

```bash
cd /opt/bst-sa

# 1. Install the multi-agent workflow kit and bootstrap
uvx --from git+https://github.com/Soul-Brews-Studio/multi-agent-workflow-kit.git@v0.5.1 multi-agent-kit init
source .envrc
maw up                       # creates the 3 agent worktrees

# 2. Create the GitHub repo + branch protection (require PR + green CI on main)
gh repo create bst-sa --private --source=. --remote=origin

# 3. Launch the agents
tmux attach -t bst           # 3 panes: architect / engineer / reviewer
maw hey architect "Read issue #1 and post plan"
```

Phase 0 is done when `maw attach` works, the 3 panes are up, and CI is active.

## Install a release (private repo)

Pushing a `vX.Y.Z` tag builds the wheel + sdist and publishes them to a **private
GitHub Release** (no PyPI). Because the repo is private, the practical install path
is an **authenticated download**, then `uvx`/`pip` from the local wheel:

```bash
# 1) Authenticated download (works for the private repo):
gh release download vX.Y.Z -R bstBizEra/bst-sa -p '*.whl'
uvx --from ./bst_coffee-X.Y.Z-py3-none-any.whl bst-coffee report --in prices.csv --out out.csv
#    or: pip install ./bst_coffee-X.Y.Z-py3-none-any.whl
```

You can also install directly from the asset URL, **but a private repo requires
auth** (a token / `gh auth login`), so the `gh release download` path above is the
real method — the bare URL form only works unauthenticated for *public* assets:

```bash
# 2) Direct URL — needs auth for a PRIVATE repo:
uvx --from <wheel-asset-URL> bst-coffee report --in prices.csv --out out.csv
pip install <wheel-asset-URL>
```

## Exchange-rate cache (`--live-rate`)

`bst-coffee report` caches the last successfully-fetched USD→LAK rate at
`$XDG_CACHE_HOME/bst-coffee/usd_lak_rate.json` (default `~/.cache/bst-coffee/…`),
so it doesn't re-scrape BCEL every run and degrades gracefully on a failure:

- `--live-rate` — **cache-aware**: serve a fresh cached rate (within the TTL, no
  scrape); else fetch → on success update the cache, on failure fall back to the
  last-good cached rate, then to the built-in last-known rate.
- `--refresh-rate` — **always scrape** (ignore TTL); updates the cache.
- `--rate X` — use `X` verbatim, bypassing the cache and fetch entirely.
- *no flag* — the built-in last-known rate; **no network, no cache read** (unchanged).

The freshness window defaults to **6 hours**; override it in the rates config
(#222) with an `[fx]` table:

```toml
[fx]
ttl_seconds = 21600   # USD→LAK cache freshness window (default 6h)
```

## Tech stack

Python · [`uv`](https://docs.astral.sh/uv/) · `pytest`. Run tests with `uv run pytest`.

## Platform support

The repo is two layers with deliberately different platform targets. This split is
intentional, not an unfinished port — recording it here so it isn't mistaken for one.

| Layer | Windows | Linux / WSL2 | Why |
| :--- | :--- | :--- | :--- |
| `bst-coffee` product (`src/bst_coffee/*.py`) | ✅ native | ✅ | Pure Python; releases are `py3-none-any` wheels |
| L0 gate (`src/bst_coffee/l0/`) | ✅ native | ✅ | CI runs the suite on both; `scripts/bst-pre-tool-use.ps1` is the Windows launcher |
| MAW orchestration (`src/bst_coffee/maw/`) | ❌ | ✅ | Drives `tmux` panes; Windows Terminal has no scriptable `send-keys`/`load-buffer` equivalent |
| Credential shims (`scripts/shim/`) | ❌ | ✅ | PATH-injected into the fenced panes above, and read a `0640 vily:bst-agent` broker file |
| Key material (`keys/`) | ❌ | ✅ | POSIX ownership + mode *is* the access-control mechanism |
| Service units | ❌ | ✅ | `systemd` |

Porting the shims ahead of the key layer would create a **second** implementation of
`broker-token`'s fail-closed contract, which its own header rules out ("one resolver,
one failure contract … no second place for the read to silently differ"). If the
orchestration layer is ever ported, the shims and `keys/` move with it as one unit.

To use `gh`/`git` against this project from Windows, authenticate that checkout normally
(`gh auth login`) rather than reaching for the broker.

## Status

**v0.45.7 — `file_write` grants were matched lexically.** `_normalize_target` is `strip().casefold()` with no resolution and `fnmatch`'s `*` crosses `/`, so a path routed through a symlink under a granted root matched the grant while the bytes landed outside it (#481). `fnmatch` stays primary; a second stage is AND-ed after it, for `file_write` only and only once a pattern matches: reduce the pattern to its head before the first `*` (the rule `_write_roots_of` already applies), `realpath` **both** sides, require containment. That is well-defined where "resolve the pattern" is not, because the head reduction is **total** and **weaker** than the glob **for a pattern whose `*` begins a path segment** — the only shape this repo mints — so for those it can only remove matches whose resolution escapes. **The limit:** for a mid-segment `*` the implication does not hold (`<root>1*` matches `<root>10/x.py`, whose resolution does not escape, yet the head `<root>1` does not contain it, so the stage refuses). Fail-closed, measured, zero such patterns in the corpus — but `mint-manifest.py` validates nothing, so the shape is operator-mintable. **The limit:** for a **mid-segment** `*` the implication does not hold — `<root>1*` matches `<root>10/x.py`, whose resolution does not escape, yet the head `<root>1` does not contain it, so the stage refuses. Fail-**closed**, measured, and the corpus has zero such patterns — but `mint-manifest.py` validates nothing, so the shape is operator-mintable. The corpus makes it moot anyway: **zero mid-path globs**, and all three live manifests carry `/opt/bst-sa/agents/N/*`. **Two rejected designs are pinned by tests because both are regressions:** prefix containment instead of `fnmatch` **widens** every literal-path grant to a whole subtree — a fail-open shipped as a security fix — and running the stage for every capability denies `git status` and `mcp__gitea__*`, taking all three seats down while passing every `file_write` unit test. Resolution is lazy, so the DENY path does no filesystem I/O; a failed containment continues to the remaining patterns (the p6 playbook mints two) and the refusal carries the distinct reason `file_write_outside_resolved_root` while the audit `event_type` stays `capability_denied`. An `OSError` from either resolution is a refusal, both inside the guard — letting either raise would turn a refusal into a crash on the enforcement path. The predicate is extracted as `_inside_resolved_root` so #478 can call it instead of deriving the comparison a third time; without that, #478's fix would silently cover `worktree add` only. It does **not** contain a seat — `file_write` cannot constrain a child process — and resolution is at gate time, not write time. Prior context —
**v0.45.4 — `git --shallow-file <v>` re-opened every git rule.** The option consumes a following token but was in neither `_GIT_GLOBAL_HAZARDS` nor `_GIT_GLOBAL_VALUED`, so the walk read its VALUE as the subcommand and stopped — before every later global hazard, the exec-flag table, the config table and the worktree fence (#483). **Eleven of eleven rule families re-opened**, arbitrary shell reached under the `git *` grant every manifest holds, and it survived the `uv run` / `env` / `timeout` recursion; the value need not even exist. **A row alone would not have closed the class:** the tables were help-derived, and git 2.34.1's own usage string omits `--shallow-file` entirely — a control derived from a tool's self-description inherits that description's blind spots. So the walk is **inverted**: the top-level region is classified four ways (hazard / valued / boolean / query) and a token in none of them is refused as `git_global_option:<name>` instead of ending the walk, which is what closes `git --attr-source …` — an option a *newer* git adds, and CI pins no git version. Derived by probing `/usr/bin/git`'s string table behaviourally, not from `--help`. Exact-match is safe here only because the top-level region does not cluster (`-Pp`, `-ccore.x=y` are `unknown option`); #482 measured and rejected the same approach inside a `parse-options` subcommand region for exactly that reason. Zero false denies across 21 legitimate global-bearing commands, each ALLOW paired with a twin that must DENY. Prior context —
**v0.45.3 — the fence told every seat to use a command the gate denies.** `maw/templates.py:_GATE_BEHAVIOR` — emitted by `render()` into every mission preamble for all three roles — read "no leading cd — use absolute paths or `git -C <path>`", and `git -C` is refused by the L0 gate (#470, pre-existing since #430). A seat that followed it was refused; a seat that reached for `cd` broke the same line's other half. **The first revision of this fix rewrote the playbook that *documents* the fence and left the code that *emits* it untouched** — so every dispatched seat still read the denied form, and the two surfaces then contradicted each other. Review caught it by invoking `render()` rather than reading the playbook; both surfaces are now fixed, and `test_the_rendered_mission_fence_prescribes_no_denied_command` asserts against the rendered output so the code surface cannot drift from the docs again. The issue proposed admitting `-C` when its target resolves inside a `file_write` root; that is **not** what shipped. Three of the four playbook `git -C` sites are operator-run from the root repo. **Precisely:** a raw operator terminal has no PreToolUse hook, so those run; an operator working through a Claude Code session in this repo **is** hooked (`.claude/settings.json` matches every Bash call, with no operator/seat distinction anywhere in `hook_gate.py` or `shim.py`) and would be denied on every `git -C` whenever `BST_L0_ENFORCE=1` **and** `BST_MANIFEST_PATH` is set (`_should_enforce` requires both, so a flag alone leaves the seat audit-only). The marker is documentation for the guard test; the gate reads no marker. `_default_seat_cwd` returns `<repo>/agents/<pane>` and passes it as `cwd=` — **but only for `SubprocessDispatcher`, the Windows default; `TmuxDispatcher`, the Linux/WSL2 default, sets no cwd at all**, so that evidence covers one transport of two. It does not change the decision: a seat with the wrong cwd is a reason to fix the pane, not to loosen a fail-closed gate. `-C` stays unconditionally denied, no enforcement-path file was touched, and the tier is patch. **What the guard is, and what it gives up.** `tests/test_playbook_seat_commands.py` scans ```bash fences in `knowledge/playbooks/` plus the rendered fence itself, skipping any marked `<!-- context: operator -->`, and matches whole LINES against the relocating git options (`-C`, `--git-dir`, `--work-tree`). An earlier design coupled it to `_bash_exec_hazard` through an extractor that split shell operators, joined continuations and substituted placeholders. Measured over six review rounds, the coupling did the opposite of what it promised: the extractor handed the gate spans that were not commands, and the gate answered `None` about them — `git / gh / uv run / python3 / git -C <path>` classifies clean, because the hazard stage reads `/` as the subcommand and stops before `-C`. Three laundering paths were found that way, each inside the fix for the last. The line regex was measured head-to-head against that machinery on fifteen spellings: it catches four the machinery missed, misses none it caught, and false-positives on nothing in the shipped fence — at an eighth of the surface. **What it gives up is automatic inheritance of future gate rules**; the option list is hand-maintained, and `test_the_denied_form_list_still_matches_the_gate` fails loudly when `_GIT_GLOBAL_HAZARDS` and the regex diverge. It does not close #461's shape, which is a capability question in inline prose. Prior context —
**v0.45.2 — the CI column that could never say yes.** The status board read a key `gh` does not
return, so its CI column rendered `?` on every pull request since this repo moved to Actions (#449).
Fixtures are now captured from `gh` rather than written by hand. Prior context —
**v0.45.1 — the git rules now know which subcommand they are talking about.**
`git difftool --extcmd='id -un' HEAD` returned no hazard *and* matched the `git *`
every live manifest grants: arbitrary execution on all three seats, no wrapper, no
interpreter, no shell metacharacter. `--extcmd` is `--exec` under another spelling,
and the flag denylist had three entries. Five more forms were confirmed executing
against git 2.34.1 — `difftool -x`, `rebase -x`, `bisect run`,
`filter-branch --tree-filter`, and `clone -c core.hooksPath=<dir>`, the last because
`-c` *after* the subcommand is `clone`'s own `--config` and the global-option walk
has already stopped there. The obvious patch was simulated first and is wrong in both
directions: adding `-x` to a flat list **false-denies `git clean -x -d -f`** (where
`-x` means *also ignored files*), misses `git clean -xdf` anyway because a clustered
short option is a different token, and still leaves `bisect run`, `filter-branch` and
`clone -c` open. A flag has no fixed meaning in git; a *(subcommand, flag)* pair does.
So the table is keyed by subcommand, and two shapes a flat flag list cannot express
join it: a command passed as a positional verb (`git_exec_subcommand:bisect:run`) and
config injection after the subcommand (`git_config_injection:-c`). `--exec`,
`--upload-pack` and `--receive-pack` stay subcommand-independent, and every keyed
entry emits the same `git_exec_flag:<flag>` reason. The rules reach through
`uv run git …` too. It was **not** inverted to an allowlist: a usage-derived one would
have admitted `rebase`, `clone` and `worktree`, which carry three of the six measured
forms. `git clone` needed all three rules — `git clone -h` documents `-c/--config`,
`-u/--upload-pack` (which runs that path, on a plain *local* clone) and
`--template <dir>` (which copies that directory's hooks in and fires them) twenty-one
lines apart — and `--template` is the second proof of the thesis after `-x`: a hooks
directory to `clone`/`init`, a commit-*message* stub to `git commit`. **All three
rules are keyed by subcommand**, which is what keeps `git grep -c 'A=B'` working:
`-c` is `--count` there, and a config-setting option after the subcommand exists on
`clone` and on nothing else across the 262 subcommands this git ships. A fourth rule
is not a table at all: `git bisect--helper --bisect-run <cmd>` runs the command in
one step, so any subcommand whose *name* contains `--` — git's own marker for
internal plumbing — is refused as `git_internal_helper:<name>`. The convention rather
than a list of the ten helpers, because the source every other table here was derived
from is wrong in both directions: `git --exec-path` misses `upload-archive--writer`,
which dispatches, and includes `mergetool--lib`, a mode-0644 shell library that
answers "is not a git command". `git help -a --no-verbose` has the correct ten; plain
`git help -a` has zero. Nothing in the tree invokes a helper, so the cost is zero.
`git remote-ext <remote> <url>` executes its second positional and is a row in the
positional-command table — it defeats a control git itself enforces, since
`git clone "ext::<cmd>"` is refused via `protocol.ext.allow` and calling `remote-ext`
directly skips that dispatch. Both wider sweeps missed it because
`git remote-ext -h` says `<url>`, not `<command>` — **a demonstrated floor on the
`-h`-derived method**, not just on the table.
**What it does not do.** The git exec table is a floor: it was derived from the
documented option surface of git 2.34.1 and does not know about a subcommand, flag or
spelling that a later git adds. It was read off `git <subcommand> -h` on git 2.34.1;
CI runs `ubuntu-latest` and `windows-latest`, neither of which pins a git version and
neither of which was read, so the table ships against a git it was not derived from.
`git daemon --access-hook`, `git instaweb`, `git maintenance run` and
`git help --web` are **unverified, not safe** — open, never watched executing here,
and deferred rather than closed on plausibility; `git submodule foreach` is refused
on its documented shape alone. `git for-each-repo --config=<key> <args>` is **open
and measured open** — it runs `git <args>` in every repository a config key lists and
so **re-enters this entire rule set from outside**, executing the `rebase -x` the
table refuses when a seat types it directly. The fix is recursion, not a table row,
and it is its own issue. The **`ext::` transport is allowed here deliberately** — git
refuses it via `protocol.ext.allow`, and modelling git's transport policy would mean
tracking config this stage cannot read; note though that
`git config protocol.ext.allow always` draws no hazard, the same two-step shape as
`git config difftool.x.cmd` and the same issue. A **named,
accepted over-match**: the clustered short-option scan reads a token's leading
alphanumeric run as option letters, so `git rebase -S<keyid>` or
`git difftool -O<orderfile>` whose value contains an `x` is refused as
`git_exec_flag:-x` — fail-closed, reachable rather than impossible, and one space
from a working spelling; the alternative is an option grammar that would fail open on
the next git. `git clone -oupstream` and `git clone -bunstable` extend it the same
way, refused as `git_exec_flag:-u`. One route is **open and measured open**:
`git config difftool.x.cmd '<cmd>'` is not refused, and `git difftool -t x HEAD` then
runs it — a different table, and its own issue. Prior context —
**v0.45.0 — a wrapper may now only launch a delegate the code names.** #453 made
`uv run` transparent and then asked the leaf a denylist question — "is this a listed
interpreter?" — so everything unlisted walked through: `uv run cp|tee|dd` with no
interpreter at all, unlisted wrappers carrying a shell the gate would otherwise refuse
(`find … -exec sh -c {} +`, `flock`, `su -c`, `ssh`, `docker run`, `make`), and
`uv run $SHELL -c id`, which the gate reads before expansion. Each was confirmed on the
enforcement path: the hazard stage returned `None` *and* the command matched the
`uv run *` every live manifest grants. Extending the tables was measured and does not
converge, so the leaf is inverted instead: a command reached **through a wrapper** must
resolve to a delegate on a short allowlist — `pytest`, `ruff`, `mypy`, `uv`, `uvx`,
`git`, any `python` spelling, any `bst-*` console script — and anything else is refused
as `unlisted_delegate:<name>` before any capability is consulted. Unlike every other
table in that stage this one fails **closed**: the floors above it fail open, so what
they miss is a hole nobody sees, while what this misses is a denial somebody reads,
naming the delegate, unblocked by one line in a tracked PR rather than by an operator
re-minting a gitignored manifest. No manifest changed and no seat command was lost.
**What it does not do:** `file_write` **does not and cannot constrain a child process** —
it matches the shim's own `Write`/`Edit` calls, so any program a seat launches writes
wherever the OS lets it. An *allowlisted* delegate that executes code reaches everything
the OS allows (`uv run pytest` runs the seat's own test files; agents 2 and 3 hold
`python3 *` outright). What bounds a seat is the **`bst-agent` user and POSIX modes**,
not this stage. `python -` on stdin stays open by choice. Prior context —
**v0.44.3 — the shell-escape guard stopped being `git`-shaped.** #430 closed the `git`
instance of "a broad grant buys a shell" and left the class open one binary to the left:
the hazard stage inspected `git` and nothing else, and every manifest grants `uv run *` — so
`uv run bash -c '<anything>'` was arbitrary shell on all three seats, and `uv run git -c
alias.x='!sh' x` walked past the ~30 `git` rules by prefixing them with four characters. The
fix treats `uv run` as a **wrapper** rather than as a hazard: wrappers are transparent, the
delegated command is evaluated in their place, and the git rules are inherited through the
recursion. At the leaf the predicate is "the command takes its program as inline text", never
"this binary is dangerous", so `python3 scripts/x.py` and `pytest -c pytest.ini` still run.
The interpreter list is a floor and the code says so. Prior context —
**v0.44.2 — a status board that reported "all clear" from total blindness.** `bst-coffee
status` defaulted to a GitHub repo that has never existed, so every fetch it made returned
404 — and because the fetch helper turned any failure into an empty list, the board printed
"(no open missions) / (no open PRs)" and exited 0. Unreachable and quiet were byte-identical,
which is why nothing ever noticed. Unknown is now its own state: `‼ UNREACHABLE` sections, a
`‼ DEGRADED` banner naming the repo, `gh`'s error on stderr, and exit 1. The subcommand is
also executed by tests for the first time; the rendering had always been covered, the wiring
never was. Prior context —
**v0.44.1 — the release gate that would have blocked its own release.** The Test gate in
`release.yml` ran the suite without a `GH_TOKEN`, and one test fails by design when it runs
in CI unauthenticated — so the next tag push would have gone red before `uv build` and
published nothing. It had never fired: the failing branch and the test that uses it landed
after the last tag, four months ago. The workflow now passes the token and requests
`issues: read`, and a new test asserts the rule over *every* workflow on disk rather than the
one that was broken. Prior context —
**v0.44.0 — the commands the docs promised.** `bst-pipeline`, `bst-maw-drive` and
`bst-maw-memory` are shipped again: a concurrency PR replaced `pyproject.toml` wholesale and
deleted them, and because a deleted command is absent rather than broken, nothing complained
for six weeks. The entry-point check now compares the declaration against an explicit list of
what this package promises, so a deletion fails the suite. Prior context —
**v0.43.1 — the fence, checked rather than asserted.** BST-SA runs natively on Windows;
the L0 gate refuses shell-escape forms before consulting any capability, so a broad grant
cannot buy past it — and since #452 that refusal is no longer `git`-shaped: wrappers such as
`uv run` are transparent, so the `git` rules and the listed interpreter/inline-code pairs
(`bash -c`, `python3 -c`) are refused through them too. That interpreter list is a floor, not
a proof: an interpreter nobody listed still gets through, and what bounds the residue is the
manifest and ADR-0009. The pre-push gate scans `.git` for the group-writable *property*
rather than trusting the setting. The `bst-coffee` product is complete, and the three-agent
loop drives the workflow itself. The governance layer has shipped: the DEV Glossary regulation
plus Stage standards 1–4. Since v0.36 the work has been organised as Gitea "M-missions"; v0.41.0
(2026-07-08) made missions eval-first — a mission now carries machine-checkable acceptance evals,
and prose does not qualify.

[CHANGELOG.md](CHANGELOG.md) is authoritative for what shipped; this line summarises it and
[roadmap.html](roadmap.html) shows the plan. Note that the roadmap's forward issue list predates
the M-mission vocabulary and has not been refreshed.
