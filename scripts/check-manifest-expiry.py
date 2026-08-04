#!/usr/bin/env python3
"""Report how long the L0 mission manifests have left (#405).

All three manifests sat **19 days expired** before a human noticed. The L0 fence
is correctly fail-closed, so a fenced pane simply could not write — the outage
was real, it just had no voice. This had already happened once before: #269,
where 7-day manifests expired mid-mission and stalled the loop.

`scripts/refresh-manifests.py` fixed the *renewal* (one operator command) and
says plainly why it is not a cron: re-signing is a deliberate human
re-authorization checkpoint. That reasoning holds and this does not touch it.
What was missing is the other half — **noticing**. Renewal was prompted by a
calendar reminder, and a calendar reminder is not a mechanism: when it was
missed, nothing else in the system had an opinion.

So this reports; it never signs. Wired into the pre-push gate as W5 it prints a
countdown on every push, which is the smallest thing that turns "expired 19 days
ago" into something a human sees while there is still time to act.

Exit codes are the interface (the callers are shell, not Python).

They start at 10 deliberately. The first version used 0/1/2/3, and **2 is also
what `python3` returns for a missing script file and what `argparse` returns for
a bad flag** — so a renamed script, a `SyntaxError`, or a typo'd option made the
gate announce "an L0 manifest has EXPIRED" and send the operator to re-sign
something it had never opened. A wrong instruction is worse than none. Codes
outside this set now mean the checker malfunctioned, and the caller says so.

    0   every manifest has more than --warn-days left
    10  at least one is inside the warning window, none expired
    11  at least one has EXPIRED — the fence is already down for that seat
    12  no manifests found (a fresh clone, or CI: keys/ is gitignored)
    13  the keys directory exists but cannot be read — a malfunction, NOT a
        verdict. "I cannot see the fence" is not "there is no fence here."

Usage
-----
    python scripts/check-manifest-expiry.py
    python scripts/check-manifest-expiry.py --warn-days 14
    python scripts/check-manifest-expiry.py --keys-dir /path/to/keys --quiet
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

#: Manifests are re-signed with a 7-day TTL, so a 3-day window leaves a working
#: day or two to reach the operator without crying wolf for most of the life of
#: a fresh manifest.
DEFAULT_WARN_DAYS = 3

EXIT_OK = 0
#: Deliberately above python3/argparse's own 1 and 2 — see the module docstring.
EXIT_WARN = 10
EXIT_EXPIRED = 11
EXIT_NO_MANIFESTS = 12
EXIT_KEYS_UNREADABLE = 13

SECONDS_PER_DAY = 86400

#: Must stay identical to the glob in ``scripts/refresh-manifests.py``. If the
#: two ever diverge, this counts down a different set of files than the operator
#: renews — and the gap would be invisible, because both halves keep working.
#: Pinned by ``tests/test_manifest_expiry.py``.
MANIFEST_GLOB = "manifest-agent*.json"


@dataclass(frozen=True)
class ManifestStatus:
    """One manifest's remaining life. ``seconds_left`` is negative when expired."""

    name: str
    seconds_left: float | None  # None → the file had no readable expires_at

    @property
    def expired(self) -> bool:
        return self.seconds_left is not None and self.seconds_left <= 0

    @property
    def unreadable(self) -> bool:
        return self.seconds_left is None

    def within(self, days: float) -> bool:
        return (
            self.seconds_left is not None
            and 0 < self.seconds_left <= days * SECONDS_PER_DAY
        )

    def human(self) -> str:
        if self.seconds_left is None:
            return "no readable expires_at"
        if self.seconds_left <= 0:
            return f"EXPIRED {abs(self.seconds_left) / SECONDS_PER_DAY:.1f}d ago"
        return f"{self.seconds_left / SECONDS_PER_DAY:.1f}d left"


def read_status(path: Path, *, now: float) -> ManifestStatus:
    """Never raises: an unparseable manifest is a finding, not a crash.

    A checker that dies on a malformed file is worse than none — the caller is a
    shell gate that would report the non-zero exit as "expired" and send the
    operator to re-sign a manifest that is merely corrupt.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        expires_at = float(data["expires_at"])
    except (OSError, ValueError, KeyError, TypeError):
        return ManifestStatus(path.name, None)
    return ManifestStatus(path.name, expires_at - now)


def collect(keys_dir: Path, *, now: float) -> list[ManifestStatus]:
    return [read_status(p, now=now) for p in sorted(keys_dir.glob(MANIFEST_GLOB))]


def verdict(statuses: list[ManifestStatus], *, warn_days: float) -> int:
    if not statuses:
        return EXIT_NO_MANIFESTS
    # An unreadable manifest counts as expired: the shim cannot verify it either,
    # so the seat is just as down. Silence about it would be the #405 failure.
    if any(s.expired or s.unreadable for s in statuses):
        return EXIT_EXPIRED
    if any(s.within(warn_days) for s in statuses):
        return EXIT_WARN
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--keys-dir", type=Path, default=REPO_ROOT / "keys")
    parser.add_argument("--warn-days", type=float, default=DEFAULT_WARN_DAYS)
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="print only when something needs attention",
    )
    args = parser.parse_args(argv)

    # Ask the filesystem instead of pre-judging with is_dir(). is_dir() is False
    # for a symlink loop and for keys/ being a regular file, so both fell through
    # to an empty glob and reported "no manifests present" — the malfunction-as-
    # verdict this code exists to prevent, one boundary further down. Only a
    # genuinely absent path is a verdict; everything else that fails is a fault.
    try:
        os.scandir(args.keys_dir).close()
    except FileNotFoundError:
        pass  # absent → EXIT_NO_MANIFESTS below, which is the honest answer
    except OSError as exc:
        print(
            f"cannot read {args.keys_dir} ({exc.strerror}) — expiry NOT checked",
            file=sys.stderr,
        )
        return EXIT_KEYS_UNREADABLE

    statuses = collect(args.keys_dir, now=time.time())
    code = verdict(statuses, warn_days=args.warn_days)

    if code == EXIT_NO_MANIFESTS:
        if not args.quiet:
            print(f"no manifests in {args.keys_dir} — nothing to check")
        return code

    if not args.quiet or code != EXIT_OK:
        for status in statuses:
            print(f"{status.name}: {status.human()}")
    if code == EXIT_EXPIRED:
        print(
            "\nThe L0 fence is fail-closed, so any seat using an expired manifest "
            "cannot write at all.\nOnly the operator can re-sign (the private key "
            "is theirs, by design):\n    uv run python scripts/refresh-manifests.py",
            file=sys.stderr,
        )
    return code


if __name__ == "__main__":
    raise SystemExit(main())
