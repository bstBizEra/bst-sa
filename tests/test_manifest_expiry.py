"""The L0 manifests must have a voice before they expire, not after (#405).

All three sat **19 days expired** before a human noticed. The fence is correctly
fail-closed, so the fenced seats simply could not write; the outage was real, it
just had no way to say so. It had happened once already (#269, 7-day manifests
expiring mid-mission).

`scripts/refresh-manifests.py` solved renewal and argues, correctly, that
re-signing must stay a human re-authorization checkpoint rather than a cron. The
missing half was *noticing*, and the only prompt was a calendar reminder — which
is not a mechanism, because when it is missed nothing else in the system has an
opinion.

`scripts/check-manifest-expiry.py` reports and never signs. These tests pin the
part that has to be right: the exit codes, since a shell gate reads them, and an
unparseable manifest must not crash the checker — a crash would surface as a
non-zero exit and send the operator to re-sign a file that is merely corrupt.

No test here reads the real `keys/`. That directory is gitignored, so asserting
anything about the live manifests would pass locally and skip forever in CI.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "check-manifest-expiry.py"

DAY = 86400.0
NOW = 1_785_000_000.0  # fixed: a clock-dependent test is a flaky test


def _load() -> Any:
    """Import the script by path — `scripts/` is not a package."""
    spec = importlib.util.spec_from_file_location("check_manifest_expiry", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


checker = _load()


def _write(directory: Path, name: str, *, expires_at: float | None) -> None:
    payload: dict[str, object] = {"actor": "agent1", "capabilities": []}
    if expires_at is not None:
        payload["expires_at"] = expires_at
    (directory / name).write_text(json.dumps(payload), encoding="utf-8")


@pytest.mark.parametrize(
    ("days_left", "expected"),
    [
        (7.0, checker.EXIT_OK),
        (3.5, checker.EXIT_OK),
        (2.0, checker.EXIT_WARN),
        (0.5, checker.EXIT_WARN),
        (-1.0, checker.EXIT_EXPIRED),
        (-19.0, checker.EXIT_EXPIRED),  # the #405 case exactly
    ],
)
def test_the_exit_code_follows_the_time_left(
    tmp_path: Path, days_left: float, expected: int
) -> None:
    """The exit code IS the interface — the caller is a shell gate, not Python."""
    _write(tmp_path, "manifest-agent1.json", expires_at=NOW + days_left * DAY)
    statuses = checker.collect(tmp_path, now=NOW)
    assert checker.verdict(statuses, warn_days=checker.DEFAULT_WARN_DAYS) == expected


def test_the_worst_manifest_decides() -> None:
    """Two healthy seats do not make an expired third one acceptable."""
    statuses = [
        checker.ManifestStatus("manifest-agent1.json", 6 * DAY),
        checker.ManifestStatus("manifest-agent2.json", 6 * DAY),
        checker.ManifestStatus("manifest-agent3.json", -2 * DAY),
    ]
    assert checker.verdict(statuses, warn_days=3) == checker.EXIT_EXPIRED


def test_no_manifests_is_its_own_answer(tmp_path: Path) -> None:
    """A fresh clone and CI have no keys/ — that is not the same as "all good".

    Collapsing this into EXIT_OK would make the gate print "manifests valid"
    on every machine that has no manifests at all, which is the kind of
    confidently-wrong status line that this repo has been removing.
    """
    assert checker.verdict(checker.collect(tmp_path, now=NOW), warn_days=3) == (
        checker.EXIT_NO_MANIFESTS
    )


@pytest.mark.parametrize(
    "content",
    ["not json at all", '{"no_expires_at": true}', '{"expires_at": "tomorrow"}', ""],
)
def test_an_unreadable_manifest_is_a_finding_not_a_crash(
    tmp_path: Path, content: str
) -> None:
    """A checker that dies gives the shell a non-zero exit it will misread.

    The gate would report "expired" and send the operator to re-sign a manifest
    that is corrupt, not stale — a wrong instruction is worse than none. So an
    unparseable file reports as expired *deliberately*: the L0 shim cannot verify
    it either, so that seat is equally down.
    """
    (tmp_path / "manifest-agent1.json").write_text(content, encoding="utf-8")
    statuses = checker.collect(tmp_path, now=NOW)
    assert len(statuses) == 1
    assert statuses[0].unreadable
    assert checker.verdict(statuses, warn_days=3) == checker.EXIT_EXPIRED


def test_the_checker_watches_the_same_files_the_operator_renews() -> None:
    """Guards the one thing a fixture cannot: that the glob finds real manifests.

    Every test above builds its own `manifest-agentN.json`, so all of them would
    still pass if the pattern stopped matching the live filenames — and the gate
    would report SKIP forever while the manifests quietly expired. Same
    vacuous-pass shape as #408's stale page.

    The anchor is `refresh-manifests.py`, which owns the convention: it globs the
    identical pattern to decide what to re-sign. Written first against
    `mint-manifest.py` on the assumption that the minter named the files — it
    does not, and this test failed on its first run and said so.
    """
    renewer = (REPO_ROOT / "scripts" / "refresh-manifests.py").read_text(
        encoding="utf-8"
    )
    assert checker.MANIFEST_GLOB in renewer, (
        f"check-manifest-expiry.py globs {checker.MANIFEST_GLOB!r}, which no longer "
        "appears in refresh-manifests.py. The countdown and the renewal would be "
        "looking at different sets of files, and nothing else would notice."
    )


def test_the_exit_codes_do_not_collide_with_the_interpreter_s_own() -> None:
    """1 and 2 must stay free — they are python3's and argparse's, not ours.

    The caller is a shell gate that reads the number and speaks for the fence.
    While EXPIRED was 2, a renamed script, a bad flag or a SyntaxError all
    produced "an L0 manifest has EXPIRED" and sent the operator to re-sign a
    healthy fence. A wrong instruction is worse than none, so a malfunction has
    to be unrepresentable as a verdict.
    """
    verdicts = {
        checker.EXIT_OK,
        checker.EXIT_WARN,
        checker.EXIT_EXPIRED,
        checker.EXIT_NO_MANIFESTS,
    }
    assert verdicts.isdisjoint({1, 2}), (
        f"a verdict code collides with python3/argparse: {sorted(verdicts & {1, 2})}"
    )
    assert len(verdicts) == 4, (
        "two verdicts share a code — the gate cannot tell them apart"
    )
