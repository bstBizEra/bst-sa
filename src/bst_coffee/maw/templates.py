"""Pure mission-template core for the MAW fenced loop.

P0 (:mod:`bst_coffee.maw.mission`) signs a mission's ``steps`` so an agent can
verify operator authorship before acting; P1 (:mod:`bst_coffee.maw.controller`)
decides which seat to route. This P2 module supplies the *content* discipline:
it turns a structured :class:`MissionSpec` into the plain-text ``steps`` body
that P0 signs, so a mission's scope fence and gate-behavior reminders are **built
from data**, not freehand coach prose that drifts (the pilot's review wandered
into tmux probing — exactly the drift a fenced template exists to prevent).

It is PURE: no IO, no shelling out, no network, no clock. :func:`render` is a
total, deterministic function from a :class:`MissionSpec` to a string — the same
spec always renders byte-identically — and its output drops straight into a P0
:class:`~bst_coffee.maw.mission.MissionEnvelope` ``steps`` field to be signed
(no structural coupling beyond "it's a string"). The per-task step *content* is
the caller's to supply via :func:`template_for`'s return (or
``dataclasses.replace``); this module owns **structure + fences**.

The standard gate-behavior reminders (:data:`_GATE_BEHAVIOR`) are the L0 fence
rules that bind every seat — granted prefixes only, no leading ``cd``,
``--body-file`` for URL/multi-line bodies, ``git grep`` not bare ``grep`` —
emitted by :func:`render` in every spec's preamble, so the fence that constrains
the agents becomes a tested invariant. Each role also carries exactly one
**sacred-gate marker** (:data:`_SACRED_GATE`) mirroring the human gates the
controller never auto-resolves: the architect STOPs for the +1, the engineer
switches its seat off before merge, the reviewer posts a comment verdict and
never merges.
"""

from __future__ import annotations

from dataclasses import dataclass

# The three workflow seats, matching the controller / AGENTS roster.
ROLES = ("architect", "engineer", "reviewer")

# The L0 fence rules that bind every seat, baked in as data and emitted in every
# render's preamble. These are the recurring gate frictions (no leading ``cd`` /
# ``--body-file`` / ``git grep`` / granted prefixes only) encoded once, so the
# constraint that shapes the work is also a tested invariant of the templates.
_GATE_BEHAVIOR: tuple[str, ...] = (
    "granted prefixes only (git / gh / uv run / python3) — no other executables",
    "no leading `cd` — use absolute paths or `git -C <path>`",
    "`--body-file` for any URL or multi-line body — never inline it",
    "`git grep`, never bare `grep`",
)

# Canonical role banner (first rendered line) per AGENTS.md § Comment signatures.
# The emoji + ROLE (agent-N) form is what provenance tooling scans for; the
# trailer (`<!-- agent: role -->`) is the matching last line that build_state
# keys ``archi_plan_posted`` off of.
_ROLE_BANNER: dict[str, str] = {
    "architect": "🧠 **ARCHI (agent-1)**",
    "engineer": "🔧 **ENGIN (agent-2)**",
    "reviewer": "🔎 **REV (agent-3)**",
}

# One sacred human gate per role — mirrors the controller's ``await_approval`` /
# ``await_merge`` gates that NEVER auto-resolve. Rendered as the ⏸️ marker line.
_SACRED_GATE: dict[str, str] = {
    "architect": "STOP — post the plan and await the human +1 before any code.",
    "engineer": "switch this seat OFF before the PR is merged — never self-merge.",
    "reviewer": "post the verdict as a PR comment — never merge (merge is a human gate).",
}

# Canonical per-role scope fence (role-specific, parameterized by issue) — the
# "stay in your lane" boundary, distinct from the shared gate-behavior reminders.
_ROLE_SCOPE: dict[str, tuple[str, ...]] = {
    "architect": (
        "plan only — write NO code this run",
        "scope is the issue as filed; do not widen it",
    ),
    "engineer": (
        "implement the issue only — follow the approved plan exactly",
        "no probing outside the task (no tmux / sibling-seat inspection)",
    ),
    "reviewer": (
        "review this PR against the plan only",
        "comment a verdict — take no write action on the branch",
    ),
}

# Canonical per-role step structure. Per-task content may be swapped by the
# caller (``dataclasses.replace(spec, steps=...)``); these are the default spine.
_ROLE_STEPS: dict[str, tuple[str, ...]] = {
    "architect": (
        "Restate the problem and the scope boundary in one paragraph.",
        "Propose the surface to build (types, functions, signatures).",
        "List acceptance criteria and the tests that prove each one.",
        "State the version tier (major / minor / patch) per the Version Policy.",
        "Post the plan as an issue comment, then STOP for the human +1.",
    ),
    "engineer": (
        "Fetch origin and create the feature branch from origin/main.",
        "Implement the approved surface — no scope drift beyond the plan.",
        "Add the planned tests; keep new pure modules pure.",
        "Bump the version and CHANGELOG per the approved tier.",
        "Update every scope guard in one pass (git diff origin/main --name-only).",
        "Run the suite green, then commit, push, and open the PR.",
    ),
    "reviewer": (
        "Read the diff against the plan's acceptance criteria.",
        "Check the scope guard covers every changed file.",
        "Verify the tests actually prove the criteria, not merely pass.",
        "Confirm the version tier and CHANGELOG match the change.",
        "Post the verdict as a PR comment — never merge.",
    ),
}


@dataclass(frozen=True)
class MissionSpec:
    """A structured, scope-fenced mission ready to render into signable ``steps``.

    ``role`` is one of :data:`ROLES`. ``issue`` / ``pr`` identify the target
    (``pr`` is ``None`` until a PR exists). ``scope_fence`` is the role-specific
    "stay in your lane" boundary; ``steps`` is the ordered work. The shared
    gate-behavior reminders and the role's sacred-gate marker are added by
    :func:`render` from the role, so every rendered spec carries them.
    """

    role: str
    issue: int
    pr: int | None
    scope_fence: tuple[str, ...]
    steps: tuple[str, ...]


def render(spec: MissionSpec) -> str:
    """Render ``spec`` to a deterministic plain-text mission body.

    Structure: canonical role banner (first line) + inline target → scope-discipline
    preamble (the standard gate-behavior reminders followed by the spec's own scope
    fence) → numbered steps → the role's ``⏸️`` sacred-gate marker → the
    ``<!-- agent: role -->`` trailer (last line). The same spec always yields a
    byte-identical string (no clock, no ordering nondeterminism), and the result is
    valid as a P0 ``MissionEnvelope.steps`` field. An unknown role renders with a
    fallback banner and no sacred-gate marker — :func:`render` never raises.
    """
    target = f"issue #{spec.issue}"
    if spec.pr is not None:
        target += f" · PR #{spec.pr}"

    banner = _ROLE_BANNER.get(spec.role, f"**{spec.role.upper()}**")
    lines: list[str] = [f"{banner} — {target}", ""]

    lines.append("Scope discipline — gate-fenced, do not drift:")
    for fence in _GATE_BEHAVIOR:
        lines.append(f"  - {fence}")
    for fence in spec.scope_fence:
        lines.append(f"  - {fence}")
    lines.append("")

    lines.append("Steps:")
    for index, step in enumerate(spec.steps, start=1):
        lines.append(f"  {index}. {step}")
    lines.append("")

    marker = _SACRED_GATE.get(spec.role)
    if marker is not None:
        lines.append(f"⏸️ {marker}")
    lines.append(f"<!-- agent: {spec.role} -->")

    return "\n".join(lines)


def template_for(role: str, issue: int, pr: int | None = None) -> MissionSpec:
    """Build the canonical :class:`MissionSpec` for one of the three seats.

    ``role`` must be one of :data:`ROLES`. The returned spec carries that role's
    scope fence and default step spine; rendering it adds the shared
    gate-behavior reminders and the role's sacred-gate marker. Per-task step
    content can be swapped afterwards with ``dataclasses.replace``.
    """
    if role not in ROLES:
        raise ValueError(f"unknown role {role!r}; expected one of {ROLES}")
    return MissionSpec(
        role=role,
        issue=issue,
        pr=pr,
        scope_fence=_ROLE_SCOPE[role],
        steps=_ROLE_STEPS[role],
    )
