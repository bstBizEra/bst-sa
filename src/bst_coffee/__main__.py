"""M8 CLI entry point: python -m bst_coffee <csv_path> (issue #111).

Thin shell over pipeline_run(): JSONL events to stderr (default emit),
one summary line to stdout, exit code derived from RunResult.

Also ships as the ``bst-pipeline`` console script (#442). That is why ``--help``
is handled explicitly: the argument parsing here is hand-rolled, so before #442
``bst-pipeline --help`` would have tried to open a CSV named ``--help`` and
exited 2. A command a user cannot ask for help from is not a shipped command.
"""

from __future__ import annotations

import sys

from bst_coffee.pipeline_runner import pipeline_run

USAGE = "usage: bst-pipeline <csv_path>   (also: python -m bst_coffee <csv_path>)"

_HELP = f"""{USAGE}

Run the coffee-cost pipeline over one CSV of green-coffee price rows.

Emits one JSONL run event per row to stderr and a single summary line to
stdout.

Exit codes:
  0  every row processed
  1  the run completed with at least one failed row
  2  bad usage, or the CSV is missing / unreadable / malformed
"""


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args and args[0] in ("-h", "--help"):
        print(_HELP, end="")
        return 0
    if len(args) != 1:
        print(USAGE, file=sys.stderr)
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
