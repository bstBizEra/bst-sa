# BST-SA

A disciplined **multi-agent software workflow**: a three-agent team (Architect → Engineer → Reviewer) ships
**one real task at a time** through a tight GitHub loop, with CI as the fitness function and a human as the
final approver.

> The tool is the starting line, not the finish. The goal is one real, merged change a user can use.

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

Requires WSL2 + [`uv`](https://docs.astral.sh/uv/), `git`, `gh`, and `tmux`.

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
gh release download vX.Y.Z -R BizEraERP/bst-sa -p '*.whl'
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

## Tech stack

Python · [`uv`](https://docs.astral.sh/uv/) · `pytest`. Run tests with `uv run pytest`.

## Status

**Phase 0 — Tool Ready.** First proof task (Phase 1): the Coffee Cost Calculator (ICO USD → LAK landed cost).
See [roadmap.html](roadmap.html) for the full plan.
