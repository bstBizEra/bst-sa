#!/usr/bin/env python3
"""Report whether ``memory/INDEX.md`` is current. Writes nothing.

The pre-push gate needs to answer "is the index stale?" without changing
anything. ``gen-memory-index.py`` cannot answer it: it always *writes*, and it
resolves its target from ``__file__`` rather than from its arguments — the
documented ``gen-memory-index.py . memory.md`` form takes arguments it ignores
entirely. Calling it from a check would therefore rewrite the real index as a
side effect of asking a question, which is not a trade a gate gets to make.

This reuses the generator's own pure ``build_index`` so the two can never
disagree about what "current" means, and compares the result to the file.

Usage:  check-memory-index.py [repo_root]
Exit:   0 current · 1 stale (diff summary on stderr) · 2 cannot tell
"""

from __future__ import annotations

import glob
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load_generator():
    """Import the hyphen-named generator by path (not an importable module name)."""
    spec = importlib.util.spec_from_file_location(
        "gen_memory_index", HERE / "gen-memory-index.py"
    )
    if spec is None or spec.loader is None:
        raise ImportError("cannot load scripts/gen-memory-index.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(argv: list[str]) -> int:
    repo_root = Path(argv[1]).resolve() if len(argv) > 1 else HERE.parent

    memory_md = repo_root / "memory.md"
    index_md = repo_root / "memory" / "INDEX.md"
    if not memory_md.exists():
        print(f"check-memory-index: {memory_md} not found", file=sys.stderr)
        return 2
    if not index_md.exists():
        print(
            f"check-memory-index: {index_md} missing — index is stale", file=sys.stderr
        )
        return 1

    # Narrow, not blind: a missing/unreadable/broken generator, or one that no
    # longer exposes build_index. Exit 2 ("cannot tell") rather than 1 — reporting
    # a stale index because the checker itself broke would send someone to
    # regenerate a file that was fine.
    try:
        build_index = _load_generator().build_index
    except (ImportError, OSError, SyntaxError, AttributeError) as exc:
        print(f"check-memory-index: {exc}", file=sys.stderr)
        return 2

    rrr_files = [
        (Path(p).name, Path(p).read_text(encoding="utf-8"))
        for p in sorted(glob.glob(str(repo_root / "memory" / "rrr-*.md")))
    ]
    expected = build_index(memory_md.read_text(encoding="utf-8"), rrr_files)
    actual = index_md.read_text(encoding="utf-8")

    if expected == actual:
        return 0

    exp_lines, act_lines = expected.splitlines(), actual.splitlines()
    print(
        f"check-memory-index: {index_md} is stale "
        f"({len(act_lines)} lines on disk, {len(exp_lines)} expected)",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
