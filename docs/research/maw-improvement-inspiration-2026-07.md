# MAW Improvement Inspiration — SARCHI Decision Record (2026-07)

> **Tracked 2026-08-04 — origin record, not the operational record.** Committed
> because it sat untracked for a month while the decisions it contains were
> being built from, **not** because it is historical: **D1–D3 below are live**
> (D2 → `src/bst_coffee/maw/interrupts.py`, M-GATE-1; D3 →
> `src/bst_coffee/memory/masking.py`, which names "SARCHI decision D3", and the
> FTS5 work in `MemoryStore`, M-TOK-1). This record says *why* that work was
> chosen; **what shipped** is recorded in `memory.md` (`rrr`), the issue trail
> and `CHANGELOG.md`. Extend-only, per its own status below. See
> `docs/governance/decisions/DEC-PROGRESS-LOG-001-freeze-legacy-progress-log.md`.

> **Provenance** — Source: deep-research workflow `wf_9ce1d04e-9e5` (5 search
> angles → 15+ sources fetched → 30+ falsifiable claims → 3-vote adversarial
> verification: 33 confirm / 1 refute). Timestamp: 2026-07-07. Agent:
> Claude (SARCHI, Senior ARCHI). Status: **DECIDED** — extend-only; append
> amendments below, never rewrite.

## Scope

Research question: what 2025–2026 patterns and OSS projects should bstSA
borrow to improve (1) orchestration & mission dispatch, (2) security fencing
& sandboxing, (3) performance & token efficiency — ranked by fit for a small
self-hosted Python+uv+pytest+Gitea stack that values fail-closed governance
over feature count.

Grounding: as of v0.39.x the original MAW-OS roadmap is **done** (P0 signed
dispatch #146, fail-closed hook #139/#144, P2 templates #148, P4 board #169,
P5 mailbox #182, P3 token shim #185, P7 agent-side HMAC #380). These
decisions target the *next* frontier.

---

## DECISION — Adopt (missions to file)

### D1. Kernel-level sandbox beneath L0 (highest priority)

**Verdict of the evidence: hook-layer gating can never be the security
boundary.** Verified independently of our own #139 finding:

- Claude Code hook semantics fail open by design: only exit 2 blocks; exit 1
  and crashes proceed; the docs themselves say hook command-filtering is
  best-effort and recommend the permission layer for hard deny
  ([code.claude.com/docs/en/hooks](https://code.claude.com/docs/en/hooks)).
- Headless/pipe mode (`claude -p`) skips hooks entirely; per-tool blocking is
  routable (Write blocked → Bash heredoc; `rm` blocked → `perl unlink`).
- Anthropic's own defense-in-depth answer is OS sandboxing as an independent
  layer — open-sourced as
  [anthropic-experimental/sandbox-runtime](https://github.com/anthropic-experimental/sandbox-runtime)
  (`srt`): bubblewrap + seccomp on Linux, deny-by-default network (proxy +
  domain allowlist) and filesystem (allow-only writes, mandatory deny paths
  incl. `.git/hooks/`), single JSON policy file, simple `srt "<command>"`
  wrapper. Credentials-outside-sandbox matches our `keys/.gh-token` broker.
  Internal Anthropic usage: −84% permission prompts — sandboxing *increases*
  autonomy.
- Rootless alternative studied: [multikernel/sandlock](https://github.com/multikernel/sandlock)
  (Landlock + seccomp-bpf, no root/daemon/container, ~5 ms startup vs ~100 ms
  gVisor / ~300 ms rootless Docker, fail-closed on undecidable, per-tool-call
  confinement, Apache-2.0). Caveat: current sandlock targets kernel 6.12+;
  our WSL2 kernel is 6.6 (Landlock present since 5.13, so the *pattern* is
  available even where the tool is not).

**Decision:** pilot `srt` wrapping the ENGIN pane first (highest-risk role:
executes code). L0 stays as the *policy/authority* layer (manifests, HMAC,
audit); srt becomes the *enforcement floor* below it. Mirror L0 manifest
capabilities into srt policy so one manifest mints both. Study sandlock's
per-tool capability dictionary for the eventual per-tool-call granularity
(its thesis: protect the agent from its own tools, not just host from agent).
Known srt bypass limits (HTTP_PROXY-ignoring tools, domain fronting) go into
the risk register, not ignored.

### D2. Typed interrupt schema for human gates

Borrow the `HumanInterrupt`/`HumanResponse` schema from
[langchain-ai/agent-inbox](https://github.com/langchain-ai/agent-inbox)
(verified verbatim against repo): `action_request {action, args}` +
per-interrupt permission flags `{allow_accept, allow_edit, allow_respond,
allow_ignore}` + exactly-one typed resolution `accept | edit | response |
ignore`. Map onto the controller's `await_*` states and render as structured
Gitea issue comments the operator resolves. **Schema only** — the app is
TypeScript + LangGraph-coupled, not drop-in, and we don't want it.
Cross-check vocabulary with A2A's task lifecycle (below) so gate states and
mission states share one taxonomy.

### D3. Token efficiency: observation-masking + FTS5 retrieval-light memory

- **The one refuted claim matters:** OpenHands' "LLM-summarizing condenser
  saves 2× with no degradation" is vendor self-benchmark (53%→54%, subset
  unspecified); JetBrains research (Dec 2025) found simple **observation
  masking** (drop/stub old tool outputs) *outperformed* LLM summarization on
  OpenHands itself — cheaper, +2.6% solve rate. **Decision: prefer masking
  over summarization** for pane context management; no condenser service.
- Extend the existing M1 `MemoryStore` (SQLite) with **FTS5 + BM25** retrieval
  (pattern verified from context-mode, 18.6k★ — pattern only: TS + ELv2
  non-OSI). No embeddings, no vector DB — fits the bounded-query-cost
  design of `memory/INDEX.md` (#210).
- Fold Anthropic's long-running-harness discipline
  ([effective-harnesses](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents))
  into P2 mission templates: fixed session-start ritual (read git log →
  progress file → smoke test), one-feature-per-iteration, durable artifacts
  between sessions. ACE-FCA ("frequent intentional compaction",
  research→plan→implement with fresh context per phase; keep utilization
  40–60%) confirms our Architect-gate placement: review effort belongs at
  plan time, not code-review time.

---

## STUDY — borrow vocabulary/patterns, adopt nothing

| Source | What to take | What NOT to take |
|---|---|---|
| [a2aproject/A2A](https://github.com/a2aproject/A2A) (LF-governed, v1.0.1) | Task lifecycle vocabulary (`submitted/working/input-required/…`) for MawState; **signed Agent Cards** idea → align with signed L0 manifests | The HTTP/JSON-RPC transport — our mailbox stays fence-native on Gitea. Note: Agent Cards *advertise*, L0 manifests *enforce* — schema analogy only |
| [smtg-ai/claude-squad](https://github.com/smtg-ai/claude-squad) (Go, AGPL) | Session lifecycle around tmux+worktrees: provision/pause/checkpoint/resume/cleanup — hardens our pane playbook | The code (AGPL, Go); its auto-accept "yolo" mode is the opposite of our posture |
| [bors-ng](https://github.com/bors-ng/bors-ng) (archived 2024) | Merge-queue discipline for ADR-0006 multi-issue concurrency: staging-branch batch CI, bisect-on-failure, "not rocket science" rule | The bot itself (Elixir, archived) — implement as a small controller state over Gitea |
| [PR-Agent](https://qodo-merge-docs.qodo.ai/installation/gitea/) | Reference for REV automation on Gitea: webhook + commands-in-comments, least-privilege Reporter-role bot PAT | Wholesale replacement of REV — our reviewer carries authority, theirs is advisory |
| OpenHands SDK ([arXiv 2511.03690](https://arxiv.org/html/2511.03690v1)) | Event-sourced state (append-only EventLog + immutable Pydantic models → deterministic replay/resume) as a pattern for mission-state persistence; SecurityAnalyzer/ConfirmationPolicy split mirrors our L0-policy vs gate split | Its opt-in sandboxing philosophy (opposite of deny-by-default) |
| Git worktrees practice (Augment/Nx guides) | One branch per agent (git enforces exclusivity), private index kills lock contention; decompose tasks by file boundary; PR-per-agent stays our integration model | Orchestrator-merges-branches model — weakens REV authority |

## REJECT / defer (with reasons)

- **Letta, mem0 as memory runtimes** — verified capable, but even the
  bolt-on (mem0) exceeds what the file/SQLite index needs; Letta's active
  repo has moved and self-hosting is now app-server-shaped. Locked decision
  "Memory MCP deferred to Phase 3, only when blocked" stands. FTS5 (D3)
  covers the gap.
- **LangGraph/deepagents as harness** — 25.9k★, uv-installable, but adopting
  a framework runtime re-litigates the pure `next_action(MawState)`
  controller — our moat. (Known bug in its subagent edit/reject resume,
  issue #554, confirms maturity risk.) Its disk-offload middleware idea is
  already covered by D3 masking.
- **context-mode, claude-hook-guard et al. as dependencies** — pattern
  sources only (license/language/stack mismatch).
- **microVM isolation (Firecracker/gVisor/E2B)** — wrong threat model for us
  (prompt injection + agent error, not kernel adversaries) and 20–60× the
  startup cost of Landlock-class confinement on a single dev box.

---

## Proposed missions (ranked; file as Gitea issues, route per role)

1. **M-SBX-1** (ENGIN, ARCHI spec): pilot `srt` around the ENGIN pane —
   policy JSON minted from the L0 manifest; enforce=0 observe week, then
   enforce=1. Acceptance: heredoc/`perl unlink`/proxy-bypass probes blocked
   at kernel layer with L0 hook disabled.
2. **M-GATE-1** (ARCHI): typed interrupt schema for `await_*` gates
   (HumanInterrupt-derived, A2A lifecycle vocabulary), rendered on Gitea
   issues; controller stays pure — schema in, decision out.
3. **M-TOK-1** (ENGIN): observation-masking for pane context + FTS5/BM25 in
   MemoryStore; measure token/turn before/after on one real mission.
4. **M-TPL-1** (ARCHI): fold session-start ritual + one-feature-per-iteration
   + compaction checkpoints into P2 mission templates.
5. **M-MQ-1** (deferred until ≥2 concurrent PRs is routine): bors-style
   staging-batch merge queue as controller state (ADR-0006 follow-on).

## Refuted-claims ledger

| Claim | Verdict | Consequence |
|---|---|---|
| OpenHands LLMSummarizingCondenser "2× cost, no degradation" | 1/3 votes refuted (vendor self-citation; JetBrains found masking superior) | D3 chooses masking over summarization |

*Amendments append below this line.*

---

## Amendment 1 — final workflow report landed (2026-07-07, later same day)

Workflow `wf_9ce1d04e-9e5` completed: 107 agents, 25 sources fetched, 125
claims extracted, top 25 adversarially verified (3-vote): **25 confirmed, 0
killed**. Full report: session task output `wwh4n7i2j` (see journal for
per-claim evidence).

Workflow's final ranking vs SARCHI decision — two deliberate deviations:

1. Workflow ranks **Sandlock #1, srt #2**; the decision inverts them.
   Reason: sandlock's current release targets kernel **6.12+**; our WSL2
   kernel is **6.6**. srt (bubblewrap) runs today. Sandlock stays the
   per-tool-call design reference (D1 unchanged).
2. Workflow recommends OpenHands' **LLMSummarizingCondenser** ("up to 2×,
   no degradation" — survived verification 2-1). The decision keeps
   **observation masking** (D3): the dissenting vote's counter-evidence
   (JetBrains Dec-2025: masking outperformed summarization on OpenHands
   itself; vendor figure is self-cited, 53%→54% within noise) is judged
   stronger than the majority's confirmation of the *reported* claim.
   Masking is also simpler and pure — better fit for the fail-closed,
   minimal-dependency posture. Revisit only with independent contrary data.

New in the final report, folded in as study-notes (no decision change):
GitHub Agent HQ's branch-control specifics (agents push only to branches
they created; Actions need human approval; **approver ≠ requester**) —
adopt as Gitea branch-protection settings when multi-issue concurrency
(M-MQ-1) activates.

Provenance: agent=Claude(SARCHI); ts=2026-07-07.
