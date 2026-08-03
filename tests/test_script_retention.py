"""Rule 13a's retention policy, made executable for the half that is enforceable.

The policy says a script auto-deletes if it is `one_time_fix: true`, or if it is
older than 7 days with `used_count: 0`. Nothing checked either, and on 2026-08-03
a `one_time_fix: true` script reached the branch: `fix_mcp_gitea_tokens.sh`, swept
in by a `git add -A -- scripts tests`. It was 36 days old, `used_count: 0`, hard-
coded a scratchpad path that no longer existed so it could not run, and its job
was writing bare GITEA_TOKEN values into config files — the anti-pattern
`.mcp.json` had just moved away from. The earlier triage had said delete it, not
commit it.

**Only the `one_time_fix` half is enforced here, deliberately.** Applying the
`used_count` criterion literally would flag eight scripts that are demonstrably
load-bearing — `pre-push-gate.sh` (armed as a git hook), `refresh-role-tokens.sh`
(on a 30-minute cron), `respawn-agent.sh` (the canonical seat launcher) — because
`used_count` is never incremented by anything. It is dead metadata, so a check
built on it would not enforce the policy; it would delete the repository's
infrastructure and call it compliance. That gap is reported by
`test_used_count_is_dead_metadata_until_something_increments_it`, which documents
the state rather than pretending it is fine.

A rule worth writing down is worth making fail. A rule that cannot be made to
fail honestly should say so.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]


def _tracked_metas() -> list[Path]:
    """Committed `.meta.yaml` sidecars under scripts/ (untracked ones are drafts)."""
    out = subprocess.run(
        ["git", "ls-files", "scripts"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    ).stdout.split()
    return [REPO_ROOT / p for p in out if p.endswith(".meta.yaml")]


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


@pytest.mark.self_description
def test_no_tracked_script_is_marked_one_time_fix() -> None:
    """A one-time fix still in the tree has outlived its own declaration.

    This is the unambiguous half of Rule 13a: the sidecar itself states the script
    was for a single occasion. Keeping it invites someone to run a script whose
    preconditions are long gone — which is exactly what fix_mcp_gitea_tokens.sh
    would have been, pointing at a scratchpad directory that no longer exists.
    """
    offenders = [
        f"{p.relative_to(REPO_ROOT)} (name: {_load(p).get('name')})"
        for p in _tracked_metas()
        if _load(p).get("one_time_fix") is True
    ]
    assert not offenders, (
        "Rule 13a auto-deletes one_time_fix scripts; these are still tracked:\n  "
        + "\n  ".join(offenders)
        + "\nDelete the script and its sidecar, or set one_time_fix: false and say why."
    )


@pytest.mark.self_description
def test_every_tracked_script_has_a_sidecar() -> None:
    """Rule 13a's metadata requirement, checked rather than assumed.

    The scripts that lacked one were the highest-security in the repo — all three
    shim/ credential brokers and mint-manifest.py — because nothing ever asked.
    """
    tracked = subprocess.run(
        ["git", "ls-files", "scripts"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    ).stdout.split()
    scripts = [p for p in tracked if not p.endswith(".meta.yaml")]
    missing = []
    for path in scripts:
        directory, _, base = path.rpartition("/")
        stem = base.rsplit(".", 1)[0] if "." in base else base
        if not (REPO_ROOT / directory / f"{stem}.meta.yaml").exists():
            missing.append(path)
    assert not missing, f"scripts with no .meta.yaml sidecar: {sorted(missing)}"


#: Scripts that demonstrably run on their own — a git hook and a cron job. If
#: `used_count` ever tracked reality, these would be the first to be non-zero.
_DEMONSTRABLY_RUNNING = (
    "pre-push-gate.meta.yaml",  # armed as .git/hooks/pre-push; runs on every push
    "refresh-role-tokens.meta.yaml",  # */30 user-cron (see issue #405)
)


@pytest.mark.self_description
def test_used_count_does_not_track_reality_so_the_age_rule_stays_off() -> None:
    """Documents why the other half of Rule 13a is NOT enforced.

    The policy would auto-delete a script older than 7 days with `used_count: 0`.
    Taken literally today it flags eight scripts, including `pre-push-gate.sh`
    (armed as a git hook), `refresh-role-tokens.sh` (a 30-minute cron) and
    `respawn-agent.sh` (the canonical seat launcher). Enforcing it would delete
    working infrastructure and report that as compliance.

    The reason is that `used_count` is hand-maintained, not incremented: only two
    of twenty-two sidecars are non-zero, both set once and both with a `last_used`
    months old, while the two scripts below run automatically and still read 0.

    This asserts that specific gap rather than "all counts are zero" — an earlier
    version claimed the latter and was wrong, which is the whole argument for
    checking a claim instead of asserting it. When something starts incrementing
    the field these go non-zero, this fails, and someone decides deliberately
    whether to switch the age criterion on.
    """
    counts = {
        p.name: _load(p).get("used_count", 0)
        for p in _tracked_metas()
        if p.name in _DEMONSTRABLY_RUNNING
    }
    assert counts, f"expected sidecars {_DEMONSTRABLY_RUNNING} to exist"
    tracking = {name: value for name, value in counts.items() if value}
    assert not tracking, (
        f"used_count is now non-zero for {tracking}, which run automatically — so "
        f"the field may finally reflect real usage. Rule 13a's 'older than 7 days "
        f"AND used_count == 0' criterion could now be enforceable; decide "
        f"deliberately rather than leaving it dormant."
    )
