"""M-LOOP-1 acceptance evals (issue #6) — D4 applied to the mission that introduces it.

Three evals approved in the ARCHI plan: the schema requires evals, the
`mission_evals` marker is registered, and the three role templates carry the
new eval-first sections.
"""

from __future__ import annotations

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
TEMPLATES_DIR = REPO_ROOT / "knowledge" / "missions" / "templates"


@pytest.mark.mission_evals
def test_schema_requires_evals() -> None:
    """mission-schema.yaml lists `evals` as a required field."""
    schema_text = (TEMPLATES_DIR / "mission-schema.yaml").read_text(encoding="utf-8")
    assert "- evals" in schema_text


@pytest.mark.mission_evals
def test_mission_evals_marker_registered() -> None:
    """The mission_evals marker is registered so `-m mission_evals` never silently no-ops."""
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "mission_evals:" in pyproject


@pytest.mark.mission_evals
def test_templates_carry_eval_first_sections() -> None:
    """All three role templates carry their D4/D5 eval-first deltas."""
    archi = (TEMPLATES_DIR / "archi-plan.md").read_text(encoding="utf-8")
    assert "## Acceptance evals" in archi
    assert "## Product review recipe" in archi

    engin = (TEMPLATES_DIR / "engin-build.md").read_text(encoding="utf-8")
    assert "-m mission_evals" in engin
    assert "Return-to-plan" in engin

    rev = (TEMPLATES_DIR / "rev-review.md").read_text(encoding="utf-8")
    assert "re-runs the mission evals" in rev
    assert "exit code" in rev
