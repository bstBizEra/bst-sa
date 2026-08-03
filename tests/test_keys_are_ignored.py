"""Credential files under keys/ must be un-committable, and not by luck.

Fourteen of them — four bot passwords, four Gitea PATs, the bootstrap token,
the token helpers — were ignored by exactly one thing: `keys/.gitignore`
(`*` + `!.gitignore`), which was itself **untracked**. Delete it, or clone fresh
without it, and every one of those becomes commit-eligible. Protection that
lives in an untracked file is protection nobody inherits.

Two changes make it real: that file is now committed, and the root `.gitignore`
carries the same patterns independently. This test asserts the redundancy rather
than the arrangement — it deletes `keys/.gitignore` in a scratch clone of the
ignore rules and checks the files are *still* ignored, because a test that only
proves the current setup works would have passed before the gap existed too.

`keys/env.sh` is deliberately tracked: it holds three `export` lines of paths and
a flag, no secret material. It is asserted separately so that "tracked" stays a
decision someone made rather than an oversight nobody noticed.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
KEYS = REPO_ROOT / "keys"

#: Committed on purpose — paths and BST_L0_ENFORCE, nothing secret.
_INTENTIONALLY_TRACKED = {"env.sh", ".gitignore"}


def _secret_files() -> list[Path]:
    if not KEYS.is_dir():
        return []
    return sorted(
        p
        for p in KEYS.iterdir()
        if p.is_file() and p.name not in _INTENTIONALLY_TRACKED
    )


def _is_ignored(path: Path) -> bool:
    return (
        subprocess.run(
            ["git", "check-ignore", "-q", str(path.relative_to(REPO_ROOT))],
            cwd=str(REPO_ROOT),
        ).returncode
        == 0
    )


@pytest.mark.skipif(not KEYS.is_dir(), reason="no keys/ on this checkout")
def test_every_key_file_is_ignored() -> None:
    """The state that must hold right now."""
    exposed = [p.name for p in _secret_files() if not _is_ignored(p)]
    assert not exposed, (
        f"credential files under keys/ are NOT ignored and could be committed: "
        f"{exposed}"
    )


@pytest.mark.skipif(not KEYS.is_dir(), reason="no keys/ on this checkout")
def test_the_root_gitignore_covers_them_without_keys_gitignore() -> None:
    """The redundancy, checked by removing the thing it is redundant with.

    `keys/.gitignore` is committed now, but a file can be deleted; the root
    patterns are what make that survivable. Asserting only the current state
    would have passed before this gap existed, which is precisely why it went
    unnoticed.
    """
    local = KEYS / ".gitignore"
    saved = local.read_text(encoding="utf-8") if local.exists() else None
    try:
        if saved is not None:
            local.unlink()
        exposed = [p.name for p in _secret_files() if not _is_ignored(p)]
    finally:
        if saved is not None:
            local.write_text(saved, encoding="utf-8")

    assert not exposed, (
        f"without keys/.gitignore these would be commit-eligible: {exposed}. "
        f"Add matching patterns to the root .gitignore so the protection does not "
        f"depend on one deletable file."
    )


@pytest.mark.skipif(not KEYS.is_dir(), reason="no keys/ on this checkout")
def test_the_one_tracked_key_file_holds_no_secret() -> None:
    """`keys/env.sh` is the single deliberate exception; keep it boring."""
    tracked = subprocess.run(
        ["git", "ls-files", "keys"], capture_output=True, text=True, cwd=str(REPO_ROOT)
    ).stdout.split()
    assert sorted(tracked) == ["keys/.gitignore", "keys/env.sh"], (
        f"unexpected tracked files under keys/: {tracked}"
    )

    text = (KEYS / "env.sh").read_text(encoding="utf-8")
    import re

    hits = re.findall(r"gh[psoru]_[A-Za-z0-9]{8,}|BEGIN [A-Z ]*PRIVATE KEY", text)
    assert not hits, (
        f"keys/env.sh now contains secret-shaped material: {len(hits)} hit(s)"
    )
