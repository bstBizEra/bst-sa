# Security policy

BST-SA is a learning project. The `bst-coffee` CLI is practice code; the part with
real security weight is the **L0 fence** (`src/bst_coffee/l0/`), which limits what
fenced agent seats may run. The fence is experimental: treat it as defence in
depth, not as a security boundary on its own.

## Supported versions

Only the latest commit on `main` is supported. Fixes are not backported.

## Reporting a vulnerability

Email **devops@bizera.la** with:

- what you found and where (file and line, or commit);
- how to reproduce it, ideally the exact command or input;
- what it lets an attacker do.

Please do not open a public issue or pull request for a vulnerability until it
is fixed. If you find a credential or token in this repository or its history,
report its location only; do not use it.

Reports are handled on a best-effort basis; there is no response-time guarantee.

## In scope

- Bypasses of the L0 fence: a command that `_bash_exec_hazard` or the capability
  check should refuse but allows (`src/bst_coffee/l0/shim.py`, `hook_gate.py`).
- Problems in the GitHub Actions workflows (`.github/workflows/`).
- Secrets or personal data committed to the repository.

## Out of scope

- The `bst-coffee` pricing logic itself.
- Findings that need an attacker who already controls the operator's account
  or machine.
