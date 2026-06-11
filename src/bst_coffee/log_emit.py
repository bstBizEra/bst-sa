"""M5 log governance — injectable JSONL event emitter (issue #108).

Pure module: `event()` builds stamped dicts with no I/O; `make_emit()` is the
only side-effect boundary. No global state.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from typing import Callable

EmitFn = Callable[[dict], None]


def event(name: str, level: str = "info", **data) -> dict:
    """Build an event dict stamped with UTC ISO-8601 `ts`. Pure — no I/O."""
    return {
        "ts": datetime.now(timezone.utc).isoformat(),
        "event": name,
        "level": level,
        **data,
    }


def _default_emit(evt: dict) -> None:
    """Write one JSONL line to stderr — never stdout."""
    sys.stderr.write(json.dumps(evt) + "\n")


def make_emit(sink: EmitFn | None) -> EmitFn:
    """Return `sink` unchanged, or the default stderr-JSONL emitter when None."""
    return sink if sink is not None else _default_emit
