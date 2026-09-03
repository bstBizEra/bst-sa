"""`file_write` grants must mean what they say once paths are resolved (#481).

Grants are matched with `fnmatch`, which is purely lexical, and `*` crosses `/`.
So a path routed through a symlink under a granted root matched the grant while
the bytes landed elsewhere. This module pins the resolution stage that closes
that, and — more importantly — pins the two ways of "fixing" it that are
security regressions:

* replacing `fnmatch` with prefix containment **widens** every literal-path
  grant to a whole subtree (a fail-open shipped as a security fix), and
* running the stage for every capability denies `git status` and `mcp__gitea__*`
  outright, taking all three seats down — the #68-B3 shape.

The file is separate from `tests/test_l0_shim.py` so its anchor is PR-unique.
"""

from __future__ import annotations

import fnmatch
import os
from pathlib import Path
from unittest import mock

import pytest

from bst_coffee.l0.shim import (
    _file_write_escapes_resolved_root,
    _normalize_target,
    _resolved_prefix,
)

KEYS = Path("/opt/bst-sa/keys")


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """`root/` granted, `outside/` not, `root/link -> outside`, `granted -> real`."""
    (tmp_path / "root").mkdir()
    (tmp_path / "outside").mkdir()
    (tmp_path / "real").mkdir()
    os.symlink(tmp_path / "outside", tmp_path / "root" / "link")
    os.symlink(tmp_path / "real", tmp_path / "granted")
    return tmp_path


def test_a_symlinked_path_under_a_granted_root_is_refused(tree: Path) -> None:
    """The defect. Control: the SAME pair still matches lexically.

    Without that assertion a DENY here could equally come from a broken matcher,
    which would look identical and mean something completely different.
    """
    pattern = f"{tree}/root/*"
    target = f"{tree}/root/link/x.py"
    assert fnmatch.fnmatch(_normalize_target(target), _normalize_target(pattern)), (
        "the lexical matcher no longer matches, so this DENY proves nothing"
    )
    assert _file_write_escapes_resolved_root(target, pattern)


def test_a_legitimate_target_inside_a_granted_root_is_still_allowed(
    tree: Path,
) -> None:
    """Red here is the worse failure — a false deny is how fences get disabled.

    Control: the plainly-outside target is refused in the same test, so an
    allow-everything regression cannot pass.
    """
    pattern = f"{tree}/root/*"
    assert not _file_write_escapes_resolved_root(f"{tree}/root/x.py", pattern)
    assert _file_write_escapes_resolved_root(f"{tree}/outside/x.py", pattern)


def test_a_grant_written_through_a_symlink_is_not_false_denied(tree: Path) -> None:
    """The symmetry requirement — and it passes on UNFIXED code.

    So the control cannot be "revert the fix"; it must mutate the WRONG fix.
    `test_resolving_only_the_target_would_false_deny` below is that control.
    """
    assert not _file_write_escapes_resolved_root(
        f"{tree}/granted/wt/x.py", f"{tree}/granted/*"
    )


def test_resolving_only_the_target_would_false_deny(tree: Path) -> None:
    """Prove the asymmetric implementation is detectably wrong.

    This is the control for the test above: it computes the rejected predicate
    inline — resolve the target, compare against the UNRESOLVED pattern head —
    and shows it denies a grant the repo would legitimately mint.
    """
    pattern = f"{tree}/granted/*"
    target = f"{tree}/granted/wt/x.py"
    unresolved_head = pattern.split("*", 1)[0]
    resolved_target = os.path.realpath(target)
    asymmetric_says_inside = resolved_target.startswith(
        unresolved_head.rstrip("/") + os.sep
    )
    assert not asymmetric_says_inside, (
        "the asymmetric predicate would allow this, so it is not the wrong fix"
    )
    assert not _file_write_escapes_resolved_root(target, pattern)


def test_a_leading_star_pattern_has_no_resolvable_prefix(tree: Path) -> None:
    """A pattern with no head makes the stage a no-op, not a deny-all.

    Control: the same target under a real grant is still refused, so this is not
    merely observing a permissive shim.
    """
    assert _resolved_prefix("*") is None
    assert not _file_write_escapes_resolved_root("/etc/passwd", "*")
    assert _file_write_escapes_resolved_root("/etc/passwd", f"{tree}/root/*")


def test_an_unresolvable_path_is_refused_rather_than_admitted(tree: Path) -> None:
    """`OSError` is a DENY — "I could not read it" is not "it is safe".

    Both resolutions sit inside the guard: an unreadable PATTERN is as
    unreasonable-about as an unreadable target, and letting either raise would
    turn a refusal into a crash on the enforcement path. Control: without the
    patch the identical call allows.
    """
    pattern = f"{tree}/root/*"
    target = f"{tree}/root/x.py"
    assert not _file_write_escapes_resolved_root(target, pattern)
    with mock.patch("os.path.realpath", side_effect=OSError("boom")):
        assert _file_write_escapes_resolved_root(target, pattern)


def test_replacing_fnmatch_with_containment_would_widen_a_literal_grant() -> None:
    """Pin the rejected option that is a FAIL-OPEN, so nobody re-proposes it.

    The repo mints literal-path grants (`/opt/bst-sa/agents/2/src` in the p6
    playbook). Prefix containment would convert them from "this exact path" to
    "this whole subtree" — a widening shipped as a security fix.
    """
    pattern = "/opt/bst-sa/agents/2/src"
    target = "/opt/bst-sa/agents/2/src/sub/anything.py"
    assert not fnmatch.fnmatch(_normalize_target(target), _normalize_target(pattern)), (
        "today's matcher already allows this, so the rejection has no basis"
    )
    # `/`, not `os.sep`. This asserts a property of the REJECTED DESIGN over the
    # POSIX-shaped grants this repo actually mints (`/opt/bst-sa/agents/N/...`),
    # not a property of the host filesystem — on `windows-latest` `os.sep` is
    # `\\` and the comparison silently stops meaning anything.
    containment_would_allow = target.startswith(
        pattern.split("*", 1)[0].rstrip("/") + "/"
    )
    assert containment_would_allow, "the rejected option is not the widening one"


@pytest.mark.parametrize(
    "pattern", ["git *", "gh issue *", "gh pr *", "mcp__gitea__*", "python3 *"]
)
def test_the_stage_would_deny_whole_seats_if_it_ran_for_every_capability(
    pattern: str,
) -> None:
    """Pin WHY the stage is scoped to `file_write` — the #68-B3 shape.

    These are live `bash_exec` / `mcp_tool` grants. Their heads (`git `,
    `mcp__gitea__`) are not paths, so an unscoped stage denies every one of them
    and takes all three seats down in deployment while passing every
    `file_write` unit test. Asserting it here states the reason, rather than
    only observing that `git status` happens to still work.
    """
    head = pattern.split("*", 1)[0]
    target = head + "status"
    assert fnmatch.fnmatch(_normalize_target(target), _normalize_target(pattern))
    assert _file_write_escapes_resolved_root(target, pattern), (
        "if this stops escaping, the scoping rationale needs re-measuring"
    )


@pytest.mark.skipif(not KEYS.is_dir(), reason="live manifests absent (CI runner)")
def test_the_deployed_manifests_are_unaffected() -> None:
    """The live grants must resolve to themselves and keep allowing their seats.

    Control: a target under a SIBLING seat's root escapes, in the same test.
    """
    import json

    seen = 0
    for pane in (1, 2, 3):
        manifest = KEYS / f"manifest-agent{pane}.json"
        if not manifest.is_file():
            continue
        grants = json.loads(manifest.read_text(encoding="utf-8"))
        patterns = grants.get("capabilities", {}).get("file_write", [])
        for pattern in patterns:
            seen += 1
            head = pattern.split("*", 1)[0]
            assert not _file_write_escapes_resolved_root(f"{head}src/x.py", pattern)
            other = 2 if pane != 2 else 1
            assert _file_write_escapes_resolved_root(
                f"/opt/bst-sa/agents/{other}/src/x.py", pattern
            )
    assert seen, "no live file_write grant was examined — the test asserted nothing"
