# DEC-STAGE-003 — Stage 3 Requirement & User Story Mapping

- **Date:** 2026-06-23
- **Status:** Accepted (operator-directed)
- **Responsible agent:** ARCHI
- **Follows:** `DEC-STAGE-002` (Product Scope), `DEC-STAGE-001` (Foundation Ready)

## Decision

Record the **Stage 3 requirement method** at `docs/governance/stage-3-requirement-mapping.md`:
the definition, the BR/FR/NFR/US/AC + Given-When-Then **format as a convention**, the
requirement-quality gate, and the reconciliation showing **bstSA's requirement baseline is
GitHub-issue-native** (issue = requirement, ARCHI plan = acceptance criteria, issue↔PR↔ADR/
DEC↔rrr↔CHANGELOG = traceability, the Loop = review/approval).

**Deliberately do NOT generate a filled-in requirements catalog** (BR-001…FR-NNN…US-NNN +
traceability matrix). The BR/FR/US/AC format applies to *new* features and to repos bstSA
builds (the portable kit).

## Reason

Stage 2 (`DEC-STAGE-002`) established bstSA's product is the MAW OS, already built (11/12
modules exist), with the 12-module app deferred. Writing a forward requirements baseline +
traceability matrix for already-shipped or explicitly-un-chosen software is
requirements-theater — the exact over-engineering the Lean Gate (#253), the Stage-Gate
(#263), and this Stage's own "must not do" forbid. bstSA's real, lightweight requirement
system (issues + the Loop + the DEV Glossary) already satisfies Stage 3's intent.

## Scope

The Stage-3 requirement *method and format* for bstSA and for new repos bstSA bootstraps
(the portable kit's Stage-3 — DEV Glossary `regulation.md` §10).

## Included

- `docs/governance/stage-3-requirement-mapping.md` (method + format-as-convention +
  issue-native reconciliation + the requirement-quality gate + must-not-do).
- This decision record. Status: **Requirement Method Defined**.

## Excluded (deferred / rejected)

- A filled-in BR/FR/NFR/US/AC catalog + traceability matrix for the existing OS or the
  deferred app (theater / over-engineering).
- The template's `docs/03_requirements/` 10-file numbered tree and top-level `evidence/`
  (fork / L0 collision) — reuse `docs/governance/` + `docs/governance/decisions/`.
- A `v0.3.0-requirement-baseline` tag (bstSA is v0.35.0; a fresh-repo artifact that would mislead).

## Impact

Stage 3 has a recorded method and a reusable requirement format, without manufacturing
documentation for software that already exists or was deferred. NO-BUMP docs; zero code.

## Risks

Reading this as "requirements are skipped" (mitigated: §2–§4 show the issue-native baseline +
the quality gate is the existing Loop); doc bloat (mitigated: one consolidated doc).

## Provenance

Operator-supplied Stage-3 template, assessed and reconciled to bstSA's issue-native reality
2026-06-23. Builds on `DEC-STAGE-002` and `DEC-DEV-GLOSSARY-001`.
