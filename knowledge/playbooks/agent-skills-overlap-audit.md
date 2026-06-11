# Overlap audit: addyosmani/agent-skills vs the BST-SA constitution

> Source: <https://github.com/addyosmani/agent-skills> (24 skills, ~54k stars, actively maintained;
> audited 2026-06-11). Doctrine applied: **distill, don't install** — "No wholesale imports.
> Copy the minimal piece and test it" (AGENTS.md) + adopt-only-when-blocked (Phase 3 gate).

## Verdict

**Learn: yes. Install: no.** The majority of the engineering-discipline skills are already
BST-SA hard law in stronger, enforced form (our rules carry promotion provenance and CI/guard
teeth; a skill file is advisory). Three skills contain genuinely net-new material, distilled
below as soft-lesson candidates — they enter `memory.md` ledger like any learning and must earn
promotion through the § Rule Promotion bar. No skill files are vendored.

## Coverage table (the 24 skills)

| Skill | BST-SA equivalent | Coverage | Net-new worth taking |
| --- | --- | --- | --- |
| code-review-and-quality | REVIEWER.md plan-enforcer + verdict checklist | ~90% | — |
| planning-and-task-breakdown | ARCHITECT.md + plan format + pre-flight math rule | ~90% | — |
| test-driven-development | "Tests first" hard rule; plan defines green | ~90% | — |
| git-workflow-and-versioning | Git Conventions + Version Policy (SemVer) | ~90% | — |
| incremental-implementation | Small PRs + one-task-at-a-time hard rules | ~90% | — |
| spec-driven-development | issue-with-ACs-and-test-list IS the spec | ~85% | — |
| documentation-and-adrs | rrr + memory.md + playbooks (different shape, same job) | ~80% | — |
| **doubt-driven-development** | require-artifact rule + REV fresh-eyes | ~60% | **Yes — see below** |
| **debugging-and-error-recovery** | no-red-CI rule + soft-lesson ledger + (global) Pattern Bridge | ~70% | **Yes — see below** |
| **context-engineering** | AGENTS.md/memory.md/playbooks hierarchy + /compact habit | ~70% | **Yes — see below** |
| code-simplification | REV "no taste reviews" covers half; rest unneeded now | ~50% | not blocked |
| ci-cd-and-automation | CI-as-judge + guards | ~75% | — |
| security-and-hardening | L0 layer + fail-closed doctrine (stronger than the skill) | ~85% | — |
| observability-and-instrumentation | log_emit + JSONL events (M5) | ~70% | not blocked |
| remaining 10 (frontend, perf, browser-testing, shipping, api-design, deprecation, idea-refine, interview-me, source-driven, using-agent-skills) | out of current scope | — | Phase-3 gate: adopt only when a real task is blocked |

## The three distillations (soft-lesson candidates, 0 applications each)

1. **Doubt-driven: the non-trivial-decision trigger list.** Materialize an adversarial,
   fresh-context check *in flight* (not just at REV time) when a change: introduces branching
   logic; crosses a module boundary; asserts what the compiler can't verify (ordering,
   idempotence, invariants); or has irreversible blast radius. Our require-artifact rule covers
   stale *inputs*; this covers confident *outputs*. Explicit NOT-list (mechanical ops, clear
   instructions, one-liners) prevents doubt-everything paralysis.
2. **Debugging: the stop-the-line rule.** On any unexpected failure: STOP feature work →
   PRESERVE evidence → diagnose by triage (reproduce → isolate → root-cause) → fix → GUARD
   against recurrence → only then resume. We already do the GUARD step well (soft-lessons,
   watch items); the net-new part is the explicit *halt-and-preserve-evidence* posture before
   touching anything. (Tonight's pane-3 silent-failure merge is exactly the miss this targets.)
3. **Context engineering: the 5-level hierarchy as a diagnostic.** Rules files → spec docs →
   relevant source → error output → conversation history. When agent output degrades, check
   which level is missing or stale *before* blaming the model. Maps cleanly onto our stack
   (AGENTS.md / issue+plan / worktree / CI output / pane history) — useful triage vocabulary
   for the fenced-pane era.

## Adoption protocol

These three enter the ledger at **0 applications**. They get cited in rrrs when applied; the
promotion bar (≥3 clean applications / 2 prevented-failure recurrences / 1 revert) decides if
any becomes a hard rule. Source cited per provenance discipline. Re-audit the upstream repo
only when a real task is blocked — not on stars.
