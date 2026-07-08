# Mission acceptance evals (D4, issue #6)

Machine-checkable acceptance evals for eval-first missions. An eval is an
executable test with an exit code — prose acceptance criteria do not qualify.

## Conventions

- **Naming:** one file per mission — `tests/evals/test_<mission_id>_evals.py`
  (e.g. `test_m_loop_1_evals.py` for M-LOOP-1).
- **Marker:** every eval test carries `@pytest.mark.mission_evals`
  (registered in `pyproject.toml` `[tool.pytest.ini_options] markers`, so
  `-m mission_evals` is never a silent no-op).
- **Lifecycle:** ARCHI defines the exact node-ids in the plan's
  `## Acceptance evals` section; the SARCHI +1 approves them; the ENGIN inner
  loop terminates only on `uv run pytest -m mission_evals -k <mission_id>`
  green (then the full suite); REV re-runs the same command and cites exit
  codes in the verdict.
- **Standing dataset:** repeat-failure patterns promote into
  `tests/evals/standing/` — the convention is documented now; the directory is
  populated by future rrr / feedback-synthesis passes, not by mission PRs.
