"""MAW (Multi-Agent Workflow) OS — controller package.

Public surface: the pure decision core, the pure mission verify/sign core (the
security spine), the pure mission-template core (scope-fenced ``steps`` built
from data), and — as of P-BRAIN v1 (#151) — the thin impure orchestrator that
drives the supervised loop (reader / dispatcher / ``run_once`` / ``drive``).
As of P-BRAIN v2 (#166) the dispatcher SIGNS each mission with the operator key
and dispatches a verify-first body (``render_signed``); the agent verifies the
operator signature before acting (verify-then-act).
As of P5 (#346) a lightweight HMAC-SHA256 signing complement is available in
:mod:`bst_coffee.maw.signing` (``sign_dispatch`` / ``verify_dispatch``) for
contexts where Ed25519 key provisioning is impractical (ADR-0004).
"""

from bst_coffee import __version__
from bst_coffee.maw.controller import Action, MawState, next_action
from bst_coffee.maw.interrupts import (
    ActionRequest,
    GateContext,
    Interrupt,
    InterruptConfig,
    InterruptParseError,
    Resolution,
    a2a_state,
    action_hash,
    apply_resolution,
    interrupt_for,
    json_schema,
    parse_interrupt,
    parse_resolution,
    render_comment,
)
from bst_coffee.maw.mailbox import (
    MARKER_VERSION,
    Message,
    format_message,
    parse_inbox,
)
from bst_coffee.maw.mission import (
    MissionEnvelope,
    MissionVerdict,
    canonical_bytes,
    sign_mission,
    verify_mission,
)
from bst_coffee.maw.orchestrator import (
    ROUTING_KINDS,
    Dispatcher,
    GitHubMailbox,
    GitHubReader,
    Reader,
    TmuxDispatcher,
    build_state,
    drive,
    run_once,
)
from bst_coffee.maw.signing import sign_dispatch, verify_dispatch
from bst_coffee.maw.status import IssueStatus, render_board, summarize
from bst_coffee.maw.templates import (
    ROLES,
    MissionSpec,
    render,
    render_signed,
    template_for,
)

__all__ = [
    "__version__",
    "Action",
    "MawState",
    "next_action",
    "Message",
    "format_message",
    "parse_inbox",
    "MARKER_VERSION",
    "MissionEnvelope",
    "MissionVerdict",
    "canonical_bytes",
    "sign_mission",
    "verify_mission",
    "sign_dispatch",
    "verify_dispatch",
    "ROLES",
    "MissionSpec",
    "render",
    "render_signed",
    "template_for",
    "ActionRequest",
    "GateContext",
    "Interrupt",
    "InterruptConfig",
    "InterruptParseError",
    "Resolution",
    "a2a_state",
    "action_hash",
    "apply_resolution",
    "interrupt_for",
    "json_schema",
    "parse_interrupt",
    "parse_resolution",
    "render_comment",
    "ROUTING_KINDS",
    "Reader",
    "Dispatcher",
    "GitHubReader",
    "GitHubMailbox",
    "TmuxDispatcher",
    "build_state",
    "run_once",
    "drive",
    "IssueStatus",
    "summarize",
    "render_board",
]
