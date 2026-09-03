# Playbook: Mission & handoff authoring — prompt the team like the coach

> The coach is not the only one who may prompt. Any agent that hands work to another
> (ARCHI→ENGIN routing, REV→ENGIN fix-request, coach→any) authors at ONE standard.
> The machine version of this is `maw/templates.py` (P2, `render(template_for(...))`);
> the orchestrator (P-BRAIN) emits it automatically. This file is the human-readable
> doctrine for when you hand-author a mission or handoff.

## Why this exists

If only the coach can write a good mission, the coach is the bottleneck. A top-class MAW OS
makes prompt-quality a shared, structural property — every author, human or agent, prompts at
the same bar. That removes the bottleneck and makes the loop scale.

## The standard format (use for every mission / handoff)

```
ROLE:        who the receiver is + their stance (plan-not-build / build-the-plan / grade-vs-plan)
AUTHORITY:   the verifiable artifact the task derives from (GitHub issue/PR #) — "verify it independently"
QUALITY BAR: the standard to match (line-evidence / first-pass-clean / one concrete ask)
FENCE:       pre-loaded denial-avoidance so the receiver wastes no cycles —
             granted prefixes only [git, gh, uv run, python3]; no leading cd, and no
             git -C (denied) — run git from the worktree your pane was launched
             in, with no path prefix;
             --body-file for URL/multi-line bodies; git grep not grep; uv lock is denied;
             validate scripts via python3 not bash -n
THINK FIRST: name the one hard/safety-critical thing to reason about before acting
DO:          numbered, concrete steps — exact commands where it removes ambiguity
SELF-VERIFY: what the receiver must confirm before declaring done (real exit code, each AC evidenced)
OUTPUT:      the exact artifact + format expected (banner + trailer + where to post)
STOP:        the gate to stop at (architect STOPs for +1; engineer switch-off; reviewer comment-not-merge)
```

## Why each line earns its place (performance levers)

- **AUTHORITY anchored in an artifact** → the receiver acts on a verifiable thing, not on
  unauthenticated pane text (the "from unknown skill" lesson, #137/P0).
- **FENCE pre-loaded** → no denial round-trips; the receiver adapts zero times instead of 3.
- **THINK FIRST** → fewer false starts on the hard part.
- **SELF-VERIFY** → the receiver catches its own gaps before review (don't ship on a pipe-masked exit).
- **STOP gate explicit** → no curiosity-drift (the pilot's 8-minute tmux-probe detour).

## Handoff-specific notes

- **ARCHI → ENGIN:** the plan IS the spec; the handoff points ENGIN at the approved plan
  comment, names the branch, and restates the version tier + the one safety-critical AC.
- **REV → ENGIN (fix):** name the ONE concrete change required; cite the failing AC by evidence;
  do not re-review until the commit lands (commit-log check, not just PR state).
- **Never** author a handoff that asks the receiver to bypass a human gate or a granted-prefix.

## Relationship to the cores

`maw/templates.py` renders this format from data; P-BRAIN dispatches it. When you hand-author,
you are doing by hand what the templates do by code — keep them consistent: if you improve the
format here, the improvement should flow into `template_for` (and vice-versa).
