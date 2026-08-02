"""Tests for the release helpers (#224) — pure tag/version + CHANGELOG extraction.

The .github/workflows/release.yml YAML is not unit-tested, but it invokes these
functions via `python -m bst_coffee.release`, so these cover the exact code path.
"""

from __future__ import annotations

import pytest

from bst_coffee.release import changelog_section, main, tag_matches_version

_CHANGELOG = """\
# Changelog

## [0.26.0] — 2026-06-14

### Added

- Newest thing ([#224]).

[#224]: https://github.com/BizEraERP/bst-sa/issues/224

## [0.25.0] — 2026-06-14

### Added

- Middle thing ([#222]).

[#222]: https://github.com/BizEraERP/bst-sa/issues/222

## [0.24.0] — 2026-06-13

### Added

- Older thing ([#220]).
"""


@pytest.mark.parametrize(
    "tag, version, expected",
    [
        ("v0.25.0", "0.25.0", True),
        ("0.25.0", "0.25.0", True),
        ("v0.25.1", "0.25.0", False),
        ("v0.2.0", "0.20.0", False),  # no loose/substring match
        ("vv0.25.0", "0.25.0", False),  # only ONE leading 'v' is stripped
    ],
)
def test_tag_matches_version(tag: str, version: str, expected: bool) -> None:
    assert tag_matches_version(tag, version) is expected


def test_changelog_section_extracts_newest() -> None:
    """The first section extracts, including its [#NNN]: refs, and stops at next '## ['."""
    section = changelog_section(_CHANGELOG, "0.26.0")
    assert section.startswith("## [0.26.0]")
    assert "Newest thing" in section
    assert "[#224]: https://github.com/BizEraERP/bst-sa/issues/224" in section
    assert "0.25.0" not in section  # did not bleed into the next section
    assert "Middle thing" not in section


def test_changelog_section_extracts_middle() -> None:
    """A MIDDLE version extracts only its own block (bounded both sides)."""
    section = changelog_section(_CHANGELOG, "0.25.0")
    assert section.startswith("## [0.25.0]")
    assert "Middle thing" in section
    assert "[#222]:" in section
    assert "Newest thing" not in section
    assert "Older thing" not in section


def test_changelog_section_absent_raises() -> None:
    """An absent version → ValueError (a notes-less release is a defect)."""
    with pytest.raises(ValueError, match="9.9.9"):
        changelog_section(_CHANGELOG, "9.9.9")


def test_changelog_section_no_false_prefix_match() -> None:
    """'0.2' must NOT match '## [0.26.0]' / '## [0.25.0]' / '## [0.24.0]'."""
    with pytest.raises(ValueError):
        changelog_section(_CHANGELOG, "0.2")


def test_main_check_tag_match(monkeypatch: pytest.MonkeyPatch) -> None:
    """--check-tag exits 0 when the tag matches __version__ (with or without 'v')."""
    monkeypatch.setattr("bst_coffee.__version__", "1.2.3")
    assert main(["--check-tag", "v1.2.3"]) == 0
    assert main(["--check-tag", "1.2.3"]) == 0


def test_main_check_tag_mismatch(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    """--check-tag exits 1 on a mismatch with a clear stderr message."""
    monkeypatch.setattr("bst_coffee.__version__", "1.2.3")
    assert main(["--check-tag", "v9.9.9"]) == 1
    assert "does not match" in capsys.readouterr().err


def test_main_notes_prints_section(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    """--notes prints the version's CHANGELOG section from the cwd's CHANGELOG.md."""
    (tmp_path / "CHANGELOG.md").write_text(_CHANGELOG, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert main(["--notes", "0.25.0"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("## [0.25.0]")
    assert "Middle thing" in out
    assert "Newest thing" not in out


def test_main_notes_absent_exits_1(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    """--notes for an absent version → exit 1 with a clear Error:."""
    (tmp_path / "CHANGELOG.md").write_text(_CHANGELOG, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert main(["--notes", "9.9.9"]) == 1
    assert "Error:" in capsys.readouterr().err


def test_main_usage_exits_2() -> None:
    """Missing/garbled args → usage, exit 2."""
    assert main([]) == 2
    assert main(["--check-tag"]) == 2
