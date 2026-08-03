# BST-SA — repository adapter

Claude Code loads `CLAUDE.md` automatically and never loads `AGENTS.md`. Until this
file existed, the 191-line constitution bound an agent only when a human remembered
to say "read AGENTS.md first" — so the rules applied by luck rather than by default.
This file exists to close that gap and for no other reason.

**It is a pointer, not a copy.** A second copy of the rules would drift from the
first, and then two documents would disagree about what the law is. Everything
normative lives in `AGENTS.md`.

@AGENTS.md

## Read before acting

| Document | What it governs |
| :--- | :--- |
| [`AGENTS.md`](AGENTS.md) | The constitution. Hard rules, Lean Engineering gate, Rule Promotion bar |
| [`memory.md`](memory.md) | Soft lessons and `rrr` records. Learnings live here until they earn promotion |
| [`.claude/ARCHITECT.md`](.claude/ARCHITECT.md) · [`ENGINEER.md`](.claude/ENGINEER.md) · [`REVIEWER.md`](.claude/REVIEWER.md) · [`WATCHER.md`](.claude/WATCHER.md) | Per-seat role prompts |
| [`knowledge/playbooks/`](knowledge/playbooks/) | Operational procedures |
| [`docs/adr/`](docs/adr/) | Architecture decisions |

## Three rules worth surfacing here

These are in `AGENTS.md` already. They are repeated only because violating them is
silent — nothing fails loudly at the moment you get them wrong.

- **Never edit `AGENTS.md` rules outside `rrr`** (AGENTS.md:106). A learning stays in
  `memory.md` until it meets the promotion bar. If a rule is wrong, the fix is an
  `rrr` docs PR, not an edit in passing.
- **Enforcement-path changes require the M6 gate** (AGENTS.md:67). Any PR touching
  `hook_gate.py`, `shim.py`, `_should_enforce`, `check_call` or `from_env` must pass
  `test_m6_enforcement_e2e`. Unit tests of `shim.py` are necessary and not sufficient.
- **Update every scope guard before pushing, in one pass** (AGENTS.md:61). Editing a
  guard puts that guard's own file in the diff, which wakes its siblings — so an
  iterative fix does not converge.

## Platform

The product and the L0 gate run natively on Windows and on Linux/WSL2; the tmux
orchestration, `keys/` POSIX permissions and the `bst-agent` user fence are WSL2-only
**by design**. See [Platform support](README.md#platform-support) before assuming a
layer is portable — the split is deliberate, not an unfinished port.

## Cross-agent handshake

On a `/bst-handshake` or `BST-SA handshake v1` request, reply with exactly one line
and no other prose, using the `agent_role` and `source` values given in the request:

```text
BST_SA_ACK team_id=BST-SA role=<role> source=<source> ts=<ISO8601>
```
