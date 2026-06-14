"""Release helpers (#224): pure tag/version + CHANGELOG-section logic + a thin CLI.

The ``.github/workflows/release.yml`` workflow invokes this via
``python -m bst_coffee.release``, so CI exercises the **exact** pure functions the
tests cover. The pure helpers (:func:`tag_matches_version`,
:func:`changelog_section`) have no IO; :func:`main` is the thin impure seam (reads
``CHANGELOG.md`` / ``bst_coffee.__version__``, prints, exits).
"""

from __future__ import annotations

import sys


def tag_matches_version(tag: str, version: str) -> bool:
    """True iff ``tag`` equals ``version`` after stripping AT MOST ONE leading ``v``.

    Exact compare — ``v0.2.0`` vs ``0.20.0`` → False (no loose/substring match) and
    ``vv0.25.0`` vs ``0.25.0`` → False (only one ``v`` is stripped). Pure.
    """
    stripped = tag[1:] if tag.startswith("v") else tag
    return stripped == version


def changelog_section(changelog_text: str, version: str) -> str:
    """Return the ``## [version] — …`` CHANGELOG section, up to the next ``## [``.

    Anchored on the **exact** bracketed token ``## [{version}]`` (so ``0.2`` never
    matches inside ``0.25.0``); includes the section's trailing ``[#NNN]:`` link
    refs (everything until the next ``## [`` header). Raises ``ValueError`` if the
    version's section is absent — a notes-less release is a defect, so fail fast.
    Pure; returns the section stripped of surrounding blank lines with one trailing
    newline.
    """
    header = f"## [{version}]"
    lines = changelog_text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.startswith(header):
            start = i
            break
    if start is None:
        raise ValueError(f"no CHANGELOG section for version {version!r}")
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if lines[j].startswith("## ["):
            end = j
            break
    return "\n".join(lines[start:end]).strip() + "\n"


def main(argv: list[str] | None = None) -> int:
    """Thin CLI seam the workflow runs — impure (reads files / version, prints, exits).

    ``--check-tag <tag>`` compares ``<tag>`` to ``bst_coffee.__version__`` (which,
    after ``uv sync``, reflects the ``pyproject`` version — #188) → exit 0 on match,
    1 on mismatch. ``--notes <version>`` prints ``changelog_section`` of the local
    ``CHANGELOG.md`` → exit 0, or 1 if the section is absent.
    """
    args = sys.argv[1:] if argv is None else argv

    if len(args) == 2 and args[0] == "--check-tag":
        from bst_coffee import __version__

        tag = args[1]
        if tag_matches_version(tag, __version__):
            return 0
        print(
            f"tag {tag!r} does not match package version {__version__!r}",
            file=sys.stderr,
        )
        return 1

    if len(args) == 2 and args[0] == "--notes":
        from pathlib import Path

        try:
            section = changelog_section(
                Path("CHANGELOG.md").read_text(encoding="utf-8"), args[1]
            )
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(section, end="")
        return 0

    print(
        "usage: python -m bst_coffee.release "
        "(--check-tag <tag> | --notes <version>)",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
