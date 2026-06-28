# ADR-0002: Context Compression Gateway

## Status

Accepted — Phase-0 complete (this ADR + AGENTS.md discipline rule). Phases 1–5 gated on prerequisites. SARCHI 2026-06-28.

## Context

A "Context Compression Gateway" (Headroom-style token optimization — intercept raw
tool output, risk-classify it, compress the safe parts, keep a raw-recallable receipt)
was assessed. **Token waste is real:** two ~3.2M-token deep-research runs this session,
plus routinely large `gh` / `git diff` / `git log` outputs.

But three facts make building it now the over-engineering the Lean Gate (#253) and the
stage-gate (#263) exist to stop:

- **No interception point exists.** There is no Tool Hub / raw-tool-output capture pipe
  for a gateway to sit in front of.
- **No risk-tier classification exists** — nothing to drive a compress/keep-raw decision.
- **The gap is already mitigated by working discipline.** Explore reads excerpts, not
  whole files; the deep-research harness compressed 113→14 claims with the raw retained;
  greps are scoped; sub-agents return structured summaries, not raw context dumps.

So the value of building the machinery today is near-zero, and the cost is real.

## Decision

**Add the gateway to the roadmap; do only Phase-0 (measure + codify) now; gate Phases
1–5 on measured evidence + the prerequisites below. Readiness = Plan First.** This ADR
captures the assessment and codifies the existing discipline (AGENTS.md
§ *Token discipline*); it does **not** build the gateway.

### Risk-tier policy (target)

| Tier | Profile |
|---|---|
| Low | aggressive compression |
| Medium | balanced |
| High | conservative |
| Critical | **raw-first + human gate** |

**NEVER-COMPRESS invariants** (≡ the existing Lean-Gate HARD INVARIANTS — these pass
through RAW regardless of tier): errors · failed tests · stack traces · secrets-scan
findings · permission denials · governance conflicts · migration/rollback signals ·
financial anomalies · audit/legal evidence.

### Evidence model (target)

Raw-first, always — compression is a *view*, never a replacement. Each compression emits
a receipt:

```
{ raw_output_id, compressed_output_id, profile, ratio, risk_tier,
  agent, goal, task, tool_call_id, full_context_requested, recall_reason, receipt_id }
```

A `full_context_requested` recall is logged with its `recall_reason` → feeds the learning
loop (a frequently-recalled compression profile is too aggressive). It **rides on the
existing `l0/sink_server` append-only audit** (the one real foundation to extend, not a
new store). Fail-safe is **raw-first** — on any classification doubt or gateway error,
pass the raw output through, mirroring the L0 fail-closed posture (#139).

### Phased roadmap (each gated)

- **Phase-0 (now)** — measure token-heavy task-types + codify the discipline (this ADR +
  the AGENTS.md rule). No code.
- **P1** — advisory log/test compression behind the L0 sink.
- **P2** — a Tool-Hub interception point + the raw/compressed ledger.
- **P3** — risk-tier enforcement.
- **P4** — the recall→learning loop.
- **P5** — enterprise hardening.

### Prerequisites to graduate (from Phase-0)

1. A Tool-Hub / raw-output-capture interception point exists.
2. A risk-tier classification exists.
3. A formal receipt ledger exists (on the sink audit).
4. **Phase-0 evidence shows the waste is large + recurring + NOT discipline-fixable** —
   i.e. the AGENTS.md rule is *not already enough*.

## Consequences

- **Today:** near-zero value vs a real build cost — correctly deferred. The discipline
  rule captures the benefit at zero infrastructure.
- **At scale:** genuinely valuable **if** the gap proves out (the prerequisites measure
  exactly that), riding cheaply on the existing sink audit.
- **Invariant:** the gateway must **never hide a security or governance signal** —
  raw-first + the never-compress list are load-bearing, not optimizations.
