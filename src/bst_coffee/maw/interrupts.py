"""Typed interrupt schema for the MAW human gates — M-GATE-1 (bstGitea issue 2).

PURE: no IO, no clock, no randomness. Schema derived from agent-inbox
``HumanInterrupt``/``HumanResponse``; state vocabulary aligned with the A2A
task lifecycle. This module maps schema in -> decision out and never
auto-resolves — with no human-authored :class:`Resolution` value there is
nothing to apply. All IO (posting, reading, author identity) lives in the
orchestrator shell. Wire format: canonical JSON — sorted keys, compact
separators, UTF-8, floats rejected. ``json_schema()`` is the single source the
M-BPRO-1 TRANSFER-002 note embeds verbatim.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any, Literal

from bst_coffee.maw.controller import Action

GateKind = Literal["await_approval", "await_merge"]
A2AState = Literal[
    "submitted", "working", "input-required", "completed", "failed", "canceled"
]
ResolutionKind = Literal["accept", "edit", "response", "ignore"]
GateOutcome = Literal["approved", "approved_amended", "feedback", "ignored"]

_GATES = ("await_approval", "await_merge")
_A2A_STATES = (
    "submitted",
    "working",
    "input-required",
    "completed",
    "failed",
    "canceled",
)
_RESOLUTION_KINDS = ("accept", "edit", "response", "ignore")
_HASH_RE = re.compile(r"^[0-9a-f]{64}$")

# Machine markers (REV finding 5 on issue 5, applied to ourselves: absence is
# an ordinary comment, presence with a bad payload is LOUD — never silent).
INTERRUPT_MARKER_RE = re.compile(r"<!-- maw:interrupt v1 id=([0-9a-f]{64}) -->")
RESOLUTION_MARKER_RE = re.compile(r"<!-- maw:resolution v1 id=([0-9a-f]{64}) -->")
_JSON_BLOCK_RE = re.compile(r"```json\n(.*?)\n```", re.DOTALL)

# A2A alignment — total over the controller kind set (the totality test
# enumerates Action kinds from the controller source, so a NEW controller kind
# breaks the test, not production). The HALT sentinel is shell-side and reports
# "canceled" there; it is not a controller kind.
_A2A_OF_KIND: dict[str, A2AState] = {
    "route_plan": "working",
    "route_build": "working",
    "route_review": "working",
    "route_fix": "working",
    "await_ci": "working",
    "await_approval": "input-required",
    "await_merge": "input-required",
    "done": "completed",
}


class InterruptParseError(ValueError):
    """A marker-carrying comment whose JSON payload is missing or invalid."""


def canonical_json(obj: object) -> str:
    """Canonical wire serialization: sorted keys, compact, floats rejected."""
    _reject_floats(obj)
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _reject_floats(obj: object) -> None:
    if isinstance(obj, float):
        raise ValueError("floats are not permitted in the wire format")
    if isinstance(obj, dict):
        for key, value in obj.items():
            _reject_floats(key)
            _reject_floats(value)
    elif isinstance(obj, (list, tuple)):
        for value in obj:
            _reject_floats(value)


def _str_map(name: str, value: object) -> None:
    if not isinstance(value, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in value.items()
    ):
        raise ValueError(f"{name} must be a dict[str, str]")


@dataclass(frozen=True)
class ActionRequest:
    """The exact action a human is asked to authorize (namespaced verb + args)."""

    action: str
    args: dict[str, str]

    def __post_init__(self) -> None:
        if not self.action or not isinstance(self.action, str):
            raise ValueError("action must be a non-empty string")
        _str_map("args", self.args)


def action_hash(request: ActionRequest) -> str:
    """sha256 hex of the canonical JSON — an edit produces a NEW hash, so a
    prior accept is bound to the old hash and cannot authorize the amendment
    (byte-for-byte the bPro §15.3 semantics; the T2 keystone)."""
    payload = {"action": request.action, "args": request.args}
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class InterruptConfig:
    """Which resolution kinds this interrupt accepts (HumanInterrupt flags)."""

    allow_accept: bool
    allow_edit: bool
    allow_respond: bool
    allow_ignore: bool


@dataclass(frozen=True)
class Interrupt:
    """One open human gate, rendered as a structured comment. ``id`` IS the
    action hash — validated at construction, so a corrupt id cannot exist."""

    id: str
    gate: GateKind
    state: A2AState
    action_request: ActionRequest
    config: InterruptConfig
    description: str

    def __post_init__(self) -> None:
        if self.gate not in _GATES:
            raise ValueError(f"gate must be one of {_GATES}, got {self.gate!r}")
        if self.state not in _A2A_STATES:
            raise ValueError(f"state must be one of {_A2A_STATES}, got {self.state!r}")
        if "\n" in self.description:
            raise ValueError("description must be single-line")
        if self.id != action_hash(self.action_request):
            raise ValueError("id must equal action_hash(action_request)")


@dataclass(frozen=True)
class Resolution:
    """A human's typed answer. The exactly-one payload invariant is enforced at
    construction — a malformed resolution cannot exist as a value."""

    interrupt_id: str
    kind: ResolutionKind
    edited_args: dict[str, str] | None = None
    response: str | None = None

    def __post_init__(self) -> None:
        if not _HASH_RE.match(self.interrupt_id or ""):
            raise ValueError("interrupt_id must be a sha256 hex digest")
        if self.kind not in _RESOLUTION_KINDS:
            raise ValueError(f"kind must be one of {_RESOLUTION_KINDS}")
        if self.kind == "edit":
            if self.edited_args is None or self.response is not None:
                raise ValueError("edit carries edited_args only")
            _str_map("edited_args", self.edited_args)
        elif self.kind == "response":
            if self.response is None or self.edited_args is not None:
                raise ValueError("response carries response only")
            if not isinstance(self.response, str):
                raise ValueError("response must be a string")
        elif self.edited_args is not None or self.response is not None:
            raise ValueError(f"{self.kind} carries no payload")


@dataclass(frozen=True)
class GateContext:
    """Shell-supplied context for building a gate's ActionRequest."""

    issue: int
    plan_comment_id: int | None = None
    pr: int | None = None
    head_sha: str | None = None


def interrupt_for(action: Action, ctx: GateContext) -> Interrupt | None:
    """Map a controller action to its typed interrupt; ``None`` for non-human
    kinds (``await_ci`` is A2A ``working``, not ``input-required``)."""
    if action.kind == "await_approval":
        request = ActionRequest(
            "maw.plan.approve",
            {
                "issue": str(ctx.issue),
                "plan_comment_id": ""
                if ctx.plan_comment_id is None
                else str(ctx.plan_comment_id),
            },
        )
        config = InterruptConfig(
            allow_accept=True, allow_edit=True, allow_respond=True, allow_ignore=True
        )
        description = (
            f"Approve the ARCHI plan on issue {ctx.issue} "
            "(accept = +1; edit = +1 with binding amendment)"
        )
    elif action.kind == "await_merge":
        # edit is OFF: a merge is binary on an exact sha — amending means a new
        # commit, which changes head_sha and therefore the hash. accept is a
        # RECORD, never a command: no controller kind routes a merge.
        request = ActionRequest(
            "maw.pr.merge",
            {
                "issue": str(ctx.issue),
                "pr": "" if ctx.pr is None else str(ctx.pr),
                "head_sha": ctx.head_sha or "",
            },
        )
        config = InterruptConfig(
            allow_accept=True, allow_edit=False, allow_respond=True, allow_ignore=True
        )
        description = (
            f"Record the merge decision for PR {ctx.pr} on issue {ctx.issue} "
            "(the human performs the merge)"
        )
    else:
        return None
    gate: GateKind = action.kind  # type: ignore[assignment]  # both branches above
    return Interrupt(
        id=action_hash(request),
        gate=gate,
        state="input-required",
        action_request=request,
        config=config,
        description=description,
    )


def a2a_state(kind: str) -> A2AState:
    """A2A lifecycle state for a controller kind; loud on an unknown kind."""
    try:
        return _A2A_OF_KIND[kind]
    except KeyError:
        raise ValueError(f"unknown controller kind: {kind!r}") from None


def render_comment(interrupt: Interrupt) -> str:
    """Comment body: human header + canonical JSON block + machine marker."""
    payload = {
        "id": interrupt.id,
        "gate": interrupt.gate,
        "state": interrupt.state,
        "action_request": {
            "action": interrupt.action_request.action,
            "args": interrupt.action_request.args,
        },
        "config": {
            "allow_accept": interrupt.config.allow_accept,
            "allow_edit": interrupt.config.allow_edit,
            "allow_respond": interrupt.config.allow_respond,
            "allow_ignore": interrupt.config.allow_ignore,
        },
        "description": interrupt.description,
    }
    return (
        f"**WAITING-FOR-HUMAN** — {interrupt.description}\n\n"
        "```json\n" + canonical_json(payload) + "\n```\n\n"
        f"<!-- maw:interrupt v1 id={interrupt.id} -->"
    )


def _payload_of(body: str) -> dict[str, Any]:
    block = _JSON_BLOCK_RE.search(body)
    if block is None:
        raise InterruptParseError("marker present but JSON block missing")
    try:
        data = json.loads(block.group(1))
    except ValueError as exc:
        raise InterruptParseError(f"invalid JSON payload: {exc}") from exc
    if not isinstance(data, dict):
        raise InterruptParseError("payload must be a JSON object")
    return data


def parse_interrupt(body: str) -> Interrupt | None:
    """``None`` when no marker (an ordinary comment — never an error); raises
    :class:`InterruptParseError` on a marker with a bad payload (loud)."""
    marker = INTERRUPT_MARKER_RE.search(body)
    if marker is None:
        return None
    data = _payload_of(body)
    try:
        request = data["action_request"]
        config = data["config"]
        interrupt = Interrupt(
            id=str(data["id"]),
            gate=data["gate"],
            state=data["state"],
            action_request=ActionRequest(request["action"], request["args"]),
            config=InterruptConfig(
                allow_accept=config["allow_accept"],
                allow_edit=config["allow_edit"],
                allow_respond=config["allow_respond"],
                allow_ignore=config["allow_ignore"],
            ),
            description=str(data["description"]),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise InterruptParseError(f"malformed interrupt payload: {exc}") from exc
    if interrupt.id != marker.group(1):
        raise InterruptParseError("marker id does not match payload id")
    return interrupt


def parse_resolution(body: str) -> Resolution | None:
    """``None`` when no marker; :class:`InterruptParseError` on a bad payload."""
    marker = RESOLUTION_MARKER_RE.search(body)
    if marker is None:
        return None
    data = _payload_of(body)
    try:
        resolution = Resolution(
            interrupt_id=str(data["interrupt_id"]),
            kind=data["kind"],
            edited_args=data.get("edited_args"),
            response=data.get("response"),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise InterruptParseError(f"malformed resolution payload: {exc}") from exc
    if resolution.interrupt_id != marker.group(1):
        raise InterruptParseError("marker id does not match payload interrupt_id")
    return resolution


def apply_resolution(interrupt: Interrupt, resolution: Resolution) -> GateOutcome:
    """Pure decision — never IO, never auto-resolves. Raises on a stale hash or
    a kind the interrupt's config does not allow."""
    if resolution.interrupt_id != interrupt.id:
        raise ValueError("stale resolution: interrupt_id != the open interrupt's id")
    allowed = {
        "accept": interrupt.config.allow_accept,
        "edit": interrupt.config.allow_edit,
        "response": interrupt.config.allow_respond,
        "ignore": interrupt.config.allow_ignore,
    }
    if not allowed[resolution.kind]:
        raise ValueError(f"resolution kind {resolution.kind!r} not allowed here")
    outcome: dict[str, GateOutcome] = {
        "accept": "approved",
        "edit": "approved_amended",
        "response": "feedback",
        "ignore": "ignored",
    }
    return outcome[resolution.kind]


def json_schema() -> dict[str, Any]:
    """Hand-maintained JSON Schema of the wire format — the single source
    TRANSFER-002 embeds; pinned by tests validating the canonical examples."""
    hash_str = {"type": "string", "pattern": "^[0-9a-f]{64}$"}
    str_map = {"type": "object", "additionalProperties": {"type": "string"}}
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://bst-sa.github.io/maw/interrupts/v1",
        "$defs": {
            "interrupt": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "id",
                    "gate",
                    "state",
                    "action_request",
                    "config",
                    "description",
                ],
                "properties": {
                    "id": hash_str,
                    "gate": {"enum": list(_GATES)},
                    "state": {"enum": list(_A2A_STATES)},
                    "action_request": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["action", "args"],
                        "properties": {"action": {"type": "string"}, "args": str_map},
                    },
                    "config": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": [
                            "allow_accept",
                            "allow_edit",
                            "allow_respond",
                            "allow_ignore",
                        ],
                        "properties": {
                            "allow_accept": {"type": "boolean"},
                            "allow_edit": {"type": "boolean"},
                            "allow_respond": {"type": "boolean"},
                            "allow_ignore": {"type": "boolean"},
                        },
                    },
                    "description": {"type": "string"},
                },
            },
            "resolution": {
                "type": "object",
                "additionalProperties": False,
                "required": ["interrupt_id", "kind"],
                "properties": {
                    "interrupt_id": hash_str,
                    "kind": {"enum": list(_RESOLUTION_KINDS)},
                    "edited_args": {"oneOf": [str_map, {"type": "null"}]},
                    "response": {"type": ["string", "null"]},
                },
            },
        },
    }
