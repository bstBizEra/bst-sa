"""Pure core of the fence-native agent mailbox — P5 (#182).

The pane multiplexer is uid-namespaced: the fenced ``bst-agent`` seats cannot
see or drive each other's panes nor use the vily-owned pane socket, so the
``send-keys`` channel crosses the agent↔operator user fence and lies silently
(#130). This module moves structured agent-to-agent messaging onto the one
substrate both fenced identities can already reach with their own tokens:
GitHub comments. A message
is rendered behind a canonical ``MAW-MSG`` marker and recovered from arbitrary
comment chatter, addressed to a specific seat.

**A mailbox message carries NO authority.** It is a *coordination channel only*:
it NEVER conveys an approval or a merge, and it can NEVER bypass a human gate.
Coordination and authority are kept structurally separate — a forged or spurious
``MAW-MSG`` is at worst a bogus coordination note, bounded by L0 and the human
gates; it is not, and can never become, a forged approval. No future reader
should mistake this for a trust channel. (v1 is deliberately UNSIGNED — there is
no per-role signing identity until P6/#153; signing folds in cleanly afterward
as a v2 follow-up, and it would only authenticate coordination, never grant
authority.)

This module is PURE: no IO, no shelling out, no network, no clock. ``ts``/nonce
are NOT minted here — if ever needed they are minted in the impure shell,
mirroring :mod:`bst_coffee.maw.mission`. :func:`format_message` and
:func:`parse_inbox` are total functions; :func:`parse_inbox` is **fail-closed** —
any malformed, foreign, or wrong-version block is silently skipped, never raised
into a routing action (mirroring ``build_state`` ignoring non-matching comments
and ``verify_mission`` never raising into a pass). The thin ``gh`` transport that
posts and polls lives only in the orchestrator shell, deliberately absent here so
the core stays deterministic and unit-testable.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

# Marker payload version. A block whose ``v`` is anything else is foreign and is
# silently skipped by parse_inbox (fail-closed forward/backward compatibility).
MARKER_VERSION = "v1"

# Required payload keys and their expected Python types after json.loads. A block
# missing a key, carrying an extra key, or with a wrong-typed value is skipped.
_INT_FIELDS = ("sender", "recipient", "issue")
_STR_FIELDS = ("kind", "body")

# Extraction regex: the canonical 3-line block is a `<!-- MAW-MSG v1` begin-line,
# the one-line JSON payload, and a standalone `-->` end-line. Non-greedy + per
# line so a `body` containing `-->` or a `<!-- MAW-MSG v1` lookalike stays inside
# the single JSON line (json.dumps escapes control chars, never emits a raw
# newline) and can never match the standalone end sentinel.
_BLOCK_RE = re.compile(
    r"<!-- MAW-MSG " + re.escape(MARKER_VERSION) + r"\n(.*?)\n-->",
    re.DOTALL,
)


@dataclass(frozen=True)
class Message:
    """A structured agent↔agent message — pure data, carries NO authority.

    ``sender``/``recipient`` are seat numbers (1=ARCHI, 2=ENGIN, 3=REV);
    ``issue`` is the thread/issue context the message belongs to; ``kind`` is a
    free-form label (``"note" | "handoff" | "ack" | ...``); ``body`` is the
    human-readable payload (may contain newlines). Frozen, so a parsed message
    cannot be mutated in place.
    """

    sender: int
    recipient: int
    issue: int
    kind: str
    body: str


def format_message(msg: Message) -> str:
    """Render ``msg`` as a canonical ``MAW-MSG`` marker block. Total.

    The payload ``{"v", "sender", "recipient", "issue", "kind", "body"}`` is
    serialized with ``json.dumps(..., sort_keys=True, separators=(",", ":"))`` —
    deterministic, stable key order, always exactly one line (control chars are
    escaped) — and wrapped in the 3-line HTML-comment block (invisible in
    rendered GitHub markdown). ``parse_inbox(format_message(m)) == (m,)``.
    """
    payload = {
        "v": MARKER_VERSION,
        "sender": msg.sender,
        "recipient": msg.recipient,
        "issue": msg.issue,
        "kind": msg.kind,
        "body": msg.body,
    }
    line = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return f"<!-- MAW-MSG {MARKER_VERSION}\n{line}\n-->"


def parse_inbox(
    text: str, *, recipient: int | None = None
) -> tuple[Message, ...]:
    """Extract every well-formed message from ``text``, in document order.

    Scans ``text`` for canonical ``MAW-MSG`` blocks and builds a :class:`Message`
    from each valid payload. **Fail-closed:** any block that fails to parse — bad
    JSON, missing/extra/typo field, wrong-typed value, or a ``v`` other than
    :data:`MARKER_VERSION` — is silently skipped, never raised. Foreign chatter
    (prose, code fences, the existing ``<!-- agent: ... -->`` markers) is ignored.
    When ``recipient`` is given, only messages addressed to that seat are
    returned (the addressing filter). Returns an immutable tuple.
    """
    messages: list[Message] = []
    for match in _BLOCK_RE.finditer(text):
        msg = _parse_block(match.group(1))
        if msg is None:
            continue
        if recipient is not None and msg.recipient != recipient:
            continue
        messages.append(msg)
    return tuple(messages)


def _parse_block(payload_line: str) -> Message | None:
    """Validate one block's JSON payload into a :class:`Message`, or ``None``.

    Fail-closed: returns ``None`` on any defect so :func:`parse_inbox` can skip
    it silently. Enforces exact key set, the version, and per-field types
    (``bool`` is rejected for the int fields — ``isinstance(True, int)`` is True
    in Python, so it is excluded explicitly).
    """
    try:
        payload = json.loads(payload_line)
    except (ValueError, TypeError):
        return None
    if not isinstance(payload, dict):
        return None
    if payload.get("v") != MARKER_VERSION:
        return None
    expected_keys = {"v", *_INT_FIELDS, *_STR_FIELDS}
    if set(payload) != expected_keys:
        return None
    for field in _INT_FIELDS:
        value = payload[field]
        if not isinstance(value, int) or isinstance(value, bool):
            return None
    for field in _STR_FIELDS:
        if not isinstance(payload[field], str):
            return None
    return Message(
        sender=payload["sender"],
        recipient=payload["recipient"],
        issue=payload["issue"],
        kind=payload["kind"],
        body=payload["body"],
    )
