"""Tests for mask_observations (M-TOK-1, issue #1).

Property tests are hand-rolled with a seeded random.Random(0) — deterministic,
zero new deps (no hypothesis in the dev group).
"""

from __future__ import annotations

import copy
import random
from typing import Any

import pytest

from bst_coffee.memory.masking import mask_observations

N_CASES = 40


def _random_events(rng: random.Random) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for _ in range(rng.randint(0, 12)):
        kind = rng.choice(["user", "assistant", "system", "tool", "tool_result"])
        content = "".join(rng.choice("abcde \n") for _ in range(rng.randint(0, 30)))
        if kind == "tool_result":
            events.append({"type": "tool_result", "content": content})
        else:
            events.append({"role": kind, "content": content})
    return events


def _is_tool(event: dict[str, Any]) -> bool:
    return event.get("role") == "tool" or event.get("type") == "tool_result"


def _cases() -> list[tuple[list[dict[str, Any]], int]]:
    rng = random.Random(0)
    return [(_random_events(rng), rng.randint(0, 5)) for _ in range(N_CASES)]


# --- unit cases -------------------------------------------------------------


def test_negative_keep_last_raises() -> None:
    with pytest.raises(ValueError):
        mask_observations([], keep_last=-1)


def test_keep_last_zero_masks_all_tool_events() -> None:
    events = [
        {"role": "tool", "content": "output one"},
        {"type": "tool_result", "content": "output two"},
    ]
    out = mask_observations(events, keep_last=0)
    assert out[0]["content"] == "[masked tool output: 10 chars]"
    assert out[1]["content"] == "[masked tool output: 10 chars]"


def test_keep_last_at_or_above_tool_count_masks_none() -> None:
    events = [
        {"role": "user", "content": "hi"},
        {"role": "tool", "content": "output one"},
        {"role": "tool", "content": "output two"},
    ]
    assert mask_observations(events, keep_last=2) == events
    assert mask_observations(events, keep_last=99) == events


def test_only_leading_tool_events_masked() -> None:
    events = [
        {"role": "tool", "content": "old output"},
        {"role": "assistant", "content": "thinking"},
        {"role": "tool", "content": "new output"},
    ]
    out = mask_observations(events, keep_last=1)
    assert out[0]["content"] == "[masked tool output: 10 chars]"
    assert out[1] == events[1]
    assert out[2] == events[2]


def test_no_tool_events_passthrough() -> None:
    events = [{"role": "user", "content": "hello"}]
    assert mask_observations(events, keep_last=0) == events


# --- seeded properties (plan properties 1-6) --------------------------------


def test_property_length_and_non_tool_passthrough() -> None:
    for events, keep in _cases():
        out = mask_observations(events, keep_last=keep)
        assert len(out) == len(events)
        for before, after in zip(events, out, strict=True):
            if not _is_tool(before):
                assert after == before


def test_property_idempotent() -> None:
    for events, keep in _cases():
        once = mask_observations(events, keep_last=keep)
        twice = mask_observations(once, keep_last=keep)
        assert twice == once


def test_property_pure_input_unchanged() -> None:
    for events, keep in _cases():
        snapshot = copy.deepcopy(events)
        mask_observations(events, keep_last=keep)
        assert events == snapshot


def test_property_mask_count_and_trailing_kept() -> None:
    for events, keep in _cases():
        out = mask_observations(events, keep_last=keep)
        tool_indices = [i for i, e in enumerate(events) if _is_tool(e)]
        masked = [i for i in tool_indices if out[i] != events[i]]
        assert len(masked) == max(0, len(tool_indices) - keep)
        kept = [i for i in tool_indices if out[i] == events[i]]
        assert kept == tool_indices[max(0, len(tool_indices) - keep) :]


def test_property_masked_content_single_line() -> None:
    for events, keep in _cases():
        out = mask_observations(events, keep_last=keep)
        for before, after in zip(events, out, strict=True):
            if after != before:
                assert "\n" not in after["content"]


def test_property_monotone_in_keep_last() -> None:
    for events, keep in _cases():
        smaller = mask_observations(events, keep_last=keep)
        larger = mask_observations(events, keep_last=keep + 1)
        masked_smaller = {i for i, e in enumerate(events) if smaller[i] != e}
        masked_larger = {i for i, e in enumerate(events) if larger[i] != e}
        assert masked_larger <= masked_smaller
