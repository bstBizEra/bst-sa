"""MAW (Multi-Agent Workflow) OS — controller package.

Public surface: the pure decision core, the pure mission verify/sign core (the
security spine), and the pure mission-template core (scope-fenced ``steps`` built
from data). The IO shell (state reader / dispatcher / nonce-replay tracking)
lands in separate issues and is intentionally absent here.
"""

from bst_coffee.maw.controller import Action, MawState, next_action
from bst_coffee.maw.mission import (
    MissionEnvelope,
    MissionVerdict,
    canonical_bytes,
    sign_mission,
    verify_mission,
)
from bst_coffee.maw.templates import ROLES, MissionSpec, render, template_for

__all__ = [
    "Action",
    "MawState",
    "next_action",
    "MissionEnvelope",
    "MissionVerdict",
    "canonical_bytes",
    "sign_mission",
    "verify_mission",
    "ROLES",
    "MissionSpec",
    "render",
    "template_for",
]
