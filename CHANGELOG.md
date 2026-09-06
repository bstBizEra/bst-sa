# Changelog

All notable changes to `bst_coffee` are documented here.
Format: [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/). Versioning: AGENTS.md § Version Policy (SemVer, pre-1.0).

## [0.45.5] — 2026-09-03

### Fixed

- **The worktree fence read an option's value as the worktree path** (#482).
  `_git_worktree_hazard` took the first token after `worktree add` that did not
  begin with `-`, skipping option **names** but never their **values**. Live in
  both directions:

  - **fail-open** — `git worktree add -b agents/1 /tmp/evil main` read
    `agents/1` as the path, resolved it inside the fence, and **never examined
    `/tmp/evil`**. `-b` needs no `--lock` precondition and `agents/1` is a real
    branch in this repo, so this was the *everyday* spelling of the escape. Real
    git 2.34.1 creates the worktree at the escape path, `exit=0`.
  - **false-deny** — `git worktree add --lock --reason "bst-sa seat 1 (fenced)"
    <root> main` was refused, naming `/opt/bst-sa/bst-sa seat 1 (fenced)`, a
    path that does not exist. That is the repo's own documented invocation, and
    a denied-but-legitimate command is how fences get switched off.

  The issue named only `--reason`, and its headline spelling is not even
  executable — real git answers `fatal: --reason requires --lock`.

  **This is a `parse-options` region, so #483's fix does not transfer.** git's
  *top-level* region is exact-match and non-clustering, which is what made a
  closed classification safe there. Measured here, all three properties fail:

  ```
  git worktree add --r              -> option `reason' requires a value
  git worktree add -fb              -> switch `b' requires a value
  git worktree add -bXBRANCH P HEAD -> exit 0, worktree created
  ```

  So a prefix of a valued long option is treated as that option, and short
  options are read through the existing `_short_option_letters` /
  `_short_flag_value` helpers — written for #466/#471 against exactly this
  grammar — rather than a third hand-rolled parser.

  **#484's table-free boundary rule was also rejected, on measurement.** That
  walk hunts a *flag*, so over-skipping is fail-closed and free. This one hunts
  a *positional*: over-skipping shifts the candidate onto the commit-ish, which
  in this repo is routinely a branch named `agents/1` resolving **inside** the
  fence. Scored on a 30-case table it came out **worse than no fix at all**.

  `--` and `--end-of-options` now terminate the option region. Before, they were
  walked past as ordinary dash-tokens, so `git worktree add -- /tmp/evil main`
  denied while naming `/opt/bst-sa` — **correct by accident**, which is why every
  test here asserts the reason string rather than the verdict.

  Measured: 9 escape spellings refused naming the real path, 10 legitimate forms
  allowed with zero false denies, each ALLOW paired with a twin that must DENY.
  Reverting the walk turns 16 of 33 assertions red.

  **The table is pinned to the shipped git by a harvested probe.** CI pins no
  git version, so `test_the_worktree_valued_option_table_matches_the_shipped_git`
  re-probes at BUILD time every option the shipped git **advertises**, rather
  than a hand-listed set: 8 long options on git 2.34.1 and 10 on git 2.54, both
  returning the same answer — `--reason`, `-b`, `-B`. Two parsing details are
  load-bearing. git ≥ 2.43 renders negatable options as `--[no-]force`, so a
  pattern requiring a letter after the dashes silently harvests only the
  synopsis line — **5 of 12 on git 2.54**, a domain that shrinks on newer git
  while appearing to work. And `requires a value` is a translated gettext
  string, so the probe pins `LC_ALL=C`. Both drift directions redden on
  purpose: dropping `--reason` from the table (fail-open — the walk reads a
  value as the path) and adding a boolean `--force` to it (over-skip onto the
  commit-ish).

  **What the guard does not cover, stated plainly:** an option git does not
  advertise is invisible to it — the `--shallow-file` shape that let #483
  through. Seeing those needs the 692-candidate string-table sweep the table
  was derived with, which costs thousands of process spawns and stays a
  derivation-time method. That residue has no test.

  **Not closed here:** `git worktree move` is the same escape under a different
  verb and remains open (#486) — the guard's condition is `tokens[2] != "add"`.

## [0.45.4] — 2026-09-03

### Fixed

- **`git --shallow-file <v>` was a universal prefix that re-opened every git
  rule** (#483). Arbitrary shell execution past the gate, under the `git *`
  grant every live manifest holds — no wrapper, no interpreter, no shell
  metacharacter.

  `--shallow-file` consumes a following token but appeared in **neither**
  `_GIT_GLOBAL_HAZARDS` nor `_GIT_GLOBAL_VALUED`. The global-option walk stops
  at the first token that does not start with `-` and treats it as the
  subcommand, so the unskipped value was read as the subcommand and the walk
  stopped there — before every later global hazard, before the exec-flag table
  (#471), before the config table, before the worktree fence. Eleven of eleven
  rule families re-opened, and it survived the #452 wrapper recursion through
  `uv run`, `env` and `timeout`.

  ```
  $ git --shallow-file s -c alias.probe='!echo SHELL_RAN_AS:$(id -un)' probe
  SHELL_RAN_AS:vily
  ```

  The value need not exist, so no filesystem precondition bounded it.

  **A row alone would not have fixed the class.** The tables were derived from
  help text, and **git 2.34.1's own usage string omits `--shallow-file`
  entirely** — a control derived from a tool's self-description inherits that
  description's blind spots, and the tool does not say what it omitted. So the
  walk is **inverted**: git's top-level region is now classified four ways
  (hazard / valued / boolean / query) and a token in none of them is refused as
  `git_global_option:<name>` rather than being allowed to end the walk. That is
  what closes `git --attr-source HEAD -c alias.x='!id' x` — an option a *newer*
  git adds, and CI pins no git version.

  The classification was derived by harvesting `/usr/bin/git`'s string table and
  probing each candidate behaviourally, **not** from `--help`. The region is
  exact-match and does not cluster (`-Pp`, `-pP`, `-ccore.x=y`, `-Cx` are all
  `unknown option`), which is why an exact-match classification is safe here and
  would **not** be inside a subcommand's `parse-options` region — see #482,
  where the same approach was measured and rejected for that reason.

  `--shallow-file` is added to the **valued** set, not the hazard set: the
  defect was a parser bug, not a hazardous capability, and `git --shallow-file s
  status` is legitimate. `--exec-path` is retained in the valued set as
  documented residue — it never consumes a separate token, and the hazard set
  fires first, so the membership is unreachable rather than a live rule.

  Measured over 21 legitimate global-bearing commands, including every boolean
  global: **zero false denies.** Each ALLOW in the battery is paired with a
  mutated twin that must DENY, because an ALLOW from a walk that never ran is
  indistinguishable from a correct one.

## [0.45.3] — 2026-09-03

### Fixed

- **The mission fence prescribed `git -C`, which the gate denies** (#470).
  `maw/templates.py:_GATE_BEHAVIOR` — emitted by `render()` into every mission
  preamble for all three roles, and dispatched by `bst-maw-drive` — read
  *"no leading cd — use absolute paths or `git -C <path>`"*. `git -C` is refused
  by `_GIT_GLOBAL_HAZARDS` (#430). A seat that followed the fence was refused; a
  seat that reached for `cd` broke the same line's other half. Neither branch was
  compliant, inside the loop's own operating procedure. Pre-existing since #430.

  **The first revision of this fix rewrote the playbook that documents the fence
  and left the code that emits it untouched.** `mission-authoring.md` *describes*
  the fence; `templates.py:_GATE_BEHAVIOR` **is** the fence. Every dispatched seat
  would still have read the denied form, and the two surfaces would have
  contradicted each other. Review caught it by **invoking `render()`** rather than
  reading the playbook — the rule that a shipped command is verified by invoking
  it, not by reading the module. Both surfaces are now corrected, and
  `test_the_rendered_mission_fence_prescribes_no_denied_command` asserts against
  rendered output so the code cannot drift from the docs again.

  The issue proposed admitting `-C` when its target resolves inside a `file_write`
  root, reusing `_git_worktree_hazard`'s containment check. **That is not what
  shipped.** Three of the four playbook `git -C` sites are operator-run from the
  root repo — the `for N in 1 2 3` refresh loop in `worktree-freshness.md`, quoted
  again in `self-driving-loop-operations.md`, and a `.gitignore` check in
  `p6-per-role-identities.md`. A **raw** operator terminal has no PreToolUse hook,
  so those run there. An operator working through a Claude Code session in this
  repo **is** hooked — `.claude/settings.json` matches every Bash call and there is
  no operator/seat distinction anywhere in `hook_gate.py` or `shim.py` — and would
  be denied on every `git -C` whenever `BST_L0_ENFORCE=1` **and** `BST_MANIFEST_PATH` is set (`_should_enforce` requires both, so a flag alone leaves the seat audit-only). The marker is
  documentation for the guard test; the gate reads no marker. Loosening a fail-closed enforcement path to satisfy advice is changing
  enforcement to match documentation rather than the reverse. **`-C` remains
  unconditionally denied; no enforcement-path file was modified.** Tier: patch.

  **A limit on the supporting evidence, stated rather than implied.**
  `_default_seat_cwd` returns `<repo>/agents/<pane>` and passes it as `cwd=`, but
  its only consumer is `SubprocessDispatcher` — the **Windows** default.
  `TmuxDispatcher`, which `make_dispatcher` selects on Linux/WSL2 and which the
  self-driving playbook mandates, sets **no cwd at all**; a pane's cwd is set by
  whatever created it, which is outside this repo. So "a dispatched seat starts in
  its own worktree" is established for one transport of two. It does not overturn
  the decision — a seat with the wrong cwd is a reason to fix the pane, not to
  loosen the gate — but the claim is now scoped where it is made.

  **What the guard is, and what it gives up.** `tests/test_playbook_seat_commands.py`
  scans ```` ```bash ```` fences in `knowledge/playbooks/` plus the rendered fence,
  skipping any marked `<!-- context: operator -->`, and matches whole **lines**
  against the relocating git options (`-C`, `--git-dir`, `--work-tree`).

  An earlier design coupled it to `_bash_exec_hazard` through an extractor that
  split shell operators, joined `\`-continuations, neutralised heredocs and
  substituted placeholders, so that new gate rules would be inherited for free.
  Measured across six review rounds it did the opposite: **the extractor handed
  the gate spans that were not commands, and the gate answered `None` about
  them.** `git / gh / uv run / python3 / git -C <path>` classifies clean — the
  hazard stage reads `/` as the subcommand and stops walking before `-C` — so a
  fence could prescribe the denied form under a green suite. Three laundering
  paths were found that way, each inside the fix for the one before it, and one
  edit deleted the module's primary test outright under an ignored `ruff` F821.

  The line regex was measured head-to-head against that machinery on fifteen
  spellings: **it catches four the machinery missed, misses none it caught, and
  false-positives on nothing in the shipped fence** — at roughly an eighth of the
  surface (182 lines against 324), with no corpus counts, no floors and no
  extraction layer to be wrong. Per AGENTS.md § Lean Engineering that is rung ⑥
  dressed as rung ⑤, corrected.

  **What it gives up, stated rather than implied:** automatic inheritance of
  future gate rules. The option list is hand-maintained, so
  `test_the_denied_form_list_still_matches_the_gate` asserts every option named
  here is still a live `_GIT_GLOBAL_HAZARDS` member and fails loudly when that
  is owed. It also does **not** close #461's shape — `AGENTS.md:64` mandating
  `gh api` is a capability-lookup question in inline prose, not a hazard in a
  fence.


## [0.45.2] — 2026-08-08

### Fixed

- **The status board's CI column could never say ✓** (#449). `_status_ci_label`
  read `r.get("state")`, but `gh pr view --json statusCheckRollup` returns
  `CheckRun` objects — which carry `status` and `conclusion` and **have no
  `state` key at all**. The set of states collapsed to `{""}`, no branch
  matched, and the function fell through to its final `return "CI ?"`. On every
  pull request, since this repo moved to GitHub Actions.

  `CI ?` reads as "unknown", which is a plausible answer, so nobody
  investigated. That is the same shape as #443: the board asserting something
  untrue and doing it quietly. A column structurally incapable of saying ✓ or ✗
  is worse than no column, because the column implies the question was asked.

  Entries are now read by type. A `CheckRun` mid-flight has `conclusion: null`,
  so progress comes from `status` and the outcome from `conclusion`; a legacy
  `StatusContext` still uses `state`; a rollup may contain both. `CANCELLED`,
  `TIMED_OUT` and `STARTUP_FAILURE` count as failures — `conclusion` has more
  words than `state` did, and a cancelled job is not a pass. `CI ?` now means
  *no readable checks* and never *passed but unparsed*.

  The old test asserted `_status_ci_label([{"state": "SUCCESS"}]) == "CI ✓"` and
  passed for months. **The fixtures are now generated from a captured `gh`
  payload** rather than typed, because a hand-written dict that agrees with the
  implementation is how this survived — and because the first attempt at the
  fixture was typed and got two of three job IDs wrong.

## [0.45.1] — 2026-08-08

### Fixed

- **`git difftool --extcmd` ran arbitrary commands under the `git *` grant every
  seat holds** (#466). The hazard stage returned `None` for it *and* the string
  matched the `git *` that all three live manifests grant — arbitrary execution
  on every seat, with no wrapper, no interpreter and no shell metacharacter.
  `--extcmd` is `--exec` under a different spelling, and `_GIT_SUBCOMMAND_HAZARDS`
  was a three-entry flat list. Five more forms were confirmed executing against
  git 2.34.1: `difftool -x`, `rebase -x`, `bisect run`, `filter-branch
  --tree-filter`, and `clone -c core.hooksPath=<dir>` — the last because `-c`
  *after* the subcommand is `clone`'s own `--config`, by which point the
  global-option walk has already stopped.

  **The obvious patch is wrong in both directions, and that is what decided the
  design.** Adding `--extcmd` and `-x` to the flat list was simulated first: it
  false-denies `git clean -x -d -f`, where `-x` means *also ignored files*; it
  misses `git clean -xdf` anyway, because a clustered short option is a different
  token; and it leaves `bisect run`, `filter-branch` and `clone -c` open. A flag
  has no fixed meaning in git — a *(subcommand, flag)* pair does. So the table is
  now **keyed by subcommand**, and two rule shapes a flat flag list structurally
  cannot express are added beside it: a command passed as a positional verb
  (`git_exec_subcommand:bisect:run`, `…:submodule:foreach`), and config injection
  after the subcommand (`git_config_injection:-c`). `--exec`, `--upload-pack`
  and `--receive-pack` keep their subcommand-independent handling and their
  `git_exec_flag:<flag>` reason; the keyed entries emit the same reason, because
  to a blocked seat they are the same refusal.

  **`git clone` needed all three rules, and `--template` is the second proof of
  the thesis.** `git clone -h` documents three exec-bearing options twenty-one
  lines apart — `-c/--config <key=value>`, `-u/--upload-pack <path>` (which runs
  that path, measured, on a plain *local* clone with no `--no-local`) and
  `--template <dir>` (which copies that directory's `hooks/` into the new
  repository and fires them). `--template` earns its key exactly as `-x` did: it
  is a hooks directory to `clone` and `init`, and a commit-*message* stub to
  `git commit`, which executes nothing.

  **All three rules are keyed by subcommand, and the third one had to be
  corrected to get there.** Config injection first fired on any `-c` whose value
  carried an `=`, which refused `git grep -c 'BST_L0_ENFORCE=1'` — `-c` is
  `--count` to `grep`, and a pattern may contain an `=` — and `git switch -c
  feat/a=b`. Both are ordinary read-only seat actions, both were allowed before
  this change, and the reason string named a rule the seat was not breaking.
  Running `git <sub> -h` across all 262 subcommands this image ships finds a
  config-setting option on **`clone` alone**, so the rule is keyed there and the
  false denials disappear by construction rather than by a cleverer predicate.
  Short options are read the way git reads them — `-c v`, `-cv` and `-ncv` are
  one request — so the attached spelling `-ccore.hooksPath=<dir>` no longer walks
  past the rule that catches the spaced one.

  **A fourth rule, and the only one that is not a table: git's internal
  plumbing is refused by convention.** `git bisect--helper --bisect-run <cmd>`
  runs the command in one step, before the bisect-state check fails — the verb
  table caught `git bisect run` and the plumbing twin was one hyphen pair away.
  `git submodule--helper <command>` is the same shape. Any subcommand whose
  *name* contains `--` is now refused as `git_internal_helper:<name>`; a `--`
  in an option is untouched, so `git log --oneline` and `git diff --name-only`
  are unaffected. The predicate is the convention rather than a list of the ten
  helpers this image ships, because **the source every other table here was
  derived from is wrong in both directions for this set**. `git --exec-path`
  misses `upload-archive--writer`, which dispatches, and includes
  `mergetool--lib`, which does not — it is a mode-0644 shell library whose own
  first line says so, and `git mergetool--lib` answers "is not a git command".
  `git help -a --no-verbose` has the correct ten; plain `git help -a` has
  **zero** dashed names, because the default renders categorised prose, so the
  `--no-verbose` matters to anyone reproducing this. An enumeration is
  therefore only right if the maintainer picks the one accurate source out of
  four — and that is before the eleventh helper a later git adds. The
  convention has no such dependency and costs nothing measurable:
  `git grep -InE 'git [a-z][a-z0-9-]*--'` over the whole tree, including the
  L0 tests, matches nothing.

  **`git remote-ext <remote> <url>` executes its second positional**, and is
  now a row in a table that already existed — the subcommand *is* the executor,
  no verb and no flag, so it joins `bisect run` and `submodule foreach` as
  `git_exec_subcommand:remote-ext`. It is more than floor residue because it
  defeats a control git itself enforces: `git clone "ext::<cmd>"` is refused by
  git via `protocol.ext.allow`, and calling `remote-ext` directly skips the
  transport dispatch where that check lives. Its sibling `git remote-fd` was
  measured **not** to execute and is deliberately absent — this table holds
  what was watched running, not what looks similar.

  **Why every derivation missed it, which is worth more than the row.** Both
  independent wider sweeps keyed on help text naming a `<command>`, `<cmd>`,
  `<exec>` or "path to". `git remote-ext -h` says **`<url>`**. That is a
  demonstrated floor on the `-h`-derived *method*, not the generic "this table
  is a floor": an enumeration built from help text is bounded by the vocabulary
  of that help text, and git's is not written to a schema. Re-keying the sweep
  on `<url>`/`<remote>`/`<address>` afterwards returned ten subcommands, of
  which only `remote-ext` executes, so that dimension is now closed too.

  The denials reach through a wrapper too — `uv run git difftool --extcmd=…` —
  since #453 made the recursion share `_git_hazard`. Nothing was inverted to an
  allowlist: a usage-derived subcommand allowlist would have admitted `rebase`,
  `clone` and `worktree`, which carry three of the six measured forms, and the
  only available input for building one (grep over prose) was falsified in a
  single iteration. That inversion is filed, with sink telemetry as its
  precondition. No manifest changed and no seat command was lost: a survey of
  every `git …` occurrence in the playbooks, role prompts, scripts, docs,
  workflows and sources — 38 distinct subcommands, 359 mentions, extracted with a
  walk that sees past global options rather than a bare regex — finds
  `difftool`, `mergetool`, `filter-branch`, `bisect`, `submodule`, `daemon` and
  `instaweb` at **zero**.

  **What this does not do, stated the same way in `README.md` and in the code.**
  The git exec table is a floor: it was derived from the documented option
  surface of git 2.34.1 and does not know about a subcommand, flag or spelling
  that a later git adds. The table was read off `git <subcommand> -h` on git
  2.34.1 (Ubuntu 22.04/WSL2). CI runs `ubuntu-latest` and `windows-latest` — the
  `CI_RUNNER` repository variable is unset — and neither image pins a git
  version, nor was either read while writing this, so the table ships against a
  git it was not derived from. That edge is unknown rather than covered; it is
  not a claim that CI's git matches, and not a claim that it does not.
  `git daemon --access-hook`, `git instaweb`, `git maintenance run` and
  `git help --web` are **unverified, not safe**: they are open, they were not
  confirmed executing here, and they are deferred rather than closed on
  plausibility.

  `git for-each-repo --config=<key> <args>` is **open and measured open**, and
  was on the "unverified" list one revision ago — the same mistake as
  `clone -u`, corrected rather than reworded. It runs `git <args>` in every
  repository the config key lists, and it **re-enters this entire rule set from
  outside**: `git config --add maintenance.repo <path>` is allowed, and
  `git for-each-repo --config=maintenance.repo rebase -x id` then executes the
  `rebase -x` that the table above refuses when a seat types it directly.
  Nothing here follows a nested `git`, so the fix is recursion rather than a
  table row — a different mechanism from anything in this change, and its own
  issue.

  **The `ext::` transport is allowed at this gate, deliberately.**
  `git clone "ext::/tmp/w.sh" d` draws no hazard here, and git refuses it on
  its own (`transport 'ext' not allowed`, from `protocol.ext.allow`).
  Modelling that would mean tracking `protocol.*.allow` config this stage
  cannot read, and a rule whose correctness depends on state it cannot see is
  worse than no rule — the gate does not model git's transport policy and
  should not start. What is worth recording is that the control is git's, not
  ours, and **step one of removing it is allowed here**:
  `git config protocol.ext.allow always` draws no hazard, because `protocol`
  is not in `_GIT_CONFIG_HAZARD_KEYS`. That is the same two-step shape as
  `git config difftool.x.cmd`, in the same table, and belongs to the same
  issue. There is also a **named,
  accepted over-match**: the clustered short-option scan reads a token's leading
  alphanumeric run as option letters, because knowing where a value begins would
  need the per-subcommand option grammar this change refuses to build — so
  `git rebase -S<keyid>` and `git difftool -O<orderfile>` whose value contains an
  `x` are refused as `git_exec_flag:-x`. That is reachable rather than
  impossible (a keyid may be an e-mail, a pickaxe string is arbitrary text), and
  it is the fail-closed direction: a denial the seat can read, with a working
  spelling one space away. `clone: {-u}` extends the same over-match:
  `git clone -oupstream <url> <dir>` and `git clone -bunstable <url> <dir>`
  carry a `u` in an attached value and are refused as `git_exec_flag:-u`, with
  the same one-space workaround (`git clone -o upstream`).
  One further route is **open and measured open**: `git config difftool.x.cmd
  '<cmd>'` is not refused (`difftool`/`mergetool` are absent from
  `_GIT_CONFIG_HAZARD_KEYS`) and `git difftool -t x HEAD` then runs it. That is
  a different table from the ones #466 enumerated and gets its own issue.
  `git submodule foreach` is refused on the strength of its documented shape,
  never watched executing, because this repository has no submodule. And the
  #455 residue is unchanged — `file_write`
  **does not and cannot constrain a child process**:
  it matches the shim's own `Write`/`Edit` calls, so an
  allowlisted delegate that executes code reaches everything the OS allows, and
  a delegate nobody listed is still refused as `unlisted_delegate:<name>`. What
  bounds a seat is the **`bst-agent` user and POSIX modes**, not this stage.

## [0.45.0] — 2026-08-08

### Changed

- **A wrapper may now only launch a delegate the code names** (#455). #453 made
  `uv run` transparent and then asked the leaf a denylist question — "is this a
  listed interpreter?" — so everything unlisted walked through. Three routes
  were confirmed on the enforcement path, each returning `None` from the hazard
  stage *and* matching the `uv run *` that every live manifest grants: `uv run
  cp|mv|tee|dd|install|rm|chmod` with no interpreter at all; unlisted wrappers
  carrying a shell the gate would otherwise refuse (`find … -exec sh -c {} +`,
  `flock`, `script -c`, `su -c`, `ssh`, `docker run`, `make`); and `uv run
  $SHELL -c id`, which the gate reads before expansion.

  Extending the two tables was measured and rejected: two rounds of additions
  still left `find -exec`, `ssh <host> <cmd>` and `docker run` open, because
  each needs its own argument grammar. So the leaf is **inverted**. A command
  reached *through a wrapper* must resolve to a delegate on a short allowlist —
  `pytest`, `ruff`, `mypy`, `uv`, `uvx`, `git`, any `python` spelling, any
  `bst-*` console script — and anything else is refused as
  `unlisted_delegate:<name>` before any capability is consulted. One predicate
  closes all three routes; `_DELEGATING_WRAPPERS` and `_INTERPRETER_FLAGS` did
  not grow by a single row and keep their old jobs. The delegate is resolved
  past `uv`'s own options as the *last* candidate the walk can still reach, so
  `uv run --with pytest cp /tmp/a /opt/x` is refused on `cp` rather than
  admitted on `pytest`.

  Unlike everything else in that stage this list fails **closed**: the floors
  above it fail open, so what they miss is a hole nobody sees, while what this
  misses is a denial somebody reads. The first time a seat needs a delegate
  nobody listed it is denied, the refusal names the delegate and the rule, and
  the unblock is one line in a tracked, reviewed, CI-visible PR — not an
  operator re-minting a gitignored manifest that the next re-mint silently
  undoes. No manifest changed and no seat command was lost: the three live
  grants stay `uv run *`, and the Step-0 mission-verify heredoc
  (`uv run --project /opt/bst-sa python - <<'PY'`) that `maw/templates.py`
  emits on every dispatch still runs.

  **What this does not do, stated the same way in `README.md` and in the code.**
  `file_write` **does not and cannot constrain a child process** — it matches
  the shim's own `Write`/`Edit` calls, so any program a seat launches writes
  wherever the OS lets it. #452 and #455 both describe the `uv run cp` route as
  defeating the `file_write` fence; there was never a fence there to defeat. An
  *allowlisted* delegate that executes code reaches everything the OS allows:
  `uv run pytest` runs the seat's own test files, `uv run python3 <script>` runs
  whatever the seat just wrote, and agents 2 and 3 are granted `python3 *`
  outright. What bounds a seat is the **`bst-agent` user and POSIX modes**, not
  this stage. `python -` on stdin (#454) stays open by choice, because the
  heredoc above is a live templated procedure.

## [0.44.3] — 2026-08-07

### Fixed

- **The shell-escape guard only inspected `git`** (#452). `_bash_exec_hazard`
  returned `None` for any first token but `git`, and every manifest grants
  `uv run *` — so `uv run bash -c '<anything>'` was arbitrary shell on all three
  seats, and `uv run git -c alias.x='!sh' x` walked past the ~30 `git` rules
  #426/#430 built by prefixing them with four characters.

  The fix is not a denylist of shell names bolted onto the front. `uv run` is a
  **wrapper**: its whole job is to delegate. So the stage treats wrappers as
  transparent, strips them, and evaluates the delegated command in their place —
  turning "which arguments to `uv run` are dangerous?", which has no answer,
  into the question the stage already answered for `git`. The git rules are
  inherited through the recursion for free, and so is every rule added later.

  At the leaf, the predicate is not "this binary is dangerous" — `python3` is
  how the seats run `scripts/*.py`. It is "the command takes its program as
  inline **text** rather than as a path or a module", so the check keys on the
  flag and a (binary, flag) pair: `bash -c` and `python3 -c` are refused,
  `pytest -c pytest.ini` and `python -m pytest -c setup.cfg` are not. Refusal
  still happens before capability matching, so a manifest granting exactly the
  exploit string is still denied — `keys/` is gitignored, and a narrow manifest
  is a claim no CI job can check.

  The interpreter list is a floor and says so in the code: an interpreter nobody
  listed fails open there, and what bounds the residue is the manifest and
  ADR-0009, not this stage. `python -` (program text on stdin, via heredoc) is
  the same hole and is deliberately left open — `uv run --project … python - <<'PY'`
  is emitted by `maw/templates.py` and documented in ADR-0005 and the
  self-driving playbook, so closing it means changing those first.

## [0.44.2] — 2026-08-06

### Fixed

- **`bst-coffee status` was pointing at a repository that does not exist, and
  reported it as "all clear"** (#443). The `--repo` default was
  `BizEraERP/bst-coffee`; the real remote is `bstBizEra/bst-sa`, and
  `gh api /repos/BizEraERP/bst-coffee` returns 404. Every fetch the board made
  had been failing for as long as the subcommand has existed.

  The wrong slug is the smaller half. `_gh()` returned `[]` on any non-zero `gh`
  exit and the `gh pr list` block did the same, so a 404 rendered as
  "(no open missions) / (no open PRs)" and exited 0 — byte-identical to a
  healthy, quiet repository. An ops board that cannot reach GitHub and says
  nothing is wrong is worse than one that crashes: the failure mode is the
  healthy state, so there is nothing for anyone to notice. That property is why
  it survived undetected, not bad luck.

  `_gh()` now returns `None` for "could not find out", distinct from `[]` for
  "nothing is open". An unreachable section renders as `‼ UNREACHABLE`, the
  board carries a `‼ DEGRADED` banner naming the repo it could not read, the
  underlying `gh` stderr goes to stderr, and the command exits 1. Under
  `--json` the section is `null` rather than `[]`, so a script gets the same
  distinction the human does.

  The default is now interpolated into the help string instead of being retyped
  in it — the two lines were separate literals, which is how they came to
  disagree.

### Added

- **Tests that execute the subcommand.** `tests/test_status_board.py` imported
  three pure helpers and never called `main(["status", …])`; `report`, `quote`,
  `breakeven`, `--version` and `--help` were driven end-to-end and `status`
  never was. The rendering was covered, the wiring and the defaults were not,
  and that is precisely where the bug lived — the #440 lesson a second time: a
  test that imports the module is not a test that the shipped command works.

  Four new tests drive `status` through the real parser with `gh` stubbed. The
  two that matter are a pair: the unreachable board and the genuinely-empty
  board are rendered in the same test and asserted to *differ*, in output and in
  exit code. A test that only checked "the failure prints something" would pass
  against the very bug being fixed.

  `test_status_default_repo_matches_the_real_remote` pins the default against
  `scripts/pre-push-gate.sh`'s `BST_REPO` default and, when an origin remote is
  observable, against `git remote get-url origin` — parsed from both, never
  retyped. Hardcoding the slug in the test would have created a third copy to go
  stale, which is the shape of the original defect.

## [0.44.1] — 2026-08-06

### Fixed

- **The release workflow could not have published anything** (#444).
  `.github/workflows/release.yml` ran `uv run pytest -q` as its Test gate with no
  `GH_TOKEN`. GitHub Actions sets `GITHUB_ACTIONS=true` on every step, and
  `tests/test_roadmap_truthfulness.py` deliberately *fails* rather than skips in
  that state when `gh` cannot read issue state — so the gate went red and the job
  stopped before `uv build`. The next `vX.Y.Z` tag push would have produced no
  release at all.

  Nothing noticed because the two halves have never run together. #408 added the
  fail-loudly branch and granted the token to `ci.yml`, the only workflow it had
  in view; the roadmap test landed 2026-08-03; the newest tag is `v0.36.1` from
  2026-06-24. A defect can sit in a release path indefinitely when the release
  path does not run — and this one is seven versions of staleness deep, with
  `README.md` and `docs/USAGE.md` still telling users to install by downloading a
  wheel from a Release.

  The Test gate now sets `GH_TOKEN: ${{ github.token }}` and the job requests
  `issues: read` alongside its existing `contents: write` — the grant without the
  scope would have looked fixed and behaved broken, since the default token
  carries contents+metadata only.

- **`release.yml` installed Python 3.12 against `requires-python = ">=3.13"`.**
  `uv sync` most likely self-healed by fetching 3.13, so the visible cost was a
  wasted download — but "most likely" is the point: that path had not run since
  `50f6e97` raised the floor, so it was a second unexercised assumption sitting
  in the same file as the first.

### Added

- **`tests/test_workflow_contracts.py` — the half that matters.** Fixing one
  `env:` block fixes one workflow; the new tests make the rule hold for every
  workflow on disk, so a third one cannot reintroduce the gap in silence. They
  **parse** the YAML rather than grepping it: a `grep GH_TOKEN release.yml` was
  already satisfied by the token six lines below the gate that needed it. What is
  asserted is that the token is in scope *for the step that runs pytest* —
  step-, job- or workflow-level `env`, all three accepted. The Python check
  resolves the `requires-python` specifier instead of comparing against the
  literal `"3.13"`, which would keep passing after the next bump while checking a
  number nothing uses.

  The pytest detection is itself a tested function with thirteen cases, because
  the first version of it — a bare `\bpytest\b` search — was wrong on the first
  workflow it met: `uv pip install pytest` and `echo "installing pytest
  standalone"` both live in `ci.yml`, and neither runs the suite.

  No scope guard is added. ADR-0008 measured 27 guards holding 4,547 allowlist
  entries of which 94.9% are redundant copies; a 28th would grow exactly the
  number that ADR is about.

## [0.44.0] — 2026-08-06

### Added

- **Three console scripts are shipped again**: `bst-pipeline`, `bst-maw-drive`
  and `bst-maw-memory` (#442). Minor tier, not patch — a user gains three
  commands that could not be run at all, which is new surface rather than a fix
  to shipped behaviour.

  All three were deleted by `50f6e97` (PR #367, *"implement drive_many"*), a
  concurrency change that replaced `pyproject.toml` wholesale. The same stroke
  repointed `bst-coffee` at a non-existent `cli:app`, and *that* half was loud —
  it raised `ImportError` on every invocation and #440 fixed it a day later. The
  other three raised nothing. A command that has been deleted does not fail; it
  is simply absent, and nothing in this repo asked whether it should be there.
  They were gone for six weeks.

  `bst-maw-drive` is described as the supervised drive console for the
  self-driving loop in six governance documents. Those documents were promising
  a command the package did not ship. `bst-maw-memory` is worse:
  `src/bst_coffee/memory/cli.py` had no entry point *and* no test — it appeared
  in `tests/` only as a string inside scope-guard file lists, never imported and
  never called. It worked, which is why nobody noticed.

- **`bst-pipeline --help` and `bst-maw-drive --help`** now print usage and exit
  0. Both parse arguments by hand, so `--help` previously fell into the
  usage-error branch: `bst-pipeline` tried to open a CSV named `--help` and
  exited 2. Restoring a command means restoring one a user can ask about.

### Fixed

- **The entry-point check could not see a deletion** (#442).
  `tests/test_entry_points.py`, written by #440 to close exactly this class,
  parametrizes over whatever `pyproject.toml` currently declares — so a script
  removed from the declaration is a script it stops checking. It proved the
  declaration was internally consistent, never that it was complete. It now
  carries `_SHIPPED`: an explicit list of the four commands and *why each one
  ships*, compared against the declaration, with a test that replays `50f6e97`
  on a synthetic declaration to prove the floor can fail. Same defect as #440,
  one level up.
- **`src/bst_coffee/memory/cli.py` has real coverage** — a test that drives its
  `main()` with argv, ranks memory entries and checks `--limit` is honoured.

## [0.43.1] — 2026-08-05

### Fixed

- **The `bst-coffee` command never ran.** `[project.scripts]` declared
  `bst_coffee.cli:app`; there has never been an `app` in `cli.py`, so the
  installed console script raised `ImportError` on every invocation. Now points
  at `cli:main`. 986 tests passed over this for the entire life of the entry
  point — they all call `main()` directly, and nothing ever went through the
  command a user types. `tests/test_entry_points.py` now resolves every declared
  script *and* executes it.

## [0.43.0] — 2026-08-05

### Added

- **Cross-repo facts are fetched, not transcribed** (#417 Phase 0).
  `scripts/cross-repo-facts.py` reads open PR/issue counts for the sibling
  repositories live, and `tests/test_cross_repo_claims.py` fails when
  `roadmap.html`'s LIVE region states such a count. Minor rather than patch
  because it adds a script and a check, not because anything was broken.

  A CI test that *verified* those numbers cannot exist: `secrets.GITHUB_TOKEN`
  is scoped to `bstBizEra/bst-sa` and the siblings are private, so the fetch
  404s — and a helper that swallows the error would report "0 open PRs" and
  pass vacuously. Verification is impossible in CI; prohibition is not.

## [0.42.1] — 2026-08-05

### Fixed

- **W8 · `safe.directory` must not name a path inside the repo.** The fence
  around `agents/1-3` *is* git's "detected dubious ownership" refusal. A single
  `safe.directory` line in `~/.gitconfig` had turned it off for `agents/2` and
  nothing else, so the fence held on two seats and was open on the third with
  nothing reporting the difference. The entry is removed and the gate now warns
  on any entry inside the repo — reading all three config scopes, since a
  system-scope entry is invisible to `--global` (#429).

## [0.42.0] — 2026-08-05

**A catch-up release.** The version sat at `0.41.0` from 2026-07-08 while seven
code-bearing PRs merged, because the Version Policy was stated in four places and
enforced in none (#423). Rather than invent `0.42.0`…`0.48.0` retroactively for
releases that never existed, this single section names every PR it covers. Minor
tier because #402 added a feature; that is the floor for the span.

### Added

- **BST-SA runs natively on Windows** — the L0 gate, mission transport and seat
  launcher no longer require WSL2. The tmux orchestration, `keys/` POSIX
  permissions and the `bst-agent` user fence remain WSL2-only by design (#402).
- **W5 · L0 manifest expiry** prints a countdown on every push. All three
  manifests had sat 19 days expired before a human noticed, because the only
  prompt was a calendar reminder (#405, #412).
- **W6 · shared-repo mode** warns when `core.sharedRepository` stops being
  group-sharing, and scans `.git` for the *property* rather than trusting the
  setting — the setting does not cover linked-worktree metadata (#413, #414).

### Fixed

- **Live token exposure**, a **vacuous enforcement gate**, and a repo that could
  not describe itself; adds the `self_description` pytest marker so the claims a
  repo makes about itself are enumerable (#406).
- **Three checks green-lit the defect they were built to catch.** W6 reported
  `[OK]` for `0640`/`0600`; W5 announced "EXPIRED" when its own checker was
  merely missing; the #410 rationale guard was bypassable by choosing where to
  paste (#420).
- **The audit sink guessed its read port** as `write_port + 1` — a port nobody
  reserved. WinNAT reserves blocks of the ephemeral range, so this was a coin
  flip that turned `windows-latest` red on unrelated PRs. Both ports are now
  allocated (#424, #427).

### Security

- **`bash_exec: ["git *"]` admitted arbitrary shell.** Bash targets are matched
  by `fnmatch` against the raw command string, so `git -c alias.x='!sh' x`
  matched — placing every other capability and the `file_write` fence downstream
  of a shell the grant already permitted. Shell-escape forms are now refused
  **before** the capability lookup, so no grant can authorize them (#426, #430).

## [0.41.0] — 2026-07-08

### Added

- **M-LOOP-1 PR 1: eval-first missions, spec-delta steering doctrine, feedback
  intake** (issue bst-sa#6, D4–D6). Mission schema gains a required `evals`
  field (machine-checkable acceptance evals; prose does not qualify);
  `archi-plan.md` gains `## Acceptance evals` + `## Product review recipe`;
  `engin-build.md` termination is eval-first with a return-to-plan rule;
  `rev-review.md` requires REV to re-run evals and cite exit codes.
  `mission_evals` pytest marker registered; `tests/evals/` convention +
  M-LOOP-1's own evals; mechanical floor in `test_maw_mission_schema.py`
  (template PR dropping `evals` fails CI). D5 doctrine playbook
  `knowledge/playbooks/spec-delta-steering.md` (validator follows after #2
  merges). D6 intake: `.gitea/ISSUE_TEMPLATE/feedback.md` +
  `docs/governance/feedback/README.md` (FBS records, closing rule,
  human-triggered cadence, rrr-vs-FBS routing test). Docs/templates/tests
  only — no runtime code.
- **M-GATE-1: typed interrupt schema for human gates** (bstGitea issue 2). New
  pure `maw/interrupts.py`: `Interrupt`/`Resolution` frozen dataclasses derived
  from agent-inbox `HumanInterrupt`/`HumanResponse` (exactly-one payload
  invariant at construction), sha256 action hash (edit ⇒ new hash ⇒ prior
  accept cannot authorize the amendment), A2A-aligned `a2a_state()`
  (totality-tested against the controller kind set), comment render/parse with
  machine markers (absence = ordinary comment; malformed payload = loud
  `InterruptParseError`), and `json_schema()` as the single wire-format source
  for M-BPRO-1 T2. Orchestrator shell: human-gate notices now carry the
  rendered typed interrupt; `build_state` derives `human_approved` from a
  trusted, hash-current `accept|edit` resolution with a fail-closed
  `trusted_resolvers` allowlist (empty/missing/unreadable ⇒ no resolution
  applies; the legacy untyped `+1` NEVER applies to a gate that emitted a
  typed interrupt). `controller.py` untouched (zero-diff acceptance test).

### Changed

- **M-LINT-1 PR-10 (mission-terminal): `tests/test_maw_concurrency.py` format
  debt cleared — M-CI-1 debt fully cleared** (issue bst-sa#8, follow-up to
  PR-9). The last entry is removed from the `[tool.ruff]` extend-exclude list,
  so the now-empty `extend-exclude` line and its M-CI-1 debt comment are
  deleted from `pyproject.toml` — no per-file-ignores and no extend-exclude
  remain. The file is reformatted with `ruff format` (two comment-spacing
  hunks) and the previously masked SIM117 in `waiter()` — nested
  `with gate:` / `with _log_lock:` — becomes a single
  `with gate, _log_lock:`. The file's self-anchored scope guard
  (`test_no_unrelated_modifications`) fires on this diff, so its expected set
  gains `pyproject.toml` and `CHANGELOG.md`. No behavior change; the M-CI-1
  format debt is now fully cleared.
- **M-LINT-1 PR-9: `maw/templates.py` format debt cleared** (issue bst-sa#8,
  follow-up to PR-8). `src/bst_coffee/maw/templates.py` is removed from the
  `[tool.ruff]` extend-exclude list and reformatted with `ruff format` only
  (no manual edits): a single `render_signed` signature collapses onto one
  line. Template/envelope content is byte-identical — `test_maw_templates`
  and `test_maw_mission_schema` pass unchanged. Only
  `tests/test_maw_concurrency.py` remains in extend-exclude (M-CI-1 format
  debt). No behavior change.
- **M-LINT-1 PR-8: `l0/sink_server.py` SIM102 debt cleared** (issue bst-sa#8,
  follow-up to PR-7). The nested read-token check in the read handler's
  `do_GET` — `if read_token is not None:` wrapping
  `if not _tokens_match(presented, read_token):` — collapses into a single
  `and` condition, keeping the write-token-forbidden comment and check above
  it untouched. This was the last entry in
  `[tool.ruff.lint.per-file-ignores]`, so the whole table (and its M-CI-1
  debt comment) is removed from `pyproject.toml`; the M-LINT-1 per-file lint
  debt is now fully cleared. No behavior change.
- **M-LINT-1 PR-7: `l0/shim.py` BLE001 debt cleared** (issue bst-sa#8,
  follow-up to PR-6). The single flagged broad-except — `except Exception`
  around `load_pem_public_key` in manifest verification — is KEPT broad and
  gains a per-line `# noqa: BLE001` with a one-line reason: the fail-safe
  contract is that any pubkey-load failure must become a structured
  `ManifestError` → `HALT_HARD`; narrowing to listed exception types risks an
  unlisted exception crashing the shim instead of halting it. The file's entry
  is removed from `[tool.ruff.lint.per-file-ignores]` so new debt in the file
  is gated again; no behavior change.
- **M-LINT-1 PR-6: `l0/monitor.py` SIM105+BLE001 debt cleared** (issue
  bst-sa#8, follow-up to PR-5). The three best-effort try/except-Exception-pass
  blocks (the two sink `record_event` logs and the `reap_expired` call) become
  `contextlib.suppress(Exception)` — each rewrite clears a SIM105 and its
  co-located BLE001. The four remaining monitor-tick broad-excepts (revoke
  probe, cluster-halt probe, sink-health probe, chain signer) each protect a
  tick from an injected probe/signer failure — the L0 liveness contract is
  that the monitor loop never dies — and two carry recovery logic
  (`healthy = False`; early `return`), so they cannot become suppress; they
  keep `except Exception` and gain a per-line `# noqa: BLE001` with a
  one-line reason. The file's entry is removed from
  `[tool.ruff.lint.per-file-ignores]`; no behavior change.
- **M-LINT-1 PR-5: `l0/lease.py` SIM105+BLE001 debt cleared** (issue bst-sa#8,
  follow-up to PR-4). The inner best-effort `lease_issuance_failed` sink-log
  try/except-Exception-pass in `LeaseTracker.issue` becomes
  `contextlib.suppress(Exception)` — one rewrite clears both SIM105 and the
  file's only flagged BLE001. The outer `except Exception as exc` (any sink
  failure unwinds the stored lease and re-raises as `LeaseIssuanceError`) is
  kept as-is and needs no noqa: ruff exempts re-raising handlers from BLE001.
  The file's entry is removed from `[tool.ruff.lint.per-file-ignores]`; no
  behavior change.
- **M-LINT-1 PR-4: `l0/halt.py` SIM105 debt cleared** (issue bst-sa#8,
  follow-up to PR-3). The try/except-ProcessLookupError-pass around the
  SIGKILL escalation in `HaltController.halt_hard` becomes
  `contextlib.suppress(ProcessLookupError)`, keeping the explanatory
  comment ("SIGTERM took") above the block. The file's entry is removed
  from `[tool.ruff.lint.per-file-ignores]`; no behavior change.
- **M-LINT-1 PR-3: fx/pipeline BLE001 debt converted to per-line noqa** (issue
  bst-sa#8, follow-up to PR-2). The three intentional defensive broad-excepts —
  `exchange_rate.py` (any fetcher failure → `LAST_KNOWN_RATE`, per docstring),
  `fx_cache.py` (failed fetch → cache-chain fallback, per docstring), and
  `pipeline_runner.py` (per-row failure isolation) — keep their `except
  Exception` (narrowing would change the documented fallback contract) and gain
  a per-line `# noqa: BLE001` with a one-line reason. All three files removed
  from `[tool.ruff.lint.per-file-ignores]`, so any NEW broad-except in them is
  gated again. Zero behavior change.
- **M-LINT-1 PR-2: test-file ruff debt cleared** (issue bst-sa#8, follow-up to
  PR-1). Pure style, zero behavior: `dict(...)` keyword calls become dict
  literals in `tests/test_export_cost.py` (C408 ×13) and
  `tests/test_maw_controller.py` (C408 ×1); the tamper-signature if/else in
  `tests/test_l0_shim.py` becomes ruff's suggested ternary (SIM108). All three
  entries removed from `[tool.ruff.lint.per-file-ignores]`.
- **M-LINT-1 PR-1: `scripts/refresh-manifests.py` ruff debt cleared** (issue
  bst-sa#8, follow-up to M-CI-1). Deleted the dead 3.10-compat mid-import
  alias `UTC = timezone.utc` (repo requires ≥3.13) in favor of
  `from datetime import UTC`, making the import block contiguous — one
  deletion clears E402 ×4 + UP017. The file's entry is removed from
  `[tool.ruff.lint.per-file-ignores]`; no behavior change.

## [0.40.0] — 2026-07-07

### Added

- **M-TOK-1: FTS5/BM25 search + observation masking** (`#1`). `MemoryStore`
  gains a trigger-synced external-content FTS5 index (idempotent migration,
  `'rebuild'` backfill for pre-FTS DBs); `search()` is BM25-ranked with id-ASC
  tie-break and a legacy-LIKE backstop (recall superset, API unchanged). New
  pure helper `mask_observations(events, keep_last=N)` — idempotent,
  property-tested (seeded, no hypothesis). No new runtime dependencies.

## [0.39.0] — 2026-06-28

### Changed

- **P7 agent-side HMAC verify** (`#378`): `render_signed()` gains an optional
  `hmac_hex` keyword parameter. When provided, the X-BST-Sig header is prepended
  as the first line and a Step 0b HMAC-SHA256 verify instruction is appended after
  the Ed25519 Step 0. Callers that omit `hmac_hex` get identical P6 output —
  fully backward-compatible. `TmuxDispatcher.dispatch()` now calls
  `render_signed(..., hmac_hex=hmac_hex)` instead of a separate prepend.

## [0.38.2] — 2026-06-27

### Changed

- **chore(guards): add bstGitea file paths to scope guard expected sets** ([#377]).
  Adds 10 `docs/bstGitea/` and `scripts/bstGitea_*` paths (post-#376 merge) to the
  `expected` frozenset in all 22 non-micro scope guard tests. 220 insertions total
  (22 files × 10 paths). Patch bump only — no source or behaviour change.

## [0.38.1] — 2026-06-27

### Fixed

- **REV bugs (c)+(e): templates test skip-masking + empty-sig contract** (REV audit).
  Bug (c): `test_step0_recipe_runs_under_uv_run_python` silently skipped recipe
  failures when `returncode != 0` and no `"ok "` in stdout — replaced with
  `assert returncode == 0` so broken recipes surface as failures. Bug (e): ADR-0005
  §3 stated `render_signed` omits Step-0 when `sig=''`; the actual implementation
  always emits Step-0 (fail-closed). Two new tests confirm:
  `test_render_signed_empty_sig_includes_step0_block` and
  `test_render_signed_empty_sig_fails_verification`.

## [0.38.0] — 2026-06-26

### Added

- **P6 dispatch-signing wiring — X-BST-Sig HMAC-SHA256 header** ([#346]).
  Wires `sign_dispatch` from `signing.py` into `TmuxDispatcher.dispatch()` as a
  second, independent authentication layer alongside the existing Ed25519 path.
  A new `X-BST-Sig: <hex>` header line is prepended to every dispatched mission
  body when `BST_OPERATOR_KEY` names a readable secret file. If the key is
  absent or unreadable the dispatch proceeds unsigned with a WARNING log
  (graceful degradation — never blocks). The HMAC covers
  `canonical_bytes(unsigned)` — the same five-field payload as Ed25519. ADR-0004
  status updated from Proposed → Accepted with an Implementation section.

## [0.37.0] — 2026-06-26

### Added

- **P5 dispatch signing — HMAC-SHA256 sign/verify stubs** ([#346]).
  Introduces `src/bst_coffee/maw/signing.py`: a pure, stdlib-only HMAC-SHA256
  signing complement to the existing Ed25519 operator-key signing in
  `mission.py`. Two functions: `sign_dispatch(env, secret) → str` (returns
  hex HMAC of canonical envelope bytes) and `verify_dispatch(env, secret) →
  MissionVerdict` (fail-closed constant-time verify). Suitable for CI/bootstrap
  contexts where Ed25519 key provisioning is impractical (see ADR-0004).
  - `docs/adr/0004-mission-dispatch-signing.md` — ADR documenting the decision
    (options considered, rationale, consequences). Ed25519 remains the operator
    dispatch standard; HMAC-SHA256 is the lightweight complement.
  - `src/bst_coffee/maw/__init__.py` — exports `sign_dispatch` /
    `verify_dispatch` on the `bst_coffee.maw` public surface.
  - `tests/test_maw_signing.py` — 3 tests: roundtrip, wrong-secret rejection,
    tampered-payload rejection.
  - Zero new runtime dependencies (stdlib `hmac` + `hashlib` only).

[#346]: https://github.com/BizEraERP/bst-sa/issues/346

## [0.36.1] — 2026-06-24

### Changed

- **ADR-0003 doc-only fix — ICO-differential default is a conservative floor, not a
  market estimate** ([#309]). Three-file change, no behavior/API/value change:
  - `src/bst_coffee/ico_pricing.py` — `DEFAULT_ICO_DIFFERENTIAL` comment rewritten to
    label −0.30 as a conservative floor and point to the channel-range table.
  - `src/bst_coffee/cli.py` — `--ico-differential` help text updated in both `quote` and
    `export-cost`/`breakeven` to describe −0.30 as a floor, enumerate the real channel
    ranges (+0.15→+2.20), and reference the cost-model doc.
  - `docs/research/coffee-export-cost-model.md` — new § 7c *ICO-benchmark channel ranges*
    with the validated RWAE 2023 + LCA 2025 table (commodity robusta Thailand +23%;
    specialty arabica EU/Japan +81%–+217%; conservative floor −30%).

[#309]: https://github.com/BizEraERP/bst-sa/issues/309

## [0.36.0] — 2026-06-24

### Added

- **Lightest memory retrieval — `bst-maw-memory search` over the git-native memory**
  ([#243], Phase 2.1 of #207). A ranked keyword search that makes the bounded-cost
  index (#210) *actionable* (rank, not just browse). **Pure stdlib — no vector DB,
  no embeddings, no new deps**; Phase 2.2 (vector/semantic) stays deferred with its
  own trigger (a concrete keyword-miss incident, or the archive past ~2–3k lines).
  - **Shared parser** (`src/bst_coffee/memory/parse.py`) — the section/front-matter
    parser is factored out of `scripts/gen-memory-index.py` so the index generator
    and search read from **one** parser. `parse_frontmatter` additionally captures
    `metadata.role` / `created_at` / `tags` / `title` (inline-flow `[a, b, c]` tags);
    the generator ignores the new fields, so `memory/INDEX.md` renders byte-identical
    (the freshness drift-guard stays green).
  - **Pure core** (`src/bst_coffee/memory/search.py`):
    `search_memory(entries, query, *, now, type=None, role=None, tags=None, limit=10)`.
    AND-filters (`type` reconciles ADR-0001 legacy aliases like `reference`↔`knowledge`;
    `role`; `tags` all-present), then scores by **keyword overlap + a bounded recency
    weight** that only **tie-breaks** (never dominates relevance). `now` is injected —
    no IO / clock / network in the core, so it is deterministic for a given
    `(entries, query, now)`; missing `created_at` → recency 0.
  - **Thin CLI** (`src/bst_coffee/memory/cli.py`, console entry `bst-maw-memory`) —
    the only impure seam: reads `memory.md` (+ any `memory/rrr-*.md`) via the shared
    parser, stamps `now = datetime.now(UTC)`, prints ranked hits (`score · name ·
    type`, description, link). Flags: `search "<query>" [--type --role --tag(repeatable)
    --limit]`.
  - Unit-tested pure (`tests/test_memory_search.py`): determinism with injected `now`,
    recency tie-break vs overlap dominance, multi-field/case-insensitive overlap,
    type/role/tags filters (incl. legacy alias), limit, empty/no-match, header-only
    no-crash, and inline-flow tag parsing — no live IO.

[#243]: https://github.com/BizEraERP/bst-sa/issues/243

## [0.35.1] — 2026-06-24

### Fixed

- **Token self-heal — a suspended/missed refresh cron no longer strands git/gh
  auth** ([#280]). The `*/30` role-token cron pauses during WSL/host suspend, so
  on resume the broker token (`keys/.gh-token`) is stale past its ~1h GitHub-App
  installation TTL until the next post-wake tick — any `git push` / `gh` call in
  that window fails (`Password authentication is not supported`). OS-1 (#232)
  killed the *manual hourly re-mint*; suspend reintroduced the same pain by a
  different mechanism.
  - `scripts/shim/broker-token` — the single resolver shared by the `gh` shim and
    the `git-credential-broker` helper — now **refreshes-if-stale on demand**:
    when the broker file is missing or older than `BST_GH_TOKEN_MAX_AGE` (default
    3000s ≈ 50min, under the 1h TTL), it re-mints **once** by invoking the
    existing `refresh-role-tokens.sh` wrapper before resolving. Because both git
    and gh route through this one chokepoint, auth is now resilient to **any**
    cron gap, not just suspend.
  - **Reuses** the cron's own mint path — no new infra, no shortened interval (a
    suspend pauses every tick regardless), no widened scope/TTL.
  - **Security invariants held:** the re-mint's output is discarded (no token ever
    printed/logged); the broker model and the fail-closed `exit 69` contract are
    unchanged (a failed re-mint falls through to emit a still-present token or
    fail closed — never worse than before); file perms stay 640; the re-mint runs
    with `BST_TOKEN_SELF_HEAL=0` as a recursion guard. Covered by mocked-mint
    tests in `tests/test_gh_shim.py` (stale/missing detection, refresh trigger,
    recursion guard, no-leak, graceful fallback) — no live network.

[#280]: https://github.com/BizEraERP/bst-sa/issues/280

## [0.35.0] — 2026-06-21

### Changed

- **`drive()` routing poll-wait — the self-driving loop now waits for a dispatched
  agent instead of false-stalling** ([#239]). A dispatched agent takes **minutes**
  to advance the GitHub state; the old routing stall-guard re-read immediately and,
  finding the state unchanged, **re-dispatched** the mission on every iteration —
  firing it ~3× in milliseconds and halting `stalled` before a real agent could
  finish. This was the last engineering gap between `drive()` "validated in dry-run"
  (OS-2 / #234) and self-routing a **live** cycle.
  - A routing need is now **dispatched exactly once**; while the state is unchanged
    the loop **poll-waits** (`sleep(routing_poll_interval)`, injected, capped at
    `max_routing_polls`) and re-reads **without re-dispatching** — the routing
    analogue of the existing `await_ci` poll. A dispatched action that never advances
    after `max_routing_polls` polls still HALTs `stalled` (the operator-push case).
  - **API:** `drive()`'s `stall_limit` kwarg is replaced by `routing_poll_interval`
    (default `30.0`) + `max_routing_polls` (default `20`), mirroring
    `ci_poll_interval` / `max_ci_polls`. `bst-maw-drive` uses the defaults
    (unchanged entrypoint). Pre-1.0, so this kwarg change ships at minor tier.
  - **Refactor:** the dispatch half of `run_once` is factored into
    `_dispatch_or_notice` so `drive()` decides once (via `next_action`) and never
    risks a second dispatch to a busy pane. `run_once`'s contract is unchanged.
  - **Human gates are untouched** — `await_approval` / `await_merge` remain the
    structurally un-bypassable gates; this only changes how the loop waits between
    them.

[#239]: https://github.com/BizEraERP/bst-sa/issues/239

## [0.34.0] — 2026-06-16

### Added

- **`bst-coffee breakeven`** ([#259]) — the buying-side ceiling: given a target margin +
  an ICO/market price + the cost params, print the **maximum farm-gate price** (USD/kg of
  the entry material, + LAK/kg when `--currency LAK`) at which the ICO-benchmark margin
  still meets the target, for the chosen `--delivery-mode`. Inverts `quote`/`--compare`
  (farm-gate → margin) into market-price → max-farm-gate. Reuse-first, no pricing-model
  change; opt-in subcommand (no existing behavior changes).
  - **New pure typed helper** `export_cost.max_farm_gate_for_margin(target_margin, price,
    p) -> float`. `delivered_cost_pure` is **affine** in the farm-gate, so this is an exact
    O(1) 2-point solve (`b = cost(0)`, `a = cost(1) − b`; `max_fg = (price·(1−target) − b)/a`)
    plus a **forward-check** (recompute the margin at the answer — correct-or-loud). Returns
    a **negative** value when infeasible (the caller decides UX); raises `ValueError` on a
    contract violation (`target ∉ [0,1)`, `price ≤ 0`, degenerate `a ≤ 0`, forward-check
    fail). The forward-check uses the **inline** margin formula (no `ico_pricing` import →
    no cross-module cycle). In the mypy scope.
  - **CLI:** `breakeven` shares `quote`'s cost/pricing flags + a **required**
    `--target-margin` (and `--ico-price` is **required** here); `--margin`/`--qty`/`--out`/
    `--compare` are dropped. Infeasible → a clear "even free coffee can't hit …" message
    (exit 1); bad `--target-margin` / degenerate / forward-check → `Error:` (exit 1);
    missing `--ico-price` → exit 2.
  - **Lean note:** the shared flags are defined via a new `_add_export_cost_flags` helper
    used by `breakeven` only — `quote`'s flags are interleaved with quote-only flags
    (`--farm-gate`/`--margin`/`--qty`/`--out`/`--compare`), so a single shared call would
    reorder `quote`'s `--help` (not behavior-preserving). This deliberate duplication
    carries a `bst-lean:` marker (ceiling 2 consumers; rollback = extract + reuse in both)
    — the **first** `bst-lean:` marker in the repo, which fires the Lean-Gate Phase-3
    debt-ledger trigger.

[#259]: https://github.com/bstBizEra/bst-sa/issues/259

## [0.33.0] — 2026-06-16

### Added

- **`bst-coffee quote --compare`** ([#257]) — print all three delivery modes (`exw` /
  `fob_laem_chabang` / `dap_bonded_binh_duong`) **side-by-side** for the same inputs, so a
  Lao exporter can quote different buyers on different Incoterms in one view. Reuse-first,
  no new engine math, no pricing-model change; `--compare` is opt-in (existing output
  unchanged).
  - **New pure typed helper** `export_cost.compare_delivery_modes(farm_gate_usd, p) ->
    dict[str, float]` — delivered (cost-plus) price per mode via
    `cost_breakdown(replace(p, delivery_mode=m))` over a new canonical
    `DELIVERY_MODE_ORDER` tuple (the unordered `DELIVERY_MODES` frozenset would mis-sort);
    a test guards `frozenset(DELIVERY_MODE_ORDER) == DELIVERY_MODES`. In the mypy scope.
  - **CLI:** `--compare` prints a Mode | USD/kg | USD/MT | USD/container table in canonical
    order (+ a per-mode total when a `--qty-*` is given). With `--ico-price`, a **per-mode
    margin %** column is added — the ICO price is mode-independent (same benchmark), the
    pure cost (`delivered_cost_pure`) varies by mode — and the highest-margin mode is
    marked `★`. The marker/notes are framed to **inform, not prescribe**: the best margin
    is structurally always EXW (least service), so the note says the right Incoterm is
    **buyer-driven**, not margin-driven; without `--ico-price` there is no "best" marker
    (a higher delivered price is a different service level, not "worse").
  - **Flag interactions:** `--compare` ignores `--delivery-mode` (with a one-line note);
    `--compare` + `--out` → `parser.error` (exit 2) — the single-row CSV combo is deferred,
    not silently dropped.

[#257]: https://github.com/bstBizEra/bst-sa/issues/257

## [0.32.4] — 2026-06-16

### Changed

- **rrr-backfill #2 — captured the v0.23→v0.32 arc in `memory.md`** ([#251], docs +
  index regen only; no code/behavior change, PATCH; mirrors #214). Appended ~16 rrr
  sections below #212 (5 substantive / 7 medium / 1 brief / 1 grouped / 2 cross-cutting
  meta), each with an ADR-0001 front-matter block; prose distilled from the actual
  PR/issue threads, every `version` verified against the CHANGELOG. The two genuine
  `supersedes` edges are recorded (rrr-228-export-pivot ↔ rrr-220-itemized-landed-cost
  bidirectional; rrr-232-os1-auto-token-cron → rrr-185-p3-token-shim one-way, #185
  untouched). **Additive only** (`memory.md` diff: 406 inserts, 0 deletions);
  `memory/INDEX.md` regenerated (the new rows carry real `type`/`description`;
  `test_index_is_fresh` green). The #217 advisory's "missing" list is materially cleared.

[#251]: https://github.com/BizEraERP/bst-sa/issues/251

## [0.32.3] — 2026-06-15

### Added

- **`docs/USAGE.md` — end-user guide for `bst-coffee`** ([#249], docs only; no code or
  behavior change). An 8-section reference: install (`gh release download` → `uvx`, with
  the private-repo auth note), the cost-build-up + ICO-pricing mental model, the full
  `bst-coffee quote` flag reference (verified against `--help`), the three delivery modes
  (EXW / FOB Laem Chabang / DAP-bonded LDC Binh Duong), the `bst-coffee.toml` config +
  precedence, a **worked margin example** with real CLI output (parchment Arabica, ICO 'C'
  ≈ 254 USc/lb at −30%, DAP-bonded vs FOB, export-tax 0% vs 10% → a per-kg + per-container
  margin table), and the ⚠ confirm-with-operator inputs. Every command/number was produced
  by running the real CLI. `README.md` gains a short "Using the coffee tool" pointer.

[#249]: https://github.com/BizEraERP/bst-sa/issues/249

## [0.32.2] — 2026-06-15

### Changed

- **`ruff format` reflow + CI format gate** ([#246], Phase 2 of 2 — the mechanical
  fast-follow to Phase 1's lint+mypy gate; tooling/CI only, no behavior change, PATCH).
  - Ran `ruff format src tests scripts` — **58 files reformatted** (30 already clean) to
    the line-length-88 style.
  - Added **`ruff format --check src tests scripts`** to the CI `quality` job (now
    lint + format-check + mypy), so formatting is enforced on every PR.
  - **Note on E501:** the Phase-2 plan assumed `ruff format` would resolve the E501
    line-length lint, letting the temporary ignore be dropped. In practice `ruff format`
    is the line-length authority for **code** but deliberately does **not** reflow the
    contents of strings / docstrings / comments — dropping the ignore surfaced ~156
    string/docstring lines the formatter cannot fix. Per ruff's own guidance for
    formatter-managed projects, **E501 stays ignored** (the `ruff format --check` gate is
    the real, enforced line-length check for code); see the `[tool.ruff.lint]` comment.

[#246]: https://github.com/BizEraERP/bst-sa/issues/246

## [0.32.1] — 2026-06-15

### Added

- **CI static-analysis gate — `ruff` lint + `mypy`** ([#246], Phase 1 of 2; tooling/CI,
  no library API or runtime-behavior change). CI previously ran only `pytest`; the
  `py.typed` claim (#158) was unenforced. A new `quality` CI job (parallel to `pytest`)
  now runs `ruff check` + `mypy` on every PR.
  - **ruff** (dev dep) — `[tool.ruff] line-length = 88`, `[tool.ruff.lint] select = E,F,I,UP,B`.
    Fixed the **71 real lint issues** (59 auto via `ruff check --fix` — import sort/removal,
    `UP` modernizations; **12 manual** — `F841`×5 unused vars, `B017`×2 blind-except,
    `B905`×2 `zip(strict=)`, `E731`×2 lambda→def, `E402`×1 import order). The intentional
    scope-guard dup-sets (`B033`, 312) are per-file-ignored on the guard tests (rule stays
    live elsewhere); **`E501` (347) is temporarily ignored** — Phase 2 runs `ruff format`
    then drops it.
  - **mypy** (dev dep) — `[tool.mypy]` scoped to the typed **pure cores** (export_cost,
    ico_pricing, ico_normalizer, fx_cache, coffee_cost, selling_price, config, cost_report,
    exchange_rate, maw/{controller,mission,templates,mailbox}); moderate strictness
    (`disallow_untyped_defs`, `warn_unused_ignores`, `no_implicit_optional`;
    `ignore_missing_imports`; **not `--strict`**). Fixed the 5 errors the fresh modules
    surfaced (`fx_cache._is_number` → `TypeGuard[float]`; `config` overlay `dict[str, Any]`
    for the `replace` plugin) — the `py.typed` claim is now **enforced** for this scope.
  - **Phase 2** (fast-follow): the repo-wide `ruff format` reflow + drop the E501 ignore +
    add `ruff format --check` to the `quality` job.

[#246]: https://github.com/BizEraERP/bst-sa/issues/246

## [0.32.0] — 2026-06-15

### Added

- **ICO-benchmark pricing — COST vs PRICE vs MARGIN** ([#244], a validation finding: the
  export selling price is **ICO-benchmark-anchored, not cost-plus**). A new pure pricing
  module + an **additive** quote block; the existing cost-plus `margin` path is untouched
  (back-compat — output byte-identical without `--ico-price`).
  - **New `src/bst_coffee/ico_pricing.py`** (pure, no IO): `ico_to_usd_per_kg(value, unit)`
    (`usc_lb` → reuses `ico_normalizer.cents_per_lb_to_usd_per_kg` for Arabica ICE 'C';
    `usd_mt` → ÷1000 for Robusta London); `realized_price(ico, differential)` =
    `ico × (1 + differential)` (default `DEFAULT_ICO_DIFFERENTIAL = -0.30` → ×0.70, the
    Lao-origin discount); `margin_of(price, cost)` → `(per_kg, pct)`, returning a
    **negative margin honestly** when cost > price (no clamp; `price ≤ 0` → pct 0.0).
  - **`export_cost.delivered_cost_pure(farm_gate, p)`** — the pure delivered COST for
    `p.delivery_mode` (the build-up at `margin = 0`, `export_levy` kept), independent of
    `p.margin`; reuses `cost_breakdown` via `replace(p, margin=0.0)`.
  - **CLI:** `bst-coffee quote --ico-price <value>` (+ `--ico-unit {auto,usc_lb,usd_mt}`,
    auto-inferred from `--type`; `--ico-differential`, default −0.30) prints an additive
    **COST / ICO ref / PRICE (ICO+diff) / MARGIN** block for the chosen delivery mode, with
    a "⚠ confirm your buyer's differential" stderr warning; the `--out` CSV gains the ICO
    columns (only when `--ico-price` is set).
  - **Config:** `[export].ico_differential` (flag > config > −0.30); `ico_price` stays
    flag-only (a per-run market input). A **live ICO feed is deferred** — input the
    benchmark for now. `docs/research/coffee-export-cost-model.md` gains a concrete
    ICO-pricing section. MINOR — fully back-compat; pure-core unit-tested.

[#244]: https://github.com/BizEraERP/bst-sa/issues/244

## [0.31.1] — 2026-06-15

### Changed

- **Tie-off hardening / hygiene** (operator-directed finishing work, docs + ignore only):
  - `.gitignore`: re-added the per-role App-ID wildcard `keys/bst-sa-*.app-id` (dropped
    during a checkout sync). App-IDs aren't secret but should stay untracked.
  - **New `knowledge/playbooks/operator-privileged-push.md` (OS-4)** — formalizes the #224
    pattern: when a least-privilege role bot (e.g. `bst-sa-engin`: issues/PR/contents only)
    must push a file it lacks permission for — notably `.github/workflows/*`, which needs
    the App `workflows:write` permission — the **operator** pushes the bot's already-built,
    green commit via the broker token (`bst-sa-agent`, App 4028945, which holds
    `workflows:write` + `contents:write`). Documents the why (least-privilege bots
    intentionally can't touch CI), the procedure (broker-token credential-helper push), and
    the governance point: the **merge gate**, not push rights, is the control, so this does
    not weaken the model (model B — the coach is the `BizEraERP` delegate).

## [0.31.0] — 2026-06-15

### Added

- **DAP-bonded delivery mode (LDC Binh Duong) — the 3rd delivery term** ([#229], the
  last export-product piece). A `delivery_mode` dimension on the #228 engine, mirroring
  `_stages_for` with an `_addons_for(delivery_mode)` applicability map — the mode selects
  which post-EXW add-ons apply, reusing every existing line item (no duplication):
  - `exw` (factory gate, no add-ons) · `fob_laem_chabang` (**default**, the #228 stack) ·
    `dap_bonded_binh_duong` (inland + clearance + docs + border + transit-to-Binh-Duong +
    `bonded_delivery`, **no port THC / vessel / ocean** — delivered to LDC's customs-bonded
    warehouse, duty/VAT suspended at bond).
  - `ExportParams` gains `delivery_mode` + `bonded_delivery_usd` (both defaulted →
    back-compat); `cost_breakdown` is mode-aware and adds `bonded_delivery`,
    `delivered_before_levy`, `delivered`, `delivery_mode` keys. **`fob_before_levy` / `fob`
    are kept as back-compat aliases** of `delivered_before_levy` / `delivered`, so #228/#240
    readers, the `quote --out` CSV, and `fob_cost` stay green; the default-mode breakdown is
    byte-identical to pre-change. New `delivered_cost()` is the mode-agnostic accessor;
    `default_export_params(entry, type, delivery_mode=...)` seeds the per-route `transit`
    (Laem Chabang vs Binh Duong) + `bonded_delivery` defaults.
  - **CLI:** `bst-coffee quote --delivery-mode {exw,fob_laem_chabang,dap_bonded_binh_duong}`
    (default `fob_laem_chabang`) + `--bonded-delivery`; the delivered line is labeled per
    mode (`exw` prints no second line). The default mode reproduces the #228 `EXW:`/`FOB:`
    output exactly; the `--out` CSV gains the new columns (additive).
  - **Config:** `[export].delivery_mode` (validated) + `[export].bonded_delivery`;
    `resolve_export_params` resolves `delivery_mode` **first** (flag > config > default), as
    `coffee_type` is, since the per-route transit default depends on it.
  - `DEFAULT_TRANSIT_BINH_DUONG_USD` / `DEFAULT_BONDED_DELIVERY_USD` are labeled estimates
    (overridable, "⚠ confirm freight quote" posture); `docs/research/coffee-export-cost-model.md`
    gains a "DAP bonded — LDC Binh Duong" section (route, duty-suspended-at-bond procedure,
    Form D / ATIGA doc set). Pure-core unit-tested (per-mode add-on set, thc-excluded, exact
    prices 12.00/12.50/10.00, validation, config precedence). MINOR — fully back-compat.

[#229]: https://github.com/BizEraERP/bst-sa/issues/229

## [0.30.0] — 2026-06-15

### Added

- **`bst-coffee quote --out <path.csv>`** ([#235], #228 P2 — per-line-item export
  transparency; also the OS-2 `drive()` pilot target). With `--out`, the quote also
  writes the **full itemized `cost_breakdown`** as a one-row CSV: the context inputs
  (`entry`, `coffee_type`, `farm_gate`, `currency`, `fx_rate_used`, and `qty` when a
  `--qty-*` is given) followed by every line item in model order (`raw`, `wet`,
  `hulling`, `grading`, `processing_total`, `pre_reject`, `reject_adjusted`,
  `packaging`, `warehousing`, `exw_cost_base`, `exw`, `inland`, `clearance`, `docs`,
  `border`, `transit`, `thc`, `fob_before_levy`, `export_levy`, `fob`). Presentation
  only — it **reuses** the pure `export_cost.cost_breakdown` (#228) and
  `csv_io.write_price_rows` (header derived from the row's key order) with no change to
  either model. Without `--out`, the stdout EXW/FOB output is unchanged; both coexist.

[#235]: https://github.com/BizEraERP/bst-sa/issues/235

## [0.29.1] — 2026-06-15

### Changed

- **Configurable tmux window in `bst-maw-drive`** ([#237], OS-2 Phase B enabler — the
  #235 live dry-run validated read+route+stall-guard against real GitHub, but the CLI
  hardcoded `TmuxDispatcher(window="brain")` while the real team runs in `ai-bst-sa:0`,
  so the pilot couldn't dispatch). `drive_cli.main()` now constructs the default
  dispatcher as `TmuxDispatcher(window=os.environ.get("BST_TMUX_WINDOW", "brain"))` —
  `BST_TMUX_WINDOW=ai-bst-sa:0 bst-maw-drive <issue>` targets the live panes; the
  default stays `brain` and the injected-dispatcher path is unchanged. Covered by
  three `tests/test_drive_cli.py` cases (env set → that window; unset → `brain`;
  injected dispatcher → `TmuxDispatcher` never constructed), all mock-only.

[#237]: https://github.com/BizEraERP/bst-sa/issues/237

## [0.29.0] — 2026-06-15

### Added

- **Self-driving orchestrator hardening + `bst-maw-drive`** ([#234], OS-2 Phase A of
  #230 — graduates the loop from a hand-ticked `drive()` heredoc to a single resilient
  kick that survives a flaky network and refuses to spin forever). Governance **model
  B**: the coach is the legitimate `BizEraERP` delegate, so **no credential separation
  and no "refuse if login==BizEraERP" pre-flight** (model-A only — deliberately dropped);
  the +1 / merge quality gate is unchanged (`build_state` untouched).
  - `drive()` now returns a **`DriveResult(actions, halt, pr)`** NamedTuple. The `halt`
    reason is structured (`await_approval` / `await_merge` / `done` / `network` /
    `stalled` / `halted` / `exhausted`); `actions` is the prior return value (the trace).
  - **Bounded network retry** (`_with_retry`, injected `sleep`): `GitHubReader.fetch`
    retries **only** on network-shaped `gh` failures (`could not resolve host` /
    `connection timed out` / `temporary failure in name resolution`) with capped
    exponential backoff (1s, 2s, 4s); **404 / auth / parse are FATAL** (no retry,
    propagate). The `tmux` dispatch path gets a lighter 2-attempt retry.
  - **Fail-safe network halt**: an exhausted `fetch` takes no dispatch / no partial
    action — `drive()` returns the `network` halt, so re-running is always safe.
  - **Bounded CI poll + stall guard**: `await_ci` sleeps an injected interval between
    re-fetches and is capped (`max_ci_polls`) — never a tight `gh` loop; a routing
    action that repeats with no state advance `stall_limit` (K=3) times halts `stalled`
    (the operator-push case) instead of dispatching the same mission forever.
  - **`bst-maw-drive <issue>`** console script (`bst_coffee.maw.drive_cli:main`, model
    B, no operator-identity pre-flight): drives one issue to its next gate, prints ONE
    structured halt line, and exits `0` on a clean human gate / terminal
    (`await_approval` / `await_merge` / `done`) or non-zero when a human must act before
    the next kick (`network` re-run; `stalled` operator-push).
  - `tests/test_drive_cli.py` (halt-line + exit-code mapping, injected `drive_fn`) and
    new OS-2 cases in `tests/test_maw_orchestrator.py` (`_with_retry` transient→retry→
    succeed / persistent→raise / fatal→no-retry, `_is_transient_network_error`
    classification, the `await_ci` bounded poll, the stall guard, the network fail-safe
    halt) — all mock-only, no live `gh` / `tmux` / wall-clock. The
    `self-driving-loop-operations.md` playbook gains a §8 model-B operating protocol.

[#234]: https://github.com/BizEraERP/bst-sa/issues/234

## [0.28.1] — 2026-06-15

### Added

- **Auto-refresh per-role + broker tokens via cron** ([#232], OS-1 of #230 — ends the
  manual hourly re-mints; the lead re-minted by hand ~10×/session and an overnight
  expiry hung REV mid-review). Operator **shell tooling** only — no new `bst_coffee`
  API (patch tier, #185 parity). Reuses the existing mint scripts (`keys/role-token.sh`
  self-writes each role file; `keys/agent-token.sh` emits the broker token on stdout);
  the working #185 `install-token-cron.sh` and the shim are untouched.
  - `scripts/refresh-role-tokens.sh` — one cron-safe retained wrapper re-minting **all
    three per-role bot tokens + the broker** in a single pass (so it **supersedes** the
    #185 broker-only cron). `set -u` (not `-e`) → attempts all four, exits non-zero only
    on a real mint failure; `set +x` and no token echo → **silent on success**, tokens
    transit stdout→dest-file only; per-token status to a rotating `/tmp` log (NEVER a
    token, never inside `keys/`). The role list / mint commands / keys dir / log path
    are env-overridable (`BST_ROLES` / `BST_ROLE_TOKEN_CMD` / `BST_BROKER_MINT_CMD` /
    `BST_KEYS_DIR` / `BST_ROLE_TOKEN_LOG`), the seam that makes it testable.
  - `scripts/install-role-token-cron.sh` — a sibling print-only installer mirroring
    #185 (never mutates the crontab, marker-idempotent, exits 0) for the `*/30` line,
    noting that the operator should remove the old #185 broker crontab line.
  - `scripts/refresh-role-tokens.meta.yaml` (Rule-13 sidecar,
    `utility_classification: monitoring`), a 6-assertion mocked-mint subprocess test
    (`tests/test_refresh_role_tokens.py` — role iteration / args / exit codes /
    partial-failure resilience / no-token-in-log / no-token-on-stdout, no network), and a
    `fenced-pane-operations.md` note. Tokens stay 640 vily:bst-agent; `.gh-token-*` is
    already gitignored — no secrets in the diff.

[#232]: https://github.com/BizEraERP/bst-sa/issues/232

## [0.28.0] — 2026-06-14

### Added

- **Export cost build-up model + `bst-coffee quote` (EXW/FOB)** ([#228] P1 — the
  flagship pivot to the product's real direction: the operator is an **exporter**, so
  this models **farm-gate (LAK) → processing → EXW → FOB Laem Chabang (USD)**, replacing
  the #220 *import* landed-cost direction). The #220 import model + `report` are **kept
  as legacy** (zero back-compat impact; `report`'s help now flags it and points at
  `quote`). Reuses the #226 FX cache, #222 config, #218 margin formula, `__version__`.
  - **Pure engine** `bst_coffee.export_cost` (mirror of #220, no IO/FX/clock): a frozen
    `ExportParams` rate/params dataclass (validated in `__post_init__`) + `cost_breakdown`
    (the single source of stack math, returning **every** line item incl. both
    `exw_cost_base` (pure cost) and `exw` (gate price) plus `fob_before_levy`/`fob`) +
    thin `exw_cost`/`fob_cost`. One canonical `conversion_ratio` (purchased kg per 1 kg
    green) with a `DEFAULT_CONVERSION[(entry, type)]` table (cherry 5.5/5.0, natural 2.0,
    parchment 1.25 = 1/0.80 ICO factor, green 1.0) and a `_stages_for` applicability map
    (cherry adds wet; green = grading only). The pinned stack: raw → +applicable
    processing → ÷(1−reject) → +packaging/warehousing → ÷(1−margin) = **EXW** → +inland/
    clearance/docs/border/transit/thc → +export_levy = **FOB** (the exact 10.00/15.00
    pre-flight case locks the order). `default_export_params(entry, type)` factory;
    `CONTAINER_KG = 19_200`.
  - **CLI:** new additive `bst-coffee quote` subcommand (scalar inputs → EXW + FOB to
    stdout in USD/kg, USD/MT, per-container, + total for `--qty-mt`/`--qty-kg`).
    `--entry`/`--type`/`--farm-gate` required; `--currency LAK` (default) converts via
    the FX cache and **prints the rate used**; full flag set for every rate, precedence
    **flag > config > entry×type default**.
  - **⚠ Export levy:** `export_levy_pct` defaults to **0** (green-coffee export may be 0%
    zero-rated OR ~10% unfinished-goods VAT — ~$0.40/kg at $4/kg); `quote` prints a
    prominent "confirm with Lao Customs" stderr warning whenever the levy is 0. The model
    does **not** bake 10%. Farm-gate price is a required user input.
  - **Config:** `[processing]` (wet/hulling/grading/packaging/warehousing) and `[export]`
    (conversion_ratio/reject_pct/margin/export_levy_pct + FOB add-ons) tables in
    `parse_config` (unknown keys rejected) + a pure `resolve_export_params`.
  - **`docs/research/coffee-export-cost-model.md`** — the documented basis for every
    default (4 entry points + conversion derivations, reject divide, EXW/FOB build-up,
    the two high-impact unknowns, reference ranges, sources). Minor (additive module +
    subcommand + config; import path retained).

[#228]: https://github.com/BizEraERP/bst-sa/issues/228

## [0.27.0] — 2026-06-14

### Added

- **FX rate cache with TTL + last-good fallback** ([#226], Tier-1 infra 3/3 —
  completes Tier-1). Hardens the brittle BCEL scrape: a successful fetch is cached
  (rate + epoch timestamp) at `$XDG_CACHE_HOME/bst-coffee/usd_lak_rate.json`
  (machine-local, distinct from the per-project #222 config), so within the TTL the
  cached rate is served **without re-scraping**, and on a fetch failure the
  **last-good cached rate** is used before falling back to `LAST_KNOWN_RATE`.
  Reuse-only: `exchange_rate.py` (read-only `LAST_KNOWN_RATE` import), `bcel_fetcher`,
  `coffee_cost`, `selling_price`, `csv_io` are untouched.
  - **Pure decision core** `bst_coffee.fx_cache` (clock injected, no `time.time()`):
    `cache_status(entry, now, ttl)` → `fresh`/`stale`/`miss` (miss on `None` or
    malformed; fresh inclusive at the boundary) and `choose_rate(status, entry,
    fetch_result, last_known)` → `(rate, should_persist)` for the whole chain
    (`fetch_result` `None`/`<=0` = failure). The shell adds `read_cache` (any error →
    `None`, fail-safe), `write_cache` (atomic tmp + `os.replace`, **best-effort —
    a broken cache never breaks a report**), and `resolve_rate` (reads, classifies,
    short-circuits a fresh cache without fetching, else fetches + persists). TTL
    default `DEFAULT_TTL_SECONDS = 21600` (6h).
  - **CLI:** new `--refresh-rate` (force a scrape, ignore TTL) in the mutually-
    exclusive rate group. **`--live-rate` is now cache-aware** — it may serve a fresh
    cached rate instead of always scraping (the hardening); `--refresh-rate` is the
    always-scrape escape hatch. `--rate X` still bypasses cache + fetch; **the
    flagless default is byte-identical** (`LAST_KNOWN_RATE`, no network, no cache read).
  - **Config:** `parse_config` now recognizes an `[fx]` table (only `ttl_seconds`, a
    positive number; unknown `[fx]` keys rejected with the same discipline) and
    `ConfigValues` gains `fx_ttl_seconds`; the CLI resolves
    `cfg.fx_ttl_seconds or DEFAULT_TTL_SECONDS`. This validates #222's forward-compat
    ("ignore unknown top-level tables" → now recognize `[fx]`).
  - All cache-touching tests inject a tmp cache path / tmp `$XDG_CACHE_HOME` and an
    explicit `now` (no real `~/.cache`, no real sleep); existing `--live-rate` tests
    run with an empty tmp cache so they still fetch. README documents the cache
    location, the 6h TTL, `[fx].ttl_seconds`, and the flag semantics. Minor bump.

[#226]: https://github.com/BizEraERP/bst-sa/issues/226

## [0.26.0] — 2026-06-14

### Added

- **Private GitHub Release workflow on a version tag** ([#224], Tier-1 infra 2/3).
  Pushing a SemVer tag `vX.Y.Z` (or `workflow_dispatch`) builds the wheel + sdist
  (`uv build`) and publishes them to a **private** GitHub Release. **Safety: no
  PyPI, no external registry, no third-party publish action, no `secrets.*`** — only
  `gh release create` with the built-in `GITHUB_TOKEN` and minimal
  `permissions: contents: write`. The repo is private → the Release inherits private
  visibility. **Merging to `main` does not release; only a `vX.Y.Z` tag does.**
  - New pure module `bst_coffee.release`: `tag_matches_version(tag, version)` (strips
    at most one leading `v`, exact compare — `v0.2.0` ≠ `0.20.0`) and
    `changelog_section(text, version)` (extracts the `## [version]` block incl. its
    `[#NNN]:` refs, anchored on the exact bracketed token so `0.2` never matches
    inside `0.25.0`; `ValueError` if absent — a notes-less release is a defect). A
    thin CLI seam (`python -m bst_coffee.release --check-tag <tag>` / `--notes
    <version>`) is the exact code path the workflow runs, so the unit tests cover it.
  - The workflow mirrors `ci.yml` setup (`actions/checkout@v4`, `astral-sh/setup-uv@v5`,
    Python 3.12, `uv sync`), runs the test gate, fails fast on a tag↔`__version__`
    mismatch (reusing `bst_coffee.__version__` from #188), then builds + publishes
    with CHANGELOG-extracted notes.
  - README documents the private-repo install: lead with the authenticated
    `gh release download -R BizEraERP/bst-sa` path, then the direct-URL `uvx`/`pip`
    form with its auth caveat. Minor bump (new module + capability; no runtime
    behavior change).

[#224]: https://github.com/BizEraERP/bst-sa/issues/224

## [0.25.0] — 2026-06-14

### Added

- **TOML rates config for `bst-coffee report`** ([#222], Tier-1 infra 1/3 — persist
  the #220 landed-cost rates / margin / coffee-type so they need not be re-typed
  every run). Format is **`tomllib`** (stdlib, no new dependency; `requires-python`
  already `>= 3.12`). Reuse-only: `coffee_cost`, `selling_price`, `csv_io`,
  `cost_report` untouched.
  - **Pure core** `bst_coffee.config` (no IO): `parse_config(raw) -> ConfigValues`
    normalizes + validates a raw TOML dict — rejects an unknown key in `[landed]`
    or `[report]` (a typo'd override → a silently-wrong report) but **ignores**
    unknown top-level tables (forward-compat for a future `[fx]`/`[release]`);
    coerces `int → float` and rejects `bool`/`str` numerics; validates
    `coffee_type ∈ {green, roasted}`. `resolve_settings(cfg, *, …cli…)` applies the
    strict **flag > config > #220-default** precedence per setting (coffee_type
    resolved first — it selects the duty default), reusing `LandedRates` /
    `default_landed_rates` so rate validation is delegated to `__post_init__` and
    margin-range to `suggest_retail_price` (no duplication). CLI values are explicit
    params, so the core is argparse-free + testable.
  - **CLI:** new `--config PATH`; if omitted, auto-discover `./bst-coffee.toml`
    (CWD-only) — else the built-in defaults. A missing explicit `--config` → usage
    error (exit 2); malformed TOML or an unknown config key → `Error:` / exit 1.
    `--margin` / `--coffee-type` now default to `None` (internal only — the resolver
    restores `DEFAULT_MARGIN` / `"green"` when unset, so #218/#220 behavior is
    byte-identical). The file read (`open(rb)` + `tomllib.load`) is the only IO seam.
  - Ships a non-discovered example at `docs/bst-coffee.example.toml` (copy to
    `./bst-coffee.toml`); a live `./bst-coffee.toml` is **git-ignored** and never
    committed. Every `report` CLI test runs in a tmp cwd so an ambient config can't
    leak into the suite. Minor bump (new back-compat capability).

[#222]: https://github.com/BizEraERP/bst-sa/issues/222

## [0.24.0] — 2026-06-14

### Added

- **Itemized, configurable landed-cost model** ([#220], the flagship product
  feature — replaces the placeholder flat `LANDED_MULTIPLIER = 1.15`). The real
  Lao-import cost stack: **FOB → +freight → +insurance = CIF → +customs duty → +VAT
  → +handling = landed (USD/kg) → × FX → LAK**, every rate configurable with
  documented (founder-confirmed, estimate) defaults. Reuse-only: `ico_normalizer`,
  `exchange_rate`, `selling_price`, `csv_io` are untouched.
  - **Pure core** in `coffee_cost`: a frozen `LandedRates` dataclass (7 fields, each
    default `0.0`; dual-nature freight/handling carry both a flat `_usd` and a
    fractional `_pct` that **sum** — a superset model, no mode flag) validated once
    in `__post_init__` (every field ≥ 0, every `_pct` in `[0, 1)`); `landed_cost_usd(fob, rates)`
    computing the pinned stack (VAT compounds on **duty-paid**, not CIF); and
    `landed_breakdown(fob, rates) -> dict` exposing every stage (`fob`/`freight`/
    `insurance`/`cif`/`duty`/`duty_paid`/`vat`/`handling`/`landed`) for transparency
    (it does **not** change the CSV).
  - **Back-compat (kept MINOR):** `calculate_lak_cost(price, rate, rates=None)`
    reproduces the legacy `× LANDED_MULTIPLIER` **byte-identically** (ISSUE-001 +
    `build_cost_report` unit tests unchanged); a `LandedRates` switches to the
    itemized path. `build_cost_report` gains an optional `rates` param threaded
    straight through.
  - **green + roasted:** `DEFAULT_DUTY_BY_TYPE = {"green": 0.05, "roasted": 0.20}`
    (roasted is a labeled estimate); a `default_landed_rates(coffee_type)` helper
    builds the confirmed defaults (VAT 0.10, freight $0.30/kg, insurance 0.01,
    handling $0.10/kg — type-independent). The pure formula stays type-agnostic.
  - **CLI `report`** gains `--coffee-type {green,roasted}` (default green) and five
    rate overrides `--freight` / `--insurance-pct` / `--duty-pct` / `--vat-pct` /
    `--handling`. A bad-but-float rate → the `LandedRates` `ValueError` → the
    existing `Error:` / exit 1 path; a non-float → argparse exit 2.
  - **Default behavior flip:** flagless `bst-coffee report` now computes the
    **itemized landed cost** for the chosen `--coffee-type` (green default),
    overridable per flag (`--duty-pct` overrides the type duty) — the real model is
    the product default, not the 1.15 placeholder. **The legacy `× LANDED_MULTIPLIER`
    remains the *library* default for `rates=None`.** The itemized landed cost stays
    the single `lak_cost` column (breakdown columns deferred; `csv_io` untouched).

[#220]: https://github.com/BizEraERP/bst-sa/issues/220

## [0.23.0] — 2026-06-14

### Added

- **Suggested retail price (`--margin`) in `bst-coffee report`** ([#218], the first
  real product feature through the loop). The report now tells the full story —
  **ICO price (USD) → LAK landed cost → suggested retail price** at a configurable
  gross margin — by **reusing** the existing `selling_price.suggest_retail_price`
  (no re-implementation; `selling_price.py`, `csv_io.py`, and the landed-cost path
  are untouched).
  - `cost_report.build_cost_report` gains `margin: float = DEFAULT_MARGIN` and
    appends a `suggested_retail_lak` column per row (`{**row, "lak_cost": …,
    "suggested_retail_lak": suggest_retail_price(lak_cost, margin)}`). Input rows
    are still not mutated, empty input → empty list, and the row-index error
    convention for missing/non-numeric `price_usd` is unchanged. An **up-front
    guard** (`suggest_retail_price(0.0, margin)`) validates the margin once via the
    canonical `[0,1)` bounds before the row loop — delegating to the authoritative
    contract (no parallel bounds check) and making rejection deterministic
    regardless of row count (empty-input + bad-margin errors instead of silently
    writing an empty file).
  - `bst-coffee report` gains an optional `--margin` flag (a gross-margin fraction
    in `[0,1)`, default `selling_price.DEFAULT_MARGIN` = 0.30, single-sourced). A
    bad-but-float margin (`-0.5`/`1.5`) → the delegated `ValueError` → the existing
    `Error:` / exit 1 path (no new error code); a non-float (`abc`) → argparse exit
    2. The new `suggested_retail_lak` column flows to the output CSV via the
    unchanged `write_price_rows` (appended last, after `lak_cost`).
  - Minor bump (new back-compat CLI flag + additive output column; existing columns
    unchanged, default reproduces prior pricing). The itemized landed-cost model
    (replacing the flat `LANDED_MULTIPLIER`) remains a separate flagship issue.

[#218]: https://github.com/BizEraERP/bst-sa/issues/218

## [0.22.5] — 2026-06-14

### Added

- **rrr-coverage advisory on the P4 status board** ([#216]). A non-blocking
  advisory surfacing the rrr-discipline gap #214 exposed (7 milestones shipped
  without rrr sections, invisible until the index work). The fix for an
  *invisibility* problem is *visibility*, not a gate — so this never fails CI, never
  blocks a merge, never routes, and makes **no** "deserves an rrr" judgment (it hands
  triage to the human). ENFORCE stays excluded (the #205 "structural, not
  honor-system" lesson is about **authority**, a binary unambiguous predicate — it
  does not transfer to fuzzy doc hygiene); no allowlist (that re-introduces the fuzzy
  judgment).
  - Two pure functions in `bst_coffee.maw.status`: `rrr_coverage(closed_issues,
    memory_md)` returns the subset of closed issues with **no rrr section header** in
    `memory.md` — header-anchored (`^## #NNN`, number-boundary-safe so `#205` ≠
    `#2050`, tolerating the `## #NNN / PR #MMM — …` form), never matching prose
    mentions; and `render_rrr_advisory(missing)` renders one line (empty list → `""`,
    no noise). Both deterministic, no IO. `render_board` gains an optional
    keyword-only `rrr_advisory` appended below the legend when non-empty (default
    `""` → a clean board is byte-identical).
  - The impure seam stays in the thin shell: `orchestrator.list_closed_issues(limit=30)`
    reads a **bounded** window via `gh issue list --state closed --limit N` (never all
    history); `status.main` gains a `--limit` knob, reads `memory.md`, and prints the
    advisory after the board. Patch tier; no DB/vector, no CI gate, no new runtime
    path. Still OS-hardening (not Phase-2).

[#216]: https://github.com/BizEraERP/bst-sa/issues/216

## [0.22.4] — 2026-06-14

### Added

- **Wrote the 7 missing recent rrr sections + backfilled the #137 capstone** ([#214],
  closing the rrr-discipline gap surfaced during #212). Seven recent milestones had
  shipped without rrr sections in `memory.md`, so `memory/INDEX.md` couldn't surface
  them. Added them **natively** with ADR-0001 bare-`---` front-matter — appended below
  the #137 capstone in merge order (#192 → #188 → #195 → #205 → #208 → #210 → #212),
  each with prose distilled from the actual PR/issue thread (substantive for
  #192/#195/#205, brief for #188, medium for the rest), exact `version` read from the
  CHANGELOG, and `supersedes`/`superseded_by: null` (these are new milestone entries,
  not replacements). `#195` is typed `evidence` (a discovered host-`gh` limitation);
  the rest `decision`.
  - **Backfilled the existing #137 capstone** section with ADR-0001 front-matter too
    (additive — bare `---` block as the first non-blank line under its header, prose
    byte-untouched), giving **contiguous front-matter coverage from #144 through #212**.
  - `git diff` on `memory.md` is **200 insertions, 0 deletions** to existing prose
    (7 appends + 1 insert-above-prose). `memory/INDEX.md` regenerated; all 8 affected
    rows (7 new + #137) now show real `type`/`description`/`source_refs` instead of
    header-derived `—`. Docs + index regen only — no runtime/DB/vector. Still Phase 1.

[#214]: https://github.com/BizEraERP/bst-sa/issues/214

## [0.22.3] — 2026-06-14

### Added

- **Memory foundation completed** ([#212], Phase 1 tasks 3+4 of #207, closing the
  memory foundation begun in ADR-0001 #208 and the bounded-cost index #210).
  - **Backfilled the newest 8 rrr sections** of `memory.md` (#144, #166, #169, #172,
    #175, #177, #182, #185) with ADR-0001 YAML front-matter — **additive only**, every
    existing sentence byte-identical (a `git diff` shows inserted lines, zero prose
    edits/deletions). This honors extend-only (Rule 5): enrichment over unchanged
    meaning, pre-sanctioned by ADR-0001/#207. Forward-only — the older ~40 entries
    stay header-only. `memory/INDEX.md` regenerated; the backfilled rows now carry
    real `type` (`decision`) / `description` / `source_refs` instead of header-derived
    `—`. The `#175 supersedes #172` lifecycle edge is recorded
    (`supersedes` / `superseded_by`).
  - **New playbook `knowledge/playbooks/memory-architecture.md`** — the #207
    Lifecycle-Aware decision (foundation-now, triggers-gated), the 4 principles and
    where BST-SA is strong (versioned / provenance) vs weak (bounded-cost /
    multi-hop), the Phase-1 artifacts, **the regenerate discipline** (every
    `memory.md` append must run `uv run python scripts/gen-memory-index.py` or
    `test_index_is_fresh` goes red) with an "add a new rrr" mini-recipe, and the
    Phase-2 / Option-A split triggers.
  - Docs + additive metadata + index regen only — no DB/vector/graph, no runtime
    path change. Still Phase 1.

[#212]: https://github.com/BizEraERP/bst-sa/issues/212

## [0.22.2] — 2026-06-14

### Added

- **Bounded-cost memory index** ([#210], Phase 1 task 2 of #207, Option B —
  index-first). `memory.md` stays the canonical, byte-stable source of truth; a new
  retained utility `scripts/gen-memory-index.py` generates `memory/INDEX.md` — a
  compact, regenerable *view* (name · type · one-line desc · source_refs · link)
  so an agent reads the index then jumps to the one section it needs instead of
  loading the whole ~745-line archive. The index is never a 2nd source of truth:
  if stale/deleted, re-run the script; git + `memory.md` remain canonical.
  - **Pure core** (`render_index` / `derive_row` / `sections_from_markdown` +
    helpers): deterministic, idempotent, no IO/network/clock — only `main()` does
    file IO. Per section it prefers ADR-0001 front-matter when present, else derives
    `name`/`type`/`description`/`source_refs` from the header (GitHub-accurate
    anchors), so it indexes today's header-only entries and enriches automatically
    as the task-3 backfill lands. Forward-compatible: also globs `memory/rrr-*.md`
    once the Option-A split happens (one generator, both layouts).
  - A **freshness drift-guard** test (`test_index_is_fresh`) re-renders over the
    real `memory.md` and asserts byte-equality with the committed `memory/INDEX.md`,
    so any append that forgets to regenerate fails CI with the fix command. **The
    accepted discipline: every future `memory.md` append must regenerate the index.**
  - Adds a Rule-13a sidecar `scripts/gen-memory-index.meta.yaml` and a 2-line
    pointer at the top of `memory.md`. Still Phase 1 — the physical per-file split
    (Option A) stays trigger-gated; no DB/vector/graph, no `bst_coffee` runtime path.

[#210]: https://github.com/BizEraERP/bst-sa/issues/210

## [0.22.1] — 2026-06-14

### Added

- **ADR-0001: Memory Metadata Schema** ([#208], Phase 1 foundation of #207
  Lifecycle-Aware Memory). Seeds `docs/adr/` (the repo had zero ADRs) with a
  MADR-lite convention and a concrete, copy-pasteable front-matter schema for
  memory entries (rrr + auto-memory). The schema **extends** the existing
  auto-memory frontmatter (`name` / `description` / `metadata:`) rather than
  replacing it: new lifecycle/provenance fields (`type`, `author_login`, `role`,
  `created_at`, `version`, `source_refs`, `supersedes` / `superseded_by`, …) nest
  under `metadata:`, so harness recall is unchanged. The 8-value `type` enum is the
  canonical superset, with the legacy 4 values kept as **aliases** (no mass
  rewrite). Documents the bare-vs-`[bot]` `author_login` reconciliation with the P6
  identity-gating in `orchestrator.py`, and quotes the #207 Phase-2 trigger so the
  foundation cannot drift into premature retrieval work. Pure-docs, advisory this
  phase — validation is deferred to the consuming tooling. Adds a `docs/adr/README.md`
  index where ADR-0002+ register.

[#208]: https://github.com/BizEraERP/bst-sa/issues/208

## [0.22.0] — 2026-06-14

### Added

- **Identity-gated authority in `build_state` — author, not self-asserted marker**
  ([#205], P6 post-provisioning). With the three per-role bot identities now
  provisioned/activated, each authority signal requires both the marker text **AND**
  the expected author identity, closing the forged-authority surface the capstone
  hit 3× (forged +1 on #158, forged Option-A pick on #177, shared-bot attribution).
  - New module constants `OPERATOR_LOGIN = "BizEraERP"` and
    `ROLE_BOTS = {"architect": "bst-sa-archi", "reviewer": "bst-sa-rev"}` — **bare
    logins, no `[bot]`**: `GitHubReader` reads via `gh … --json` (GraphQL), which
    returns `author.login` **without** the suffix (verified live on #205; REST keeps
    it, and we don't use REST here). The **engineer is intentionally absent** — its
    work is detected structurally (the PR it opens), never by a marker.
  - A pure, fail-safe helper `_author_of(item)` returns the author login or `""`
    (missing/`None` author never raises) and **normalizes** a trailing `[bot]`
    (`removesuffix`), so a future gh/version that returns the suffix still matches.
  - `build_state` gains keyword-only `operator_login` / `role_bots` params (a `None`
    `role_bots` sentinel → `ROLE_BOTS`; no mutable default) so tests inject and a
    rename is one edit. Expected logins are normalized the same way before compare.
  - Per signal: `archi_plan_posted` requires the architect marker **and**
    `_author_of(c) == bst-sa-archi`; `human_approved` requires the approval marker
    **and** `_author_of(c) == BizEraERP`; `_verdict_of` gains keyword-only
    `reviewer_login` and **skips** any review not authored by the REV bot
    (latest-contributing-wins unchanged). **Fail-safe:** wrong/unknown/missing author
    → the signal does NOT count, so the loop never auto-advances on a forged marker.
- **REV casts a real approval verdict** ([#205] Part 2): now a distinct actor from
  the ENGIN PR-author, the reviewer template's verdict step switches from a
  `--comment` workaround to a real `gh pr review --approve` (LGTM) /
  `--request-changes`, which fires the identity-gated explicit-`state` path in
  `_verdict_of`. The `<!-- agent: reviewer -->` marker line is **kept** in the
  verdict body (the #199 comment-marker fallback), and the reviewer sacred gate is
  reworded to "cast the review verdict (`--approve`/`--request-changes`) — never
  merge (merge is the human gate)". An approving review is **not** a merge.

### Fixed

- **Playbook §2 key-path** ([#205] housekeeping): `knowledge/playbooks/p6-per-role-identities.md`
  §2 staged `mint-manifest.py` commands referenced `…/keys/operator.priv.pem`; the
  real operator key is `/opt/bst-sa/keys/operator.key.pem` (corrected in all three
  per-role mint commands).

[#205]: https://github.com/BizEraERP/bst-sa/issues/205

## [0.21.0] — 2026-06-13

### Added

- **`_verdict_of` consumes a REV `COMMENTED` marker+token verdict, surfacing
  `await_merge`** ([#199], the 7th and final #137 self-driving seam): the loop now
  runs plan→+1→build→CI→review-dispatch autonomously (via the #195/#196 gh-graphql
  PR-detection), and REV autonomously verifies + reviews + LGTMs — but `drive()`
  could not surface the `await_merge` halt from that verdict. Root cause:
  `orchestrator._verdict_of` derived `rev_verdict` **only** from a PR review's
  `state` (`APPROVED`/`CHANGES_REQUESTED`), yet REV must **not**
  `gh pr review --approve` (structural approval/merge is the operator gate — the
  constitution), so it posts a `COMMENTED` review whose body carries
  `<!-- agent: reviewer -->` + an `LGTM`/`REQUEST-CHANGES` token. That read as
  `none`, re-routing `route_review` forever instead of reaching `await_merge`.
  A new **pure** helper `_comment_verdict(body)` now maps such a body to
  `approved`/`changes`: the literal reviewer marker is **required** (fail-safe),
  the verdict token must appear as a **leading** line token (anchored after
  optional markdown emphasis/quote chars, whole-word, case-insensitive), and
  **both tokens present or neither → `none`** (an ambiguous review or a soft prose
  mention like "this isn't an LGTM yet" never auto-approves). `_verdict_of` now
  consults the body only for non-decisive states, so an explicit `APPROVED`/
  `CHANGES_REQUESTED` state still wins (no regression) and latest-contributing-wins
  is preserved. Mirrors how `archi_plan_posted` consumes the architect marker.
  - **The marker SURFACES the `await_merge` halt — it does NOT authorize merge.**
    It is used purely as a *label* (grep-provenance, per AGENTS.md "Labels, not
    authorization"), never as gating authority over self-asserted text. A forged
    `<!-- agent: reviewer --> LGTM` can at most make `drive()` **halt** at
    `await_merge`, where the operator still merges by hand — the irreducible human
    gate. Identity-gating the verdict on the reviewer's own identity is the forward
    hardening once P6 lands per-role identities (out of scope here). No
    `GitHubReader`, `controller.py`, or `next_action` change — the controller
    already gates `await_merge` on `rev_verdict == "approved"`.
  - 10 pure-data tests (AC1–AC10): COMMENTED+marker+`LGTM`→approved;
    COMMENTED+marker+`REQUEST-CHANGES`→changes; `APPROVED`/`CHANGES_REQUESTED`
    states unchanged; markerless `LGTM`→none; marker+soft-mention→none;
    marker+both-tokens→none; latest-wins (both orders); state-precedence-over-body;
    and end-to-end `build_state`→`rev_verdict=="approved"`→`next_action`==`await_merge`.
  - Minor bump (new observable `build_state` behavior + a new `drive()` transition
    to `await_merge`; existing state handling untouched). **Provenance note:** the
    build mission for #199 arrived **unsigned** (no `MAW-SIGNED` envelope / Step 0);
    the work proceeded on the verified operator `+1` (OWNER `BizEraERP`) on the
    issue, not the unsigned dispatch — flagged here as #195 was.

## [0.20.0] — 2026-06-13

### Added

- **Re-export `__version__` from the `bst_coffee.maw` subpackage** ([#197], the
  clean run closing the #137 self-driving demo): `from bst_coffee.maw import
  __version__` now works, for convenience parity with `bst_coffee.__version__`
  (#188/#194). It is a plain re-export of the parent package's attribute (`from
  bst_coffee import __version__`) — a single source of truth, *not* a second
  `importlib.metadata` lookup in the subpackage — and is advertised in
  `bst_coffee.maw.__all__`. One test (`test_maw_version_reexport`) asserts the
  value equals the parent's and that the name is in `__all__`, never hardcoding a
  version string so it survives any bump. Additive, backward-compatible (new
  public name → Minor). Shipped by the fenced team via the autonomous `drive()`
  loop.

## [0.19.1] — 2026-06-13

### Fixed

- **`GitHubReader` resolves an issue's linked PR version-robustly via `gh api
  graphql`** ([#195], the last #137 self-driving seam): the #172 precision fix
  read the closing PR from `gh issue view <n> --json closedByPullRequestsReferences`,
  but host `gh` 2.4.0 (2022) doesn't offer that `--json` field — the command
  errored, the reader fell back to `pr=None`, and `build_state` read `pr_open=False`
  even with an open, linked PR, so `drive()` re-routed `route_build` forever and
  never reached review dispatch. `GitHubReader.fetch` now resolves the same
  `closedByPullRequestsReferences` edge over `gh api graphql` (CLI-version-
  independent), reading the `repository(owner,name)` slug from `git remote get-url
  origin` (version-stable) via a new pure module-level `_parse_owner_repo` helper
  (SSH + HTTPS, `.git`-optional). The first (`gh issue view`) and third (`gh pr
  view`) calls are unchanged, and resolution stays **fail-soft**: `check=False`
  plus a guarded `json.loads` and a defensive `or {}/or []` chain degrade any
  graphql error or malformed/`errors` payload to `pr=None` (today's posture, never
  a crash). New tests cover `_parse_owner_repo` (pure), the graphql resolution
  (argv-dispatching subprocess mock asserting the graphql argv is issued, the old
  `--json closedByPullRequestsReferences` is NOT, and `nodes[0].number` flows to
  the detail read), the empty-`nodes` fail-soft, and the malformed-JSON fail-soft.
  The `worktree-freshness` playbook gains a §5 read-only `gh api graphql` probe to
  catch a stale-`gh`/token host before `drive()`. Patch bump (host-compat defect
  restoring intended behavior — no new public surface). **Provenance note:** the
  build mission for #195 arrived unsigned (no `MAW-SIGNED` envelope / Step 0); the
  work proceeded on the verified operator `+1` (OWNER) on the issue, not the
  unsigned dispatch — flagged here as the architect flagged it on the plan.

## [0.19.0] — 2026-06-13

### Added

- **Expose the installed package version as `bst_coffee.__version__`** ([#188], the
  #137 self-driving demo capstone): a single read-only module attribute on
  `bst_coffee`, sourced at import time from installed distribution metadata via
  `importlib.metadata.version("bst_coffee")` — exactly one source of truth (the
  `pyproject.toml` number, surfaced, never duplicated). Callers (and a future
  `maw --version`) read the version programmatically instead of re-parsing
  `pyproject.toml`. A `try/except PackageNotFoundError` guard keeps
  `import bst_coffee` from ever raising when dist metadata is absent (sentinel
  `"0+unknown"`); the attribute is added to `__all__`. New `tests/test_version.py`
  proves the metadata source, the export, and the `X.Y.Z` SemVer shape with a
  regex check — no hardcoded version, so the suite never needs editing on a bump.
  Minor bump (new backward-compatible public accessor); built hands-off by the
  fenced team via the autonomous `drive()` loop. Note: the approved plan targeted
  `0.18.0`, but `0.18.0` was consumed by [#192] landing first, so this lands as the
  next minor `0.19.0` (same approved tier, current base).

## [0.18.0] — 2026-06-13

### Added

- **Close the autonomous self-driving loop** ([#192], the #137 capstone batch):
  consolidates the four integration seams the self-driving demo (#188) surfaced,
  so a single `drive(<issue>, dry_run=False)` runs hands-off plan→build→review.
  - **Part 1 — `TmuxDispatcher` hardening (additive `clear_settle` param).** The
    stock dispatch typed the mission racing `/clear` (it landed in scrollback) and
    `send-keys`-pasted a multiline body (collapse-flaky submit). Formalized the
    live-validated fix: a settle pause **after** the `/clear` Enter, then a
    bracketed `tmux load-buffer`/`paste-buffer` (`-p` bracketed, `-d` cleanup) for
    the body. Steps 1-4 and the trailing double-Enter are unchanged. New tests
    assert the full tmux sequence, the settle ordering (sentinel between `/clear`
    Enter and `load-buffer`), and `load-buffer` stdin `== render_signed(env)`.
  - **Part 2 — verify against the canonical repo (#191).** `_VERIFY_STEP` now runs
    `uv run --project /opt/bst-sa python …` (still the granted `uv run` prefix), so
    `verify_mission` resolves from the operator-controlled main checkout — both
    staleness-proof and a stronger trust root (an agent can't verify with a
    locally-tampered verifier). The `_VERIFY_RECIPE` body is unchanged.
  - **Part 3 — plan/verdict marker protocol.** The architect plan step now ends its
    comment with the literal `<!-- agent: architect -->`, so `build_state`'s
    `archi_plan_posted` detection fires (it previously re-routed plan forever); the
    reviewer verdict step ends with `<!-- agent: reviewer -->` (forward-looking).
    **The engineer deliberately emits NO marker** — its work is detected
    structurally via the PR it opens; this architect/reviewer-vs-engineer
    asymmetry is intentional (operator-confirmed).
  - **Part 4 — worktree freshness as a drive precondition.** New playbook
    `knowledge/playbooks/worktree-freshness.md` documenting the idempotent
    pre-drive refresh (`git -C agents/N fetch origin` then `reset --hard
    origin/main` for N in 1,2,3), the operational complement to Part 2.

## [0.17.2] — 2026-06-12

### Fixed

- **Signed-dispatch Step 0 uses `uv run python`, not the fence-denied `python3`**
  ([#189]): the #137 self-driving demo surfaced a critical fail-closed deadlock —
  `templates.py::_VERIFY_STEP` told the agent to run the mission-envelope verify
  with `python3`, but the L0 capability manifest grants `uv run *` and **denies
  `python3`**. The agent therefore could never reach `ok=True` and correctly
  refused **every** autonomous mission. The abstract "run a python3 check" is now
  a concrete, copy-pasteable recipe (`_VERIFY_RECIPE`) run under the granted
  `uv run python` prefix: it reconstructs the `MissionEnvelope` from the saved
  `MAW-SIGNED` block (header fields + verbatim BEGIN/END body), loads the operator
  public key from `$BST_OPERATOR_PUBKEY_PATH`, and calls the **mission-envelope**
  verifier `bst_coffee.maw.verify_mission` — explicitly disambiguated from the L0
  **manifest** verifier in `l0/shim.py` that the spelunking pilot conflated. The
  STOP-on-`ok False` / proceed-only-on-`ok True` rules are unchanged, and the
  module stays IO-free (the recipe is text/data). New tests SIGN a real envelope
  and execute the shipped recipe end-to-end — `ok True` for a genuine mission;
  `ok False` for a tampered body, a tampered signature, or a wrong key — and
  confirm the form runs under `uv run python`.

## [0.17.1] — 2026-06-12

### Added

- **P3 token-shim — gh-shim + git-credential-broker + cron artifact** ([#185]):
  the token-refresh half of #137's P3 (env hardening), killing the dominant
  per-round operational tax — the manual hourly `GH_TOKEN` re-mint + pane
  respawn when a fenced agent's baked-in installation token ages out at the
  ~60-min mark. **Artifacts + docs only; nothing goes live in this PR** — the
  operator adopts the new launch PATH and installs the cron separately.
  - **`scripts/shim/broker-token`** — the single, testable fail-closed token
    resolver. Reads the broker file (`BST_GH_TOKEN_FILE`, default
    `/opt/bst-sa/keys/.gh-token`); a missing / empty / whitespace-only file
    prints a clear stderr message and exits `69` (`EX_UNAVAILABLE`) with
    **nothing on stdout** — a refresh failure fails CLOSED (a clean 401-shaped
    stop), never a silent downgrade to an anonymous call.
  - **`scripts/shim/gh`** — PATH-injected shim invoked AS `gh`. Refreshes
    `GH_TOKEN` from the broker per invocation (the child `export` overrides the
    stale baked-in env value — no respawn needed), then `exec`s the real gh by
    **absolute** path (`BST_GH_REAL`, default `/usr/bin/gh`) so it can never
    self-shadow. Fail-closed via `broker-token` — never execs gh with an empty
    token.
  - **`scripts/shim/git-credential-broker`** — a broker-backed git credential
    helper (the `x-access-token:<token>` form) configured **independently** of
    whatever `gh auth setup-git` left on disk, so `git push` routes through the
    fresh broker regardless of gh's helper form. `store`/`erase` are no-ops;
    a missing broker fails closed (no credentials emitted).
  - **`scripts/install-token-cron.sh`** — an operator-side helper that **prints**
    the exact vily user-cron (every ~50 min, `umask 027` + atomic tmp+mv),
    detects idempotency via a stable marker comment, and **never** mutates the
    crontab (always exits 0). The printed line ends with an explicit
    `chgrp bst-agent` + `chmod 640` group-fix because `keys/` is `vily:vily`
    (not setgid) — without it the refreshed broker is unreadable by the
    bst-agent shim.
  - **`tests/test_gh_shim.py`** — subprocess tests (no live gh, no network,
    FAKE token in a tmp file) covering token resolution, the stale-env override,
    verbatim arg pass-through, fail-closed-before-exec, the credential-helper
    contract, and the cron helper's exact printed line + idempotency + never-write.
  - **Playbook** `knowledge/playbooks/fenced-pane-operations.md` documents the
    new launch PATH, the credential-helper config, and the cron adoption — all
    marked **OPERATOR-GATED / NOT-YET-LIVE**.

## [0.17.0] — 2026-06-12

### Added

- **P5 fence-native mailbox** ([#182]): structured agent↔agent routing carried
  over GitHub comments — the last repo-kind gap of the #137 OS roadmap. tmux is
  uid-namespaced, so the fenced `bst-agent` seats cannot drive each other's panes
  and the `send-keys` channel crosses the agent↔operator fence silently (#130).
  The mailbox moves messaging onto the one substrate both fenced identities can
  already reach with their own tokens: GitHub comments.
  - **Pure core** `bst_coffee.maw.mailbox` (no IO/clock/network): a frozen
    `Message(sender, recipient, issue, kind, body)`; `MARKER_VERSION = "v1"`;
    `format_message(msg) -> str` renders a canonical 3-line `MAW-MSG` HTML-comment
    block whose payload is one line of `json.dumps(..., sort_keys=True,
    separators=(",", ":"))` (mirrors `mission.canonical_bytes`);
    `parse_inbox(text, *, recipient=None) -> tuple[Message, ...]` extracts every
    well-formed message in document order, filtered by addressee. **Fail-closed:**
    any malformed/foreign/wrong-version block is silently skipped, never raised.
    The JSON-on-its-own-line invariant makes a body containing `-->` or a
    `<!-- MAW-MSG v1` lookalike collision-safe.
  - **No authority** (operator decision, unsigned v1): a mailbox message is a
    *coordination channel only* — it NEVER conveys an approval/merge and NEVER
    bypasses a human gate. The module docstring and a dedicated test pin this
    invariant so no future reader mistakes it for a trust channel. Signing folds
    in cleanly as a v2 follow-up once P6/#153 gives per-role identities.
  - **Thin shell** `orchestrator.GitHubMailbox`: `post(msg)` via `gh issue
    comment`, `poll(issue, *, recipient)` via `gh issue view --json comments` then
    `parse_inbox`. Owns no logic — every decision delegates to the pure core;
    manual-verify (no live `gh` in tests), consistent with `GitHubReader`.
  - Exports `Message`, `format_message`, `parse_inbox`, `MARKER_VERSION`,
    `GitHubMailbox` from `bst_coffee.maw`. Fully unit-tested
    (`tests/test_maw_mailbox.py`: round-trip, addressing filter, malformed-ignored,
    mixed-chatter extraction, marker-lookalike safety, frozen `Message`, purity
    guard, documented no-authority invariant). Minor bump (additive surface).

## [0.16.3] — 2026-06-12

### Removed

- `route_retro` ([#177]): Option A (accept vestigial) — the controller's terminal
  stage `if state.merged: if state.issue_open: route_retro` is collapsed to
  `if state.merged: return Action("done")`. The #172/#175 invariant pair makes
  `merged ⟹ not issue_open`, so the old `merged AND issue_open` guard was
  **unsatisfiable for every reachable `MawState`** — dead code. Retrospective
  (rrr) is a **manual coach stage**, intentionally outside the automated state
  machine; the controller now documents this. The now-dead `route_retro` entry
  is also dropped from `orchestrator.ROUTING_KINDS` (a one-line scope extension
  beyond the controller-only plan, for consistency — an allow-list entry for a
  never-emitted action is itself vestigial). `next_action` emits exactly the four
  routing kinds the set now lists. `_ARCHI` stays (still used by `route_plan`).
  Covered by `test_merged_issue_routes_done` and an exhaustive
  `test_no_reachable_state_yields_route_retro` (sweeps the full field domain —
  384 states — asserting `route_retro` is never emitted).

## [0.16.2] — 2026-06-12

### Fixed

- `bst_coffee.maw.orchestrator.build_state` ([#175]): a **CLOSED issue is now
  always terminal**, completing the #172/#175 invariant pair. When #158's reader
  returned no closing-PR ref (`closedByPullRequestsReferences=None` → `pr=None`),
  a CLOSED issue read `merged=False` and, with an approved plan and no open PR,
  the controller fell through to Stage 3 and emitted `route_build` on an
  already-closed issue. Terminality is the issue's own open/closed state, not PR
  state — so the #172 guard collapses to one symmetric line at the seam:
  `merged = not issue_open` (`next_action`: closed → `done`; open → never
  merged). `next_action`/`controller.py` untouched; `pr` stays in use for
  `ci`/`rev_verdict`/`pr_open`. Unit-covered by
  `test_build_state_closed_issue_is_terminal` (CLOSED + `pr=None` → terminal, not
  `route_build`) and `test_closed_issue_with_merged_pr_still_done`; the two #172
  open-issue regression tests still pass. (Field `merged` now reads as "terminal";
  a rename touches the pure core and is a deliberate separate follow-up.)

## [0.16.1] — 2026-06-12

### Fixed

- `bst_coffee.maw.orchestrator.build_state` ([#172]): an **OPEN issue is now
  never terminal**. `merged` previously derived from PR state alone, so an OPEN
  non-task issue (#137, #153) loosely matched to a merged PR read as
  `merged=True` → `next_action` mis-routed to `route_retro` and the board
  mislabelled it. The fix is a pure merge-blocking invariant at the seam —
  `merged = (pr_state == "MERGED" or bool(pr.get("merged", False))) and not
  issue_open` — fixing both the board and the routing in one cheap guard, with
  `next_action`/`controller.py` left untouched. Unit-covered by
  `test_build_state_open_issue_never_merged` and
  `test_build_state_closed_issue_merged_respected` (no regression on the genuine
  CLOSED-and-merged terminal case).

### Changed

- `bst_coffee.maw.orchestrator.GitHubReader.fetch` ([#172]): resolves the issue's
  *actually-linked* closing PR via `gh issue view --json
  closedByPullRequestsReferences` (then re-reads that one PR for the
  `state,statusCheckRollup,reviews` fields), replacing the loose
  `gh pr list --search "{issue} in:body"` text match that surfaced unrelated PRs.
  Falls back to `pr=None` cleanly. Impure shell — **manual-verify only** (no live
  `gh` in tests), consistent with the existing `build_state` manual-verify gap.

## [0.16.0] — 2026-06-12

### Added

- `bst_coffee.maw.status` ([#169]): **P4 — `maw status`, a read-only loop
  dashboard over the cores.** A PURE status layer that adds zero new decision
  logic: `summarize(raw)` reuses `build_state` + `next_action` verbatim and
  returns a frozen `IssueStatus` (`issue`, `title`, `state`, `next_kind`,
  `next_seat`, `gate`); `state` is a short presentation phase label
  (`planning`/`plan-review`/`building`/`ci`/`code-review`/`approved`/…) that
  names the lifecycle phase but makes no routing choice. `gate` flags the two
  **human** gates only (`await_approval`/`await_merge` from `HUMAN_GATES`) —
  `await_ci` is a machine wait and is deliberately **not** flagged, so the board
  surfaces where a person is owed, not where CI is churning. `render_board` is a
  deterministic fixed-width table (same list in → byte-identical string out)
  whose human-gate rows carry a distinct leading `⚑` marker plus a legend. A
  thin **read-only** CLI (`python -m bst_coffee.maw.status <issue> …`) reads each
  issue via the existing `GitHubReader`, summarizes, and prints — it never
  dispatches and never writes. `IssueStatus`/`summarize`/`render_board` are
  re-exported from `bst_coffee.maw`.

### Changed

- `bst_coffee.maw.orchestrator.GitHubReader` ([#169]): the issue read now also
  surfaces `title,number` (`gh issue view --json state,comments,title,number`) so
  the status board can label rows. `build_state` ignores the new fields;
  `summarize` reads them off `raw["issue"]`. Reader-shell change only — no new
  decision logic.

## [0.15.0] — 2026-06-12

### Added

- `bst_coffee.maw.templates.render_signed` + `render(spec, *, envelope=None)`
  ([#166]): **P-BRAIN v2 — signed dispatch (the pure half).** `render` gains a
  keyword-optional `envelope`; with `envelope=None` it is byte-identical v1.1
  (back-compat preserved). When a signed `MissionEnvelope` is supplied it defers
  to the new pure `render_signed`, which wraps the envelope's **verbatim** signed
  body (`steps`) beneath a **verify-first Step 0** + a compact `MAW-SIGNED` header
  (`issue`/`ts`/`nonce`/`sig`). The crux the operator ratified: sign the
  **canonical v1.1 body** (`render(spec)`), then wrap that *exact* body — so the
  signed payload == the bytes the agent acts on, with the Step-0 instruction
  sitting **outside** the signed bytes (no circularity). Step 0 tells the agent to
  reconstruct the envelope (header fields + its own seat as `agent` + the verbatim
  body) and run a `python3` `verify_mission` check against
  `BST_OPERATOR_PUBKEY_PATH`; if `ok` is False → **STOP, post
  `MISSION-REJECTED: bad signature`, do nothing else**. The module stays PURE (the
  `MissionEnvelope` type ref is `TYPE_CHECKING`-only; no runtime IO).

### Changed

- `bst_coffee.maw.orchestrator.TmuxDispatcher` ([#166]): **the impure shell now
  SIGNS each mission.** `__init__` gains `signer=None` (a
  `Callable[[MissionEnvelope], MissionEnvelope]`; default reads the operator key
  from `$BST_OPERATOR_KEY_PATH` / `operator.key.pem` and calls `sign_mission` —
  the single private-key touch, injectable for tests). `dispatch` gains a
  keyword-only `issue` and now mints `ts`/`nonce` **here** (clock/randomness is
  impure — kept out of the pure cores), builds the unsigned
  `MissionEnvelope(issue, agent=pane, steps=text, ts, nonce, sig="")`, signs it,
  and dispatches the verify-first `render_signed` body via the unchanged v1.1
  seven-call `tmux send-keys` sequence. `run_once` threads `issue` through to
  `dispatch`. **Enforcement is verify-then-act** (the agent self-verifies and
  refuses a forged/tampered mission); structural L0 enforcement is a deliberate
  v3 layer, noted not built. Keys stay **file-only** — never logged or placed in
  mission text. No breaking change to existing callers (`envelope` is
  keyword-optional; `dispatch` gains a keyword arg).

## [0.14.1] — 2026-06-12

### Fixed

- `scripts/bst-pre-tool-use.sh` ([#144]): **L0 fail-closed hardening — uv
  present-but-broken.** #139 closed the case where `uv` is *absent* from PATH;
  this closes the sibling fail-open: `uv` on PATH but its **managed Python
  missing/corrupt/network-gated**, where `exec uv run …` exits non-2 (typically
  1) and Claude Code treats the non-2 hook exit as non-blocking → the L0 gate
  fails OPEN again. The `uv` branch now runs a cheap **if-guarded pre-flight
  probe** (`uv run python -c ''`) that proves a Python actually *launches*; on
  failure it falls through to `<repo>/.venv/bin/python` then `python3`, and
  DENYs (**exit 2**) only when the whole chain yields no working interpreter.
  The probe sits inside the `if` condition so a failure can never abort under
  `set -euo pipefail` (an uncaught abort exits non-2 and would re-open the
  gate). #139 behavior (uv absent ⇒ exit 2) and the working-uv happy path are
  unchanged; `exec` still preserves `hook_gate`'s own 0/2 exit. Enforcement-path
  change — the M6 subprocess gate (`test_enforcement_mode_e2e`) stays green.

## [0.14.0] — 2026-06-12

### Changed

- `bst_coffee.maw.orchestrator.TmuxDispatcher.dispatch` ([#161]): **P-BRAIN v1.1 —
  autonomous dispatch.** The first supervised live run advanced only because a human
  hand-keyed every dispatch, and stale `--continue` context let ARCHI mistake itself for
  the coordinator and forge a "Human +1." `dispatch` now emits an ordered seven-call
  `tmux send-keys` sequence — each step its own call — `Escape` → `C-u` (clear stray
  input) → type `/clear` → `Enter` (fresh context, closing the forged-+1 bleed) → type
  the mission → `Enter` → `Enter` (the second submit defeats Claude Code's paste-collapse
  "paste again to expand"). The only non-`send-keys` action is a negligible inter-Enter
  pause kept in the impure shell and absent from the asserted sequence. No respawn, no
  `sudo`. **v1.1 stays UNSIGNED** — no P0 signing wired.
- `bst_coffee.maw.templates.render` ([#161]): the one pure-core touch — emit the
  **canonical role banner** as the first line (`🧠 **ARCHI (agent-1)**` / `🔧 **ENGIN
  (agent-2)**` / `🔎 **REV (agent-3)**`) and the `<!-- agent: role -->` trailer as the
  **last** line, per AGENTS.md § Comment signatures. This replaces the old
  `=== MAW MISSION · ROLE · target ===` / `=== END MISSION ===` framing; the `⏸️`
  sacred-gate marker and scope-discipline preamble are unchanged (the trailer is the
  final line, just below the marker). Aligns provenance tooling and `build_state`, which
  already keys `archi_plan_posted` off `<!-- agent: architect -->`. `render` stays
  pure/deterministic. **Output-contract change** — minor bump pre-1.0.

## [0.13.1] — 2026-06-12

### Added

- `src/bst_coffee/py.typed` ([#158]): PEP 561 marker so downstream type-checkers
  (mypy/pyright) read the inline type hints `bst_coffee` already ships. An explicit
  hatchling `force-include` guarantees the empty marker lands package-adjacent in the
  wheel. Packaging metadata only — no type hints added or changed, no behavior change.

## [0.13.0] — 2026-06-12

### Added

- `bst_coffee.maw.orchestrator` ([#151]): the supervised loop driver — P-BRAIN v1, the
  keystone of the MAW spine. A **thin, impure** shell that reads GitHub state, asks the pure P1
  core (`next_action`) what to do, renders the mission with the pure P2 core (`render` /
  `template_for`), and dispatches via tmux. It owns **no decision logic and no content** — only
  IO and safety rails. **v1 is UNSIGNED**: P0 signing/verification (`mission.py`) is deliberately
  deferred to v2 so the new driver and the new key-holding path never land together.
  The centerpiece is **two structurally un-bypassable human gates**: dispatch fires only for
  kinds in `ROUTING_KINDS = {route_plan, route_build, route_review, route_fix, route_retro}`;
  the gate/terminal kinds (`await_approval`, `await_merge`, `await_ci`, `done`) carry `agent=None`
  and are **absent from that set**, so they have no code path to the `Dispatcher` at all — a
  structural exclusion, not a runtime check that could be skipped. Gates emit `WAITING-FOR-HUMAN`
  and halt that issue's progression. `run_once(state, *, dispatcher, dry_run, issue, pr)`
  delegates the decision entirely to `next_action` (no duplicated branching) and renders mission
  text only via P2. `drive(issue, *, reader, dispatcher, max_iterations, dry_run=True,
  halt_path=.maw/HALT)` is a **bounded** `for`-loop (never `while True`) that checks the
  `.maw/HALT` kill-switch at the **top** of every iteration, builds state, runs once, and stops
  at a human gate or `done` — one issue at a time. **Dry-run default ON**: the caller must pass
  `dry_run=False` to send keys. `Reader`/`Dispatcher` are `Protocol`s (real `GitHubReader` /
  `TmuxDispatcher`; tests inject `FakeReader` / `RecordingDispatcher`, all mock-only — no live
  tmux/gh). The raw `gh`-JSON → `MawState` mapper (`build_state`) lives in the impure shell and
  is a documented manual-verify gap in v1 (not unit-covered without live `gh`). Out of scope
  (v2+): P0 signing/verification wiring; multi-issue concurrency; ever auto-filling a human gate.

## [0.12.0] — 2026-06-12

### Added

- `bst_coffee.maw.templates` ([#148]): the pure mission-template core — P2 of the MAW spine.
  Turns a structured `MissionSpec` (frozen dataclass: `role`/`issue`/`pr`/`scope_fence`/`steps`)
  into the plain-text `steps` body that P0 (`mission.py`) signs, so a mission's scope fence and
  gate-behavior reminders are **built from data**, not freehand coach prose that drifts (the
  fenced pilot's review wandered into tmux probing — exactly the drift a template prevents).
  `render(spec)` is PURE (no IO/subprocess/network/clock, guarded by `test_render_is_pure`) and
  **deterministic** — the same spec renders byte-identically — and its output drops straight into
  a `MissionEnvelope.steps` field with no structural coupling beyond "it's a string".
  `template_for(role, issue, pr=None)` builds the three canonical role templates with the L0
  gate-behavior fences baked in as data (granted prefixes only, no leading `cd`, `--body-file`
  for URL/multi-line bodies, `git grep` not bare `grep`) **plus** each role's sacred-gate marker
  mirroring the controller's human gates the loop never auto-resolves: the architect STOPs for
  the +1, the engineer switches its seat off before merge, the reviewer posts a comment verdict
  and never merges. Wiring render → sign → dispatch and per-task step *content* are out of scope
  (the caller supplies `steps`; templates supply structure + fences).

## [0.11.0] — 2026-06-12

### Added

- `bst_coffee.maw.mission` ([#146]): the pure verify/sign core for signed missions — the
  security spine. `tmux send-keys` is an unauthenticated command channel; this module lets an
  agent **verify a mission's authorship before acting**, reusing the L0 Ed25519 operator key
  (the same trust root that signs capability manifests in `scripts/mint-manifest.py` — no new
  crypto). `MissionEnvelope`/`MissionVerdict` are frozen dataclasses; `canonical_bytes(env)`
  serializes the signed fields only (`issue`/`agent`/`steps`/`ts`/`nonce`, excluding `sig`) via
  the same `json.dumps(..., sort_keys=True, separators=(",", ":"))` pattern as the manifest, so
  the mission trust root is byte-consistent with the manifest trust root. `verify_mission` is
  PURE (no IO/subprocess/network/clock, guarded by `test_verify_is_pure`) and **fail-closed**:
  `ok=True` only when the Ed25519 signature validates over the canonical bytes; any error (bad
  sig, malformed, wrong key, decode failure) → `ok=False` with a reason, never raising into a
  pass. `sign_mission` is the single operator-side touch of the private key. The IO dispatch
  shell (`tmux send-keys`) and cross-session nonce-replay tracking are deferred to their own
  issues; `mission.py` stays pure.

## [0.10.1] — 2026-06-12

### Fixed

- L0 PreToolUse hook now fails CLOSED when no Python interpreter can be launched ([#139]).
  `scripts/bst-pre-tool-use.sh` previously ran a bare `exec uv run python -m bst_coffee.l0.hook_gate`;
  under the fenced `bst-agent` panes `uv` is off PATH, so `exec` died **127** — which Claude Code treats
  as a non-blocking hook exit, silently making the L0 capability gate **fail OPEN**. The wrapper now
  resolves an interpreter via the chain `uv -> <repo>/.venv/bin/python -> python3` before exec, and if
  NONE resolves prints a loud `BST L0 FAIL-CLOSED` message to stderr and **exits 2 (DENY)** — never 127,
  never a pass-through. When an interpreter resolves, `hook_gate`'s own exit code (incl. 2 = DENY) is
  preserved unchanged. New `tests/test_l0_hook_wrapper.py` proves fail-closed under the fence
  (stripped PATH + isolated dir → exit 2) and that an interpreter-present run propagates the gate's exit code.

## [0.10.0] — 2026-06-12

### Added

- `bst_coffee.maw` package ([#138]): the pure decision core of the MAW Controller.
  `controller.next_action(state: MawState) -> Action` maps an issue+PR's GitHub state to the single
  next loop action via an explicit decision table (`route_plan`/`await_approval`/`route_build`/`await_ci`/
  `route_fix`/`route_review`/`await_merge`/`route_retro`/`done`). The two human gates (`await_approval`,
  `await_merge`) never auto-resolve, and any unmodelled state fails safe to `await_approval` — never a
  routing action. The decision core is PURE (no IO/subprocess/network, guarded by `test_controller_is_pure`);
  the IO shell (gh read / tmux dispatch) is deferred to its own issue.

## [0.9.0] — 2026-06-11

### Added

- `bst-coffee --version` ([#130]): top-level argparse `action="version"` reads
  `importlib.metadata.version("bst_coffee")` (no hardcoded literal); exits 0. Fenced-run pilot — first
  task shipped end-to-end inside the L0 fence (`bst-agent` OS user, `BST_L0_ENFORCE=1`, bot attribution).

## [0.8.0] — 2026-06-11

### Added

- `rate_fetchers.bcel_fetcher()` ([#128]): live USD→LAK sell rate from BCEL (stdlib urllib; raises on
  any failure — fallback stays in `get_usd_lak_rate`). First real-domain task: replaces a 3%-stale
  hardcoded rate at report time.
- `bst-coffee report --live-rate`: fetch the BCEL rate (mutually exclusive with `--rate`); on failure
  warns to stderr and falls back to the last-known rate. Omitted → behavior unchanged.

## [0.7.0] — 2026-06-11

### Added

- `bst-coffee report --in IN.csv --out OUT.csv [--rate N]` CLI ([#125]): ICO price CSV → LAK landed-cost
  CSV via `read_price_rows` → `build_cost_report` → `write_price_rows`. Exit 0 success / 1 pipeline
  error (`Error:` to stderr, output untouched) / 2 usage error. New console script `bst-coffee`.

## [0.6.0] — 2026-06-11

### Added

- `csv_io.write_price_rows(rows, path)` ([#124]): pure write-side CSV dump (DictWriter; deterministic
  first-seen header order; empty rows → 0-byte file; no mkdir). Round-trip-safe with `read_price_rows`.

## [0.5.0] — 2026-06-11

### Added

- M8 CLI entry point: `python -m bst_coffee <csv_path>` and `bst-pipeline` console script ([#120]).
  JSONL events to stderr, one-line summary to stdout, exit `0` clean / `1` any failed rows / `2` fatal
  (usage error, missing file, missing `price_usd` column).

## [0.4.0] — 2026-06-11

### Added

- M7 row-level error tolerance ([#118]): `read_price_rows(path, errors=None)` collector mode skips and
  collects bad-price rows; `pipeline_run` emits `pipeline.row_error` per failure and populates
  `RunResult.errors` / `rows_failed`. All-fail runs return a result instead of raising.

### Changed

- `FileNotFoundError` and missing-column `ValueError` remain raising (caller errors, not data errors).

## [0.3.0] — 2026-06-11

### Changed

- **Breaking** (allowed at minor pre-1.0): M6 `pipeline_run()` returns a `RunResult` dataclass
  (`rows_processed`, `rows_failed`, `elapsed_ms`, `results`, `errors`) instead of `list[dict]` ([#116]).
  Migrate via `.results`.
- `pipeline.complete` event carries `rows_processed`, `rows_failed`, `elapsed_ms`.

## [0.2.0] — 2026-06-11

### Added

- M5 log governance ([#114]): pure `log_emit` module (`EmitFn`, `event()`, `make_emit()`) and optional
  `emit` parameter on `pipeline_run()`. Event sequence `pipeline.start` → `pipeline.row_stored`* →
  `pipeline.complete`; default sink is stderr JSONL.

## [0.1.0] — 2026-06-10 (pre-versioning history, consolidated)

### Added

- Phase 1/2 coffee pipeline: `coffee_cost`, `exchange_rate`, `ico_normalizer`, `selling_price`,
  `consolidate`, `cost_report`, `pipeline.compute_selling_price` ([#102]).
- M1 SQLite `MemoryStore` ([#89]); M2 FastMCP server (`remember`/`recall`/`search_memory`) ([#91]).
- `csv_io.read_price_rows` DictReader wrapper with `price_usd` validation ([#101]).
- M4 `pipeline_run()` end-to-end brain loop: CSV → compute → MemoryStore ([#106]).
- L0 enforcement layer (hook gate, shim, halt, lease, monitor, sink) — governance substrate, not public API.

### Removed

- M3 Logseq vault ([#95]) — added then removed by operator decision 2026-06-11 ([#102]).

[#89]: https://github.com/BizEraERP/bst-sa/pull/89
[#91]: https://github.com/BizEraERP/bst-sa/pull/91
[#95]: https://github.com/BizEraERP/bst-sa/pull/95
[#101]: https://github.com/BizEraERP/bst-sa/pull/101
[#102]: https://github.com/BizEraERP/bst-sa/pull/102
[#106]: https://github.com/BizEraERP/bst-sa/pull/106
[#114]: https://github.com/BizEraERP/bst-sa/pull/114
[#116]: https://github.com/BizEraERP/bst-sa/pull/116
[#118]: https://github.com/BizEraERP/bst-sa/pull/118
[#120]: https://github.com/BizEraERP/bst-sa/pull/120
[#130]: https://github.com/BizEraERP/bst-sa/issues/130
[#138]: https://github.com/BizEraERP/bst-sa/issues/138
[#139]: https://github.com/BizEraERP/bst-sa/issues/139
[#144]: https://github.com/BizEraERP/bst-sa/issues/144
[#146]: https://github.com/BizEraERP/bst-sa/issues/146
[#148]: https://github.com/BizEraERP/bst-sa/issues/148
[#151]: https://github.com/BizEraERP/bst-sa/issues/151
[#158]: https://github.com/BizEraERP/bst-sa/issues/158
[#161]: https://github.com/BizEraERP/bst-sa/issues/161
[#166]: https://github.com/BizEraERP/bst-sa/issues/166
[#169]: https://github.com/BizEraERP/bst-sa/issues/169
[#172]: https://github.com/BizEraERP/bst-sa/issues/172
[#175]: https://github.com/BizEraERP/bst-sa/issues/175
[#182]: https://github.com/BizEraERP/bst-sa/issues/182
[#185]: https://github.com/BizEraERP/bst-sa/issues/185
[#188]: https://github.com/BizEraERP/bst-sa/issues/188
[#189]: https://github.com/BizEraERP/bst-sa/issues/189
[#192]: https://github.com/BizEraERP/bst-sa/issues/192
[#195]: https://github.com/BizEraERP/bst-sa/issues/195
[#197]: https://github.com/BizEraERP/bst-sa/issues/197
[#199]: https://github.com/BizEraERP/bst-sa/issues/199
