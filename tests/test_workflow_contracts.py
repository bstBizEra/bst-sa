"""A workflow that runs the suite must give the suite what the suite needs (#444).

`.github/workflows/release.yml` ran `uv run pytest -q` as its Test gate with no
`GH_TOKEN`. GitHub Actions sets `GITHUB_ACTIONS=true` on every step, so
`test_roadmap_truthfulness.py` took its `pytest.fail` branch — *"running in CI but
`gh` could not read issue state"* — and the release aborted before `uv build`.
**The next `vX.Y.Z` tag would have published nothing.**

Nothing noticed because the two halves never ran together: #408 added the failing
branch and handed the token to `ci.yml` alone, the roadmap test landed
2026-08-03, and the last tag is `v0.36.1` from 2026-06-24. A second workflow that
also runs pytest was simply not in view when the first one was fixed.

So the one-line `env:` block in `release.yml` is the easy half. The half that
matters is here: the rule is enforced over **every** workflow found on disk, not
over the two that exist today, so a third one cannot reintroduce the gap in
silence. Same shape as `test_scope_guard_anchors.py` discovering its guards
rather than listing them — a check that iterates a list it was born knowing
reports on a subset and reads as a clean bill of health.

The workflows are **parsed**, not grepped. A `grep -q GH_TOKEN release.yml` would
have gone green the moment the token was set on the *publish* step — which it
already was, six lines below the gate that needed it. What is asserted is that
the token is in scope *for the step that runs pytest*: on the step, on its job, or
on the workflow. All three are legitimate places to put it and the check accepts
all three.

`requires-python` gets the same treatment. `release.yml` installed 3.12 against a
`>=3.13` requirement — the second unexercised assumption in the same file. The
test resolves the specifier rather than comparing to the string `"3.13"`, so the
next interpreter bump does not silently turn it into a check of a stale constant.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml
from packaging.specifiers import SpecifierSet
from packaging.version import Version

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_DIR = REPO_ROOT / ".github" / "workflows"

#: A `run:` block is shell, so a `#` comment mentioning pytest is not an
#: invocation. Comments are stripped before matching so prose about the test
#: runner does not conjure a requirement out of nothing.
_SHELL_COMMENT = re.compile(r"(?m)^\s*#.*$")

#: Shell separators that end one simple command and begin the next. `pytest` is
#: judged per simple command, because `uv sync && uv run pytest` is two of them
#: and only the second is an invocation.
_SEPARATORS = re.compile(r"&&|\|\||\||;|\n")

#: Commands that launch another command. If one of these opens a simple command,
#: whatever runs is further right, so `pytest` appearing later is the thing being
#: run. Anything NOT on this list — `echo`, `pip`, `rm`, `git` — is itself the
#: command, and a `pytest` after it is an argument or a word in a string.
_WRAPPERS = frozenset(
    {
        "uv",
        "uvx",
        "run",
        "exec",
        "sudo",
        "time",
        "timeout",
        "nice",
        "python",
        "python3",
        "poetry",
        "hatch",
    }
)

#: Sub-commands that make a following `pytest` a *package name*. `uv pip install
#: pytest` and `uv add --dev pytest` both open with a wrapper and must still be
#: False; this is what separates installing the runner from running it.
_INSTALLER_VERBS = frozenset({"pip", "install", "add", "remove", "uninstall"})

#: `FOO=bar cmd` — a command-scoped assignment, not the command.
_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")

#: `uv python install 3.13` — the interpreter a workflow chooses to install.
_UV_PYTHON_INSTALL = re.compile(r"\buv\s+python\s+install\s+([0-9][0-9.]*)")


def _workflow_files() -> list[Path]:
    """Every workflow on disk — discovered, never enumerated.

    Enumerating is the defect this file exists to prevent: #408 fixed the
    workflow it knew about and the release path kept the hole for four months.
    """
    return sorted(p for p in WORKFLOW_DIR.glob("*") if p.suffix in {".yml", ".yaml"})


def _load(path: Path) -> dict[str, Any]:
    parsed = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(parsed, dict), f"{path.name} did not parse as a YAML mapping"
    return parsed


def _as_env(value: Any) -> dict[str, Any]:
    """An `env:` mapping, or {} for absent / expression-valued forms.

    `env: ${{ ... }}` is legal GitHub syntax and parses as a string. Treating it
    as empty is the honest answer: this checker cannot see inside an expression,
    and pretending otherwise would let one hide a missing variable.
    """
    return value if isinstance(value, dict) else {}


def _steps(job: Any) -> list[dict[str, Any]]:
    if not isinstance(job, dict):
        return []
    return [s for s in job.get("steps") or [] if isinstance(s, dict)]


def runs_pytest(run: str) -> bool:
    """Does this `run:` block actually invoke the test suite?

    Public (no underscore) because it is the load-bearing judgement in this file
    and is exercised directly by `test_the_pytest_detection_knows_a_run_from_an_install`.
    A bare `\\bpytest\\b` search over the whole block is what this replaced, and it
    was wrong on the first workflow it met: `uv pip install pytest` is a package
    name, not a run.

    The **second** version was wrong too, and worse, because it was wrong in the
    silent direction. It walked left to right skipping known wrappers and stopped
    at the first token it did not recognise — so any flag between the wrapper and
    the runner made the whole step invisible:

        uv run --frozen pytest -q      → not detected
        uv run --python 3.13 pytest    → not detected
        python -X dev -m pytest        → not detected
        timeout 600 uv run pytest      → not detected

    A workflow spelled any of those ways registered as *zero* pytest steps, so no
    assertion fired and the suite went green — #444 reintroduced one flag later,
    by the very function meant to prevent it. `--frozen` is a likely spelling in
    a uv-managed repo. Found in review by REV on PR #446, not by this file.

    Note that "skip `-`-prefixed tokens too" — the obvious patch — fixes only the
    first of those four. `--python 3.13`, `-X dev` and `timeout 600` all break on
    the flag's *value*, which is a bare word. Chasing which flags take values is
    a shell parser; the rule below sidesteps it.

    So the question asked is no longer "walk the prefix" but: **is there a
    `pytest` token, and does anything before it disqualify it?**

    1. find a `pytest` token (bare, or the basename of a path);
    2. if nothing precedes it, it is the command → yes;
    3. if the first real token is not a wrapper, that token is the command and
       `pytest` is its argument (`echo …`, `pip install pytest`) → no;
    4. if an installer verb precedes it, it is a package name → no;
    5. otherwise → yes.

    This is permissive by design. `uv run python tool.py pytest` would be a false
    positive, and that is the correct direction to be wrong in: over-reporting
    demands a token on a step that may not need one, which is loud and fixed in
    one line, while under-reporting is a release that cannot publish and a suite
    that says nothing about it. The stricter alternative — requiring every prefix
    token to be recognised — is exactly the rule that just failed.

    Genuinely out of reach: an indirection that never spells the word, such as
    `make test`, `nox -s tests` or `tox`. No token-based rule can see through
    those. `test_a_workflow_that_mentions_pytest_yields_a_detected_step` below is
    the backstop for the *recognisable* cases — a workflow whose `run:` says
    "pytest" but yields no detected step now fails loudly instead of silently
    dropping out of the parametrization.
    """
    for command in _SEPARATORS.split(_SHELL_COMMENT.sub("", run)):
        tokens = [t.strip("\"'") for t in command.split()]
        tokens = [t for t in tokens if t and not _ASSIGNMENT.match(t)]
        index = next(
            (i for i, t in enumerate(tokens) if t.rsplit("/", 1)[-1] == "pytest"),
            None,
        )
        if index is None:
            continue
        prefix = tokens[:index]
        if not prefix:
            return True  # `pytest …` is the command
        if prefix[0] not in _WRAPPERS:
            continue  # something else is the command; this `pytest` is its argument
        if any(t in _INSTALLER_VERBS for t in prefix):
            continue  # `uv pip install pytest` — a package name, not a run
        return True
    return False


def _pytest_steps() -> list[tuple[str, str, dict[str, Any], dict[str, Any]]]:
    """(workflow, step label, step, env visible to that step) for each pytest step.

    "Visible" is the union of workflow-, job- and step-level `env`, in that
    precedence order — which is what GitHub actually gives the process. A check
    that only looked at step-level `env` would demand a redundant declaration
    from a workflow that had correctly set the variable once for the whole job.
    """
    found: list[tuple[str, str, dict[str, Any], dict[str, Any]]] = []
    for path in _workflow_files():
        workflow = _load(path)
        workflow_env = _as_env(workflow.get("env"))
        for job_name, job in (workflow.get("jobs") or {}).items():
            job_env = _as_env(job.get("env")) if isinstance(job, dict) else {}
            for index, step in enumerate(_steps(job)):
                run = step.get("run")
                if not isinstance(run, str) or not runs_pytest(run):
                    continue
                label = f"{path.name}:{job_name}:{step.get('name') or f'step {index}'}"
                visible = {**workflow_env, **job_env, **_as_env(step.get("env"))}
                found.append((path.name, label, step, visible))
    return found


def _effective_permissions(workflow: dict[str, Any], job_name: str) -> Any:
    """What the job actually gets: its own `permissions:`, else the workflow's.

    A job-level block **replaces** the workflow-level one rather than merging
    with it, so reading only the top of the file would report a grant the job
    does not have.
    """
    job = (workflow.get("jobs") or {}).get(job_name)
    if isinstance(job, dict) and "permissions" in job:
        return job["permissions"]
    return workflow.get("permissions")


def test_the_discovery_still_finds_the_workflows() -> None:
    """A floor, so a broken discovery cannot make every check below vacuous.

    If the glob or the pytest pattern ever stops matching, the parametrized
    assertions collapse to zero cases and this file goes green while checking
    nothing — the vacuous-pass shape this repo has now hit repeatedly
    (AGENTS.md:67's missing test, W4's unsatisfiable proxy, the #404 guard
    parser). Assert there is real data to look at.
    """
    assert len(_workflow_files()) >= 2, (
        f"only {len(_workflow_files())} workflow files found under "
        f"{WORKFLOW_DIR.relative_to(REPO_ROOT)} (ci.yml and release.yml existed "
        "at the time of writing). The discovery has narrowed."
    )
    steps = _pytest_steps()
    assert len(steps) >= 2, (
        f"only {len(steps)} pytest-running steps detected (2 at the time of "
        "writing: ci.yml's 'Run tests' and release.yml's 'Test gate'). The "
        "detection has narrowed and the GH_TOKEN rule is now guarding less "
        "than it claims."
    )


@pytest.mark.parametrize(
    ("run", "is_a_run"),
    [
        ("uv run pytest -q", True),
        ("pytest", True),
        ("python -m pytest tests/", True),
        ("python3 -m pytest -q", True),
        (".venv/bin/pytest -x", True),
        ("set +e\nuv run pytest -q\ncode=$?", True),  # ci.yml's actual shape
        ("uv sync --all-extras --dev && uv run pytest", True),
        # ── A flag between the wrapper and the runner (PR #446, REV) ──────────
        # Every one of these was silently undetected: zero pytest steps found,
        # no assertion fired, suite green. `--frozen` in particular is a likely
        # spelling in a uv-managed repo, so this was #444 one flag away from
        # coming straight back.
        ("uv run --frozen pytest -q", True),
        ("uv run --no-sync pytest", True),
        # The three below also defeat the obvious patch (skip `-` tokens too):
        # each breaks on the flag's VALUE, which is a bare word.
        ("uv run --python 3.13 pytest", True),
        ("python -X dev -m pytest", True),
        ("timeout 600 uv run pytest", True),
        ("nice -n 10 pytest", True),
        # A quoted path to the runner — free to support, and `echo "pytest"`
        # stays False because `echo` is still the command.
        ('"/opt/venv/bin/pytest" -q', True),
        ("poetry run pytest -q", True),
        # Both of these are real lines in ci.yml's Phase-0 fallback, and a
        # bare-word `\bpytest\b` search counted both. Installing the runner is
        # not running it, and neither is saying so out loud.
        ("uv venv\nuv pip install pytest", False),
        (
            'echo "No pyproject.toml yet (Phase 0) — installing pytest standalone."',
            False,
        ),
        ("pip install pytest pytest-cov", False),
        ("uv add pytest", False),
        # A flag before the package must not turn an install into a run — the
        # permissiveness added above has to stop at the installer verbs.
        ("uv add --dev pytest", False),
        ("uv pip install --upgrade pytest", False),
        ('echo "pytest"', False),
        ("uv sync --all-extras --dev", False),
        ("echo hi", False),
        # Prose about the runner is not the runner. A grep-shaped check counts
        # this; that is the whole difference between reading and matching.
        ("# remember to run pytest locally\nuv build", False),
    ],
)
def test_the_pytest_detection_knows_a_run_from_an_install(
    run: str, is_a_run: bool
) -> None:
    """Every assertion in this file rests on this judgement, so pin it directly.

    If `runs_pytest` narrows, the parametrized GH_TOKEN check below silently
    collapses to fewer cases — a check guarding less while still reporting green,
    which is the failure this repo keeps re-finding. The floor in
    `test_the_discovery_still_finds_the_workflows` catches a total collapse; these
    cases catch a partial one.
    """
    assert runs_pytest(run) is is_a_run


@pytest.mark.parametrize("path", _workflow_files(), ids=lambda p: p.name)
def test_a_workflow_that_mentions_pytest_yields_a_detected_step(path: Path) -> None:
    """The structural backstop for an unrecognised spelling (PR #446).

    The floor in `test_the_discovery_still_finds_the_workflows` only catches a
    *total* collapse: ci.yml and release.yml hold it at 2, so a third workflow
    written as `uv run --frozen pytest -q` contributed zero detected steps and
    nothing complained. That is how the blocker on this PR stayed invisible.

    This closes the gap from the other side. If any `run:` block in a workflow
    contains the word at all, `runs_pytest` must recognise at least one step in
    that file — so an unfamiliar spelling produces a red test naming the file
    rather than one fewer parametrized case that nobody counts.

    ci.yml satisfies this even though two of its pytest mentions are deliberately
    NOT runs (`uv pip install pytest`, and an echo saying so) — its 'Run tests'
    step is detected, which is all this asks for.
    """
    workflow = _load(path)
    mentions = [
        step.get("name") or "unnamed"
        for job in (workflow.get("jobs") or {}).values()
        for step in _steps(job)
        if isinstance(step.get("run"), str)
        and "pytest" in _SHELL_COMMENT.sub("", step["run"])
    ]
    if not mentions:
        pytest.skip(f"{path.name} never mentions pytest in a run: block")
    detected = [label for name, label, _, _ in _pytest_steps() if name == path.name]
    assert detected, (
        f"{path.name} mentions pytest in {mentions} but runs_pytest() recognised "
        "no step in it, so this workflow contributes NOTHING to the GH_TOKEN "
        "check — it drops out of the parametrization silently.\n\n"
        "Either it genuinely only installs or echoes the word (say so in a "
        "comment and add the case to test_the_pytest_detection_knows_a_run_from_"
        "an_install), or it invokes the suite through a spelling runs_pytest "
        "does not know — which is the PR #446 defect returning. Teach the "
        "function the spelling; do not delete this assertion."
    )


@pytest.mark.parametrize(
    ("label", "visible"),
    [(label, visible) for _, label, _, visible in _pytest_steps()],
    ids=[label for _, label, _, _ in _pytest_steps()],
)
def test_every_workflow_that_runs_pytest_sets_gh_token(
    label: str, visible: dict[str, Any]
) -> None:
    """The suite asks GitHub about issue state; unauthenticated, it fails the build.

    `test_roadmap_truthfulness.py` deliberately does not skip under
    `GITHUB_ACTIONS=true` — a skip there would mean roadmap.html is unenforced
    and the build says nothing about it. The consequence is that any workflow
    running the suite must hand it a token, and `release.yml` did not.
    """
    assert "GH_TOKEN" in visible, (
        f"{label} runs pytest but no GH_TOKEN is in scope for it.\n\n"
        "test_roadmap_truthfulness.py fails (does not skip) when GITHUB_ACTIONS=true "
        "and `gh` cannot read issue state, so this step will go red and take the "
        "whole workflow with it. Add `env: {GH_TOKEN: ${{ github.token }}}` to the "
        "step, the job, or the workflow — any of the three satisfies this check — "
        "and grant the job `issues: read`. This is #444."
    )
    token = visible["GH_TOKEN"]
    assert isinstance(token, str) and token.strip(), (
        f"{label} declares GH_TOKEN but its value is empty. An empty token "
        "authenticates nothing and fails exactly like an absent one."
    )


def test_the_release_workflow_requests_issues_read() -> None:
    """A token with no `issues: read` is a token that cannot answer the question.

    The default `GITHUB_TOKEN` carries contents+metadata only, so `gh issue list`
    returns nothing readable and the roadmap check fails the same way it does with
    no token at all — which is how #408 found it in `ci.yml`. Granting the token
    without the scope would look fixed and behave broken.
    """
    workflow = _load(WORKFLOW_DIR / "release.yml")
    jobs = workflow.get("jobs") or {}
    assert jobs, "release.yml declares no jobs"

    publishers = 0
    for job_name, job in jobs.items():
        permissions = _effective_permissions(workflow, job_name)
        assert isinstance(permissions, dict), (
            f"release.yml job '{job_name}' has no `permissions:` mapping in scope "
            f"(found {permissions!r}). Every release job needs an explicit one."
        )
        steps = job.get("steps") or []
        runs = " ".join(str(step.get("run", "")) for step in steps)
        uses = " ".join(str(step.get("uses", "")) for step in steps)
        if "pytest" in runs:
            assert permissions.get("issues") in {"read", "write"}, (
                f"release.yml job '{job_name}' runs pytest but does not request "
                f"issues:read (permissions: {permissions}). Its Test gate runs "
                "test_roadmap_truthfulness.py, which reads open-issue state."
            )
        if "gh release create" in runs:
            publishers += 1
            assert permissions.get("contents") == "write", (
                f"release.yml job '{job_name}' runs `gh release create`, which needs "
                f"contents:write (permissions: {permissions})."
            )
        if "actions/checkout" in uses or "pytest" in runs:
            # The job that runs repository code must not hold the write token:
            # that is why build and publish are separate jobs.
            assert permissions.get("contents") != "write", (
                f"release.yml job '{job_name}' checks out or runs repository code "
                f"with contents:write (permissions: {permissions}). Keep the write "
                "token in a publish job that runs no repository code."
            )
    assert publishers == 1, (
        f"release.yml should have exactly one job running `gh release create`, found {publishers}."
    )


def _requires_python() -> SpecifierSet:
    with (REPO_ROOT / "pyproject.toml").open("rb") as handle:
        raw = tomllib.load(handle)["project"]["requires-python"]
    return SpecifierSet(raw)


def _installed_pythons() -> list[tuple[str, str]]:
    """(label, version) for every `uv python install X.Y` across all workflows."""
    found: list[tuple[str, str]] = []
    for path in _workflow_files():
        workflow = _load(path)
        for job_name, job in (workflow.get("jobs") or {}).items():
            for index, step in enumerate(_steps(job)):
                run = step.get("run")
                if not isinstance(run, str):
                    continue
                for match in _UV_PYTHON_INSTALL.finditer(run):
                    label = (
                        f"{path.name}:{job_name}:{step.get('name') or f'step {index}'}"
                    )
                    found.append((label, match.group(1)))
    return found


#: The only claim in this file that is a *self-description* in the marker's
#: sense — pyproject states a supported interpreter and CI must still be using
#: one. The rest are configuration invariants, and the shell-parsing cases are
#: unit tests; marking the whole module would make
#: `pytest -m self_description --co -q` answer "which claims do we check?" with
#: thirteen parsing fixtures.
@pytest.mark.self_description
def test_workflow_python_version_satisfies_requires_python() -> None:
    """An interpreter the project does not support is a build that proves nothing.

    `release.yml` installed 3.12 against `requires-python = ">=3.13"`. `uv sync`
    most likely self-healed by fetching 3.13 anyway, so the visible cost was a
    wasted download — but "most likely" is the whole problem: that path had not
    run since `50f6e97` raised the floor, so nobody knew.

    The specifier is **resolved**, not compared to the literal `"3.13"`. A
    hardcoded string would keep passing after the next bump while checking a
    number nothing uses any more.
    """
    specifier = _requires_python()
    installed = _installed_pythons()
    assert len(installed) >= 3, (
        f"only {len(installed)} `uv python install` lines found (3 at the time of "
        "writing: ci.yml's two jobs and release.yml). The pattern has narrowed "
        "and this check now covers less than it claims."
    )
    wrong = [
        (label, version)
        for label, version in installed
        if not specifier.contains(Version(version))
    ]
    assert not wrong, (
        f"these workflow steps install a Python that does not satisfy "
        f"requires-python = '{specifier}': {wrong}\n\n"
        "Either raise the workflow's interpreter or lower the floor in "
        "pyproject.toml — but they must agree, or CI is not testing what ships."
    )


# No `test_no_unrelated_modifications` scope guard is added here, deliberately.
# ADR-0008 measured the model on 2026-08-05: 27 guards, 4,547 allowlist entries,
# **94.9% of them redundant copies**, the largest permitting 70% of the tree — and
# decided a guard is a per-PR artifact retired by its own `rrr`. Adding a 28th
# would grow exactly the number that ADR is about, and this PR's surface (one
# workflow, one test file) is small enough to read in the diff. The intersecting
# existing guards are updated per AGENTS.md:61.
