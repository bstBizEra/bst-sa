"""Observation masking — stub old tool outputs to a one-line placeholder.

Pure function, no I/O (M-TOK-1, issue #1, SARCHI decision D3).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


def _is_tool_observation(event: Mapping[str, Any]) -> bool:
    return event.get("role") == "tool" or event.get("type") == "tool_result"


def _is_masked(content: str, placeholder: str) -> bool:
    """True if content is already a formatted placeholder (idempotence)."""
    prefix, _, suffix = placeholder.partition("{chars}")
    if len(content) < len(prefix) + len(suffix):
        return False
    middle = content[len(prefix) : len(content) - len(suffix)]
    return content.startswith(prefix) and content.endswith(suffix) and middle.isdigit()


def mask_observations(
    events: Sequence[Mapping[str, Any]],
    *,
    keep_last: int = 3,
    placeholder: str = "[masked tool output: {chars} chars]",
) -> list[dict[str, Any]]:
    """Return a copy of events with old tool observations stubbed.

    An event is a tool observation iff role == 'tool' or type == 'tool_result';
    all other events pass through by value. The trailing ``keep_last`` tool
    observations keep full content; every earlier one has its content replaced
    by the single-line placeholder (formatted with the original char count).
    ``keep_last=0`` masks all; ``keep_last >= n_tool`` masks none.

    Pure: no I/O, no clock, no mutation — returns new shallow-copied dicts.
    Raises ValueError on ``keep_last < 0``.
    """
    if keep_last < 0:
        raise ValueError(f"keep_last must be >= 0, got {keep_last}")
    out = [dict(event) for event in events]
    tool_indices = [i for i, event in enumerate(out) if _is_tool_observation(event)]
    to_mask = tool_indices[:-keep_last] if keep_last else tool_indices
    for i in to_mask:
        content = out[i].get("content", "")
        text = content if isinstance(content, str) else str(content)
        if _is_masked(text, placeholder):
            continue
        out[i]["content"] = placeholder.format(chars=len(text))
    return out
