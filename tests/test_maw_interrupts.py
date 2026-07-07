"""Tests for the typed interrupt schema (M-GATE-1, bstGitea issue 2)."""

from __future__ import annotations

import inspect
import re
from typing import Any

import pytest

import bst_coffee.maw.controller as controller_mod
from bst_coffee.maw.controller import Action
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
    canonical_json,
    interrupt_for,
    json_schema,
    parse_interrupt,
    parse_resolution,
    render_comment,
)

_CTX = GateContext(issue=2, plan_comment_id=21, pr=7, head_sha="abc123")


def _approval() -> Interrupt:
    interrupt = interrupt_for(Action("await_approval"), _CTX)
    assert interrupt is not None
    return interrupt


# --- exactly-one invariant ----------------------------------------------------


def test_exactly_one_payload_matrix() -> None:
    """All 4 kinds x 4 payload combos: only the schema-legal cells construct."""
    interrupt_id = _approval().id
    args = {"amendment": "fold REV findings"}
    for kind in ("accept", "edit", "response", "ignore"):
        for edited, response in [
            (None, None),
            (args, None),
            (None, "noted"),
            (args, "noted"),
        ]:
            legal = (
                (kind in ("accept", "ignore") and edited is None and response is None)
                or (kind == "edit" and edited is not None and response is None)
                or (kind == "response" and response is not None and edited is None)
            )
            if legal:
                Resolution(interrupt_id, kind, edited_args=edited, response=response)
            else:
                with pytest.raises(ValueError):
                    Resolution(
                        interrupt_id, kind, edited_args=edited, response=response
                    )


def test_unknown_kind_and_bad_id_rejected() -> None:
    with pytest.raises(ValueError):
        Resolution(_approval().id, "approve")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        Resolution("not-a-hash", "accept")


# --- action hash ----------------------------------------------------------------


def test_action_hash_deterministic_and_order_insensitive() -> None:
    a = ActionRequest("maw.plan.approve", {"issue": "2", "plan_comment_id": "21"})
    b = ActionRequest("maw.plan.approve", {"plan_comment_id": "21", "issue": "2"})
    assert action_hash(a) == action_hash(b)
    assert re.fullmatch(r"[0-9a-f]{64}", action_hash(a))


def test_edit_changes_hash() -> None:
    """An edit produces a NEW request whose hash differs — a prior accept is
    bound to the old hash and cannot authorize the amended action."""
    original = _approval()
    amended = ActionRequest(
        original.action_request.action,
        {**original.action_request.args, "amendment": "binding change"},
    )
    assert action_hash(amended) != original.id


def test_canonical_json_rejects_floats() -> None:
    with pytest.raises(ValueError):
        canonical_json({"x": 1.5})


def test_interrupt_id_must_match_hash_and_description_single_line() -> None:
    good = _approval()
    with pytest.raises(ValueError):
        Interrupt(
            "0" * 64, good.gate, good.state, good.action_request, good.config, "d"
        )
    with pytest.raises(ValueError):
        Interrupt(
            good.id, good.gate, good.state, good.action_request, good.config, "a\nb"
        )


# --- gate mapping (flag matrix) --------------------------------------------------


def test_await_approval_flags_all_allowed() -> None:
    interrupt = _approval()
    assert interrupt.gate == "await_approval"
    assert interrupt.state == "input-required"
    assert interrupt.action_request.action == "maw.plan.approve"
    assert interrupt.config == InterruptConfig(True, True, True, True)


def test_await_merge_flags_edit_off() -> None:
    interrupt = interrupt_for(Action("await_merge"), _CTX)
    assert interrupt is not None
    assert interrupt.action_request.action == "maw.pr.merge"
    assert interrupt.action_request.args["head_sha"] == "abc123"
    assert interrupt.config == InterruptConfig(
        allow_accept=True, allow_edit=False, allow_respond=True, allow_ignore=True
    )
    with pytest.raises(ValueError):  # edit not allowed on a merge gate
        apply_resolution(
            interrupt, Resolution(interrupt.id, "edit", edited_args={"pr": "8"})
        )


def test_await_ci_and_routing_kinds_emit_no_interrupt() -> None:
    for kind in ("await_ci", "route_plan", "route_build", "done"):
        assert interrupt_for(Action(kind), _CTX) is None


# --- apply_resolution -------------------------------------------------------------


def test_apply_resolution_outcomes() -> None:
    interrupt = _approval()
    assert apply_resolution(interrupt, Resolution(interrupt.id, "accept")) == "approved"
    assert (
        apply_resolution(
            interrupt, Resolution(interrupt.id, "edit", edited_args={"a": "b"})
        )
        == "approved_amended"
    )
    assert (
        apply_resolution(interrupt, Resolution(interrupt.id, "response", response="x"))
        == "feedback"
    )
    assert apply_resolution(interrupt, Resolution(interrupt.id, "ignore")) == "ignored"


def test_apply_resolution_rejects_stale_hash() -> None:
    interrupt = _approval()
    stale = Resolution("f" * 64, "accept")
    with pytest.raises(ValueError, match="stale"):
        apply_resolution(interrupt, stale)


# --- render / parse round trip -----------------------------------------------------


def test_round_trip_byte_stable() -> None:
    interrupt = _approval()
    body = render_comment(interrupt)
    parsed = parse_interrupt(body)
    assert parsed == interrupt
    assert render_comment(parsed) == body  # byte-for-byte stable


def test_marker_absence_is_none_never_error() -> None:
    assert parse_interrupt("an ordinary comment, no marker") is None
    assert parse_resolution("still ordinary\n```json\n{}\n```") is None


def test_marker_present_but_malformed_is_loud() -> None:
    marker = f"<!-- maw:interrupt v1 id={'a' * 64} -->"
    with pytest.raises(InterruptParseError):
        parse_interrupt(f"no json block here\n{marker}")
    with pytest.raises(InterruptParseError):
        parse_interrupt(f"```json\nnot json\n```\n{marker}")
    res_marker = f"<!-- maw:resolution v1 id={'a' * 64} -->"
    with pytest.raises(InterruptParseError):
        parse_resolution(f'```json\n{{"kind": "accept"}}\n```\n{res_marker}')


def test_marker_id_mismatch_is_loud() -> None:
    body = render_comment(_approval())
    tampered = re.sub(r"id=[0-9a-f]{64}", f"id={'b' * 64}", body)
    with pytest.raises(InterruptParseError):
        parse_interrupt(tampered)


# --- A2A totality ---------------------------------------------------------------


def test_a2a_totality_covers_all_controller_kinds() -> None:
    """Every Action kind the controller source can emit maps to an A2A state —
    a NEW controller kind breaks this test, not production."""
    kinds = set(
        re.findall(r'Action\(\s*"([a-z_]+)"', inspect.getsource(controller_mod))
    )
    assert kinds  # the extraction itself must keep working
    valid = {
        "submitted",
        "working",
        "input-required",
        "completed",
        "failed",
        "canceled",
    }
    for kind in kinds:
        assert a2a_state(kind) in valid
    assert a2a_state("await_approval") == "input-required"
    assert a2a_state("await_ci") == "working"
    assert a2a_state("done") == "completed"
    with pytest.raises(ValueError):
        a2a_state("route_teleport")


# --- json_schema pins the wire format ----------------------------------------------


def _check(instance: object, schema: dict[str, Any]) -> None:
    """Minimal JSON Schema validator for the subset json_schema() uses."""
    types = schema.get("type")
    if types is not None:
        allowed = types if isinstance(types, list) else [types]
        table = {"object": dict, "string": str, "boolean": bool, "null": type(None)}
        assert any(isinstance(instance, table[t]) for t in allowed), (
            f"{instance!r} not of type {allowed}"
        )
    if "enum" in schema:
        assert instance in schema["enum"]
    if "pattern" in schema and isinstance(instance, str):
        assert re.search(schema["pattern"], instance)
    if "oneOf" in schema:
        passes = 0
        for sub in schema["oneOf"]:
            try:
                _check(instance, sub)
                passes += 1
            except AssertionError:
                pass
        assert passes == 1
    if isinstance(instance, dict):
        for key in schema.get("required", []):
            assert key in instance
        properties = schema.get("properties", {})
        extra_rule = schema.get("additionalProperties")
        for key, value in instance.items():
            if key in properties:
                _check(value, properties[key])
            elif extra_rule is False:
                raise AssertionError(f"unexpected property {key!r}")
            elif isinstance(extra_rule, dict):
                _check(value, extra_rule)


def test_json_schema_validates_canonical_examples() -> None:
    import json

    schema = json_schema()
    body = render_comment(_approval())
    block = re.search(r"```json\n(.*?)\n```", body, re.DOTALL)
    assert block is not None
    payload = json.loads(block.group(1))
    _check(payload, schema["$defs"]["interrupt"])
    for resolution in (
        {"interrupt_id": "a" * 64, "kind": "accept"},
        {
            "interrupt_id": "a" * 64,
            "kind": "edit",
            "edited_args": {"k": "v"},
            "response": None,
        },
        {
            "interrupt_id": "a" * 64,
            "kind": "response",
            "edited_args": None,
            "response": "text",
        },
    ):
        _check(resolution, schema["$defs"]["resolution"])
    with pytest.raises(AssertionError):  # the schema must actually reject junk
        _check({"interrupt_id": "zz", "kind": "accept"}, schema["$defs"]["resolution"])
