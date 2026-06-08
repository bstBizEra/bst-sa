"""L0 enforcement layer.

The L0 layer is the keystone primitive of mission-bounded execution:

- ``ToolShim`` (G1, PR #46) — chokepoint validating every mutation tool call
  against an operator-signed mission manifest before executing.
- ``SinkClient`` (G5, this PR) — agent-side HTTP client for the operator-side
  append-only audit log. Satisfies the ``SinkProtocol`` from ``shim`` so
  callers can wire the concrete client into ``ToolShim`` directly.
- ``start_servers`` (G5, this PR) — operator-side server bring-up.

Spec: issue #26 comments. Issues: #44 (G1), #45 (G5).
"""

# G1: chokepoint + verdicts + manifest.
from bst_coffee.l0.shim import (
    LeaseTracker,
    ManifestError,
    MissionManifest,
    ShimResult,
    SpentNonceLog,
    ToolShim,
    Verdict,
)

# The structural Protocol from shim is exposed under a clearer name so the
# concrete ``SinkClient`` class below doesn't shadow it for type-hint users.
from bst_coffee.l0.shim import SinkClient as SinkProtocol

# G5: concrete HTTP client + server handles.
from bst_coffee.l0.sink_client import SinkClient, SinkUnavailableError
from bst_coffee.l0.sink_server import (
    LogState,
    SinkServerHandles,
    canonical_entry_json,
    compute_entry_hmac,
    hmac_seed,
    start_servers,
    verify_chain,
)

__all__ = [
    # G1
    "LeaseTracker",
    "ManifestError",
    "MissionManifest",
    "ShimResult",
    "SinkProtocol",
    "SpentNonceLog",
    "ToolShim",
    "Verdict",
    # G5
    "LogState",
    "SinkClient",
    "SinkServerHandles",
    "SinkUnavailableError",
    "canonical_entry_json",
    "compute_entry_hmac",
    "hmac_seed",
    "start_servers",
    "verify_chain",
]
