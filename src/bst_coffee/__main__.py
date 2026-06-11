"""M8 CLI entry point: python -m bst_coffee <csv_path> (issue #111).

Thin shell over pipeline_run(): JSONL events to stderr (default emit),
one summary line to stdout, exit code derived from RunResult.
"""

from __future__ import annotations

import sys

from bst_coffee.pipeline_runner import pipeline_run


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python -m bst_coffee <csv_path>", file=sys.stderr)
        return 2
    try:
        run = pipeline_run(args[0])
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"Processed {run.rows_processed} rows. {run.rows_failed} failed.")
    return 1 if run.rows_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
