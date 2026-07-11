# REGISTER — BSTP-USER-001 · bPro User Account, Registration, Profile, Membership & Self-Service Portal Specification v1.0

> **Inbound artifact registration** (bst-sa ← bPro). This is the bst-sa-side
> registry record for a bPro-authored product specification. It is a *reference
> pointer with mapping metadata*, **not** a vendored copy: the full normative text
> and its source-of-truth remain in bPro. Per `TRANSFER-001` convention, bPro
> sources are read via Gitea API only and no agent writes the bPro tree — so this
> record must not be treated as the authoritative spec.
>
> **Status in bst-sa:** REFERENCE / NON-NORMATIVE for the MAW system. The spec is
> normative *for bPro* once promoted through bPro's own registry and roadmap.
> **Registered by:** SARCHI · 2026-07-11.
> **Provenance:** operator-provided baseline `BSTP-USER-001_bPro_User_Account_Registration_Profile_Membership_Self-Service_Portal_Specification_v1.0.md` (local, operator relay); no bPro Gitea object pinned at registration time.

---

## 1. Document Control (verbatim from source)

| Field | Value |
|---|---|
| Document ID | BSTP-USER-001 |
| Document Title | bPro User Account, Registration, Profile, Membership & Self-Service Portal Specification |
| Version | 1.0 |
| Status | BASELINE / READY FOR ROADMAP INTEGRATION & IMPLEMENTATION TASKING |
| Product Brand | bPro — Be Professional in Project Planning & Monitoring |
| Technical Codename | bstPlane |
| Artifact Type | Product Identity, Self-Service, User Experience & Application Contract Specification |
| Classification | Internal — Product, Architecture, Security & Delivery |
| Effective Date | 2026-07-10 |
| Primary Phase | Phase 1 — User & Account Experience Foundation |
| Initial Validation Tenants | Lao Universal Development (LUD), BizEra |
| Parent Requirements | BSTP-REQ-001 |
| Parent Architecture | BSTP-ARCH-001 |
| Tenant Security Baseline | BSTP-TENANT-001 |
| Authorization Baseline | BSTP-AUTHZ-001 |
| Application Security Baseline | BSTP-SEC-001 |
| API Contract Baseline | BSTP-API-001 |
| Event Baseline | BSTP-EVT-001 |
| Agent Baseline | BSTP-AGENT-001 |
| UX / Design Baseline | BPRO-DS-001 |
| Recommended Next Planning Artifact | BPRO-ROADMAP-001 |

---

## 2. SARCHI Knowledge Mapping

| Mapping Field | Value |
|---|---|
| Project | bPro (`bpro/bpro`) — external product; bst-sa is the governing agent system |
| Stage | bPro Phase 1 — User & Account Experience Foundation |
| Module | User Account · Auth Portal · My bPro · Membership/Invitation · Recommendation |
| Requirement | BSTP-REQ-001 (parent); BSTP-ARCH-001 (parent architecture) |
| Decision | USER-ADR-001 … USER-ADR-018 (§51); §54 Formal Artifact Decision |
| Evidence | §50 Exit-Gate scorecard — completion status **NOT_STARTED** at registration |
| Owner (content) | bPro Product / Architecture / Security |
| Registrant (bst-sa) | SARCHI |
| Version | 1.0 |
| Status | BASELINE (bPro); REFERENCE / NON-NORMATIVE (bst-sa) |
| Source of Truth | Priority 3 (Approved Requirement/Scope) once promoted in bPro's registry; until then treat as operator-relayed baseline |

---

## 3. Normative boundary (one-paragraph summary)

BSTP-USER-001 draws the product line between the **public/client portal**, the
**Auth Portal**, **My bPro** (the platform-global authenticated account &
personal-attention control center), the **Tenant Portal**, and **Platform Admin**.
Its central invariant chain: a **User Account is platform-global** and holds
zero-or-many **Tenant Memberships**, which are **Tenant-scoped** —
`AUTHENTICATED != AUTHORIZED`, `INVITED != MEMBERSHIP ACTIVE`,
`TENANT SELECTED != TENANT AUTHORIZED`, `RECOMMENDATION != AUTHORIZATION`,
`PREFERENCE != AUTHORIZATION`. My bPro aggregates cross-tenant personal work via
**per-tenant TenantContext fan-out**, never a runtime `BYPASSRLS`.

---

## 4. Section Index (§0–§54)

| § | Title | § | Title |
|---|---|---|---|
| 0 | Governance & Normative Status | 28 | Mentions |
| 1 | User Account Boundary | 29 | Approvals Waiting for Me |
| 2 | Identity vs Profile | 30 | Personal Notifications |
| 3 | Registration Policy | 31 | Upcoming Work |
| 4 | Controlled Sign-Up | 32 | Recommendation Contract |
| 5 | Invitation Registration | 33 | Rule-Based Recommendations |
| 6 | Contact Verification | 34 | Agent Recommendations |
| 7 | Sign-In Entry | 35 | Recommendation Authorization Boundary |
| 8 | Recovery | 36 | Personal Data / Export / Deletion |
| 9 | First-Time Onboarding | 37 | Developer & Integration Settings |
| 10 | User Profile | 38 | User Lifecycle |
| 11 | Tenant Member Profile | 39 | Suspension / Deactivation |
| 12 | Locale & Timezone | 40 | Identity Provider Adapter Boundary |
| 13 | Preferences | 41 | API / Command / Query Contracts |
| 14 | Notification Preferences | 42 | Domain Events |
| 15 | Account Security Portal | 43 | Data Model |
| 16 | MFA / Passkey Surface | 44 | RLS Classification |
| 17 | Session & Device Management | 45 | Security Tests (USER-SEC-001..025) |
| 18 | Linked Identity Management | 46 | Cross-Tenant Portal Tests (USER-XTEN-001..020) |
| 19 | Security Activity | 47 | LUD User Scenario |
| 20 | User Activity | 48 | BizEra User Scenario |
| 21 | Tenant Memberships | 49 | Implementation Roadmap (P1-U) |
| 22 | Pending Invitations | 50 | Exit Gate |
| 23 | Invitation Acceptance | 51 | Architecture Decisions Locked (USER-ADR-001..018) |
| 24 | Tenant Switching Entry | 52 | Traceability Summary |
| 25 | Leave Tenant Policy | 53 | Standards & Research Basis |
| 26 | My bPro Home | 54 | Formal Artifact Decision |
| 27 | My Work | | |

---

## 5. Architecture Decisions locked by this artifact (§51)

| ID | Decision |
|---|---|
| USER-ADR-001 | My bPro is the global user control center (above TenantContext) |
| USER-ADR-002 | User Account is platform-global (0..N memberships) |
| USER-ADR-003 | Tenant Membership is Tenant-scoped (existence ≠ access) |
| USER-ADR-004 | Identity, Profile, Membership, Member Profile & Role are separate |
| USER-ADR-005 | Controlled B2B registration first (public open registration disabled) |
| USER-ADR-006 | Invitation is not Membership |
| USER-ADR-007 | Tenant selection is not authorization |
| USER-ADR-008 | My bPro aggregates through per-tenant queries (no universal RLS bypass) |
| USER-ADR-009 | Account & Tenant preferences are explicitly scoped |
| USER-ADR-010 | Account Security Portal is first-class |
| USER-ADR-011 | Authentication provider is behind an adapter |
| USER-ADR-012 | OIDC authentication & SCIM provisioning remain separate |
| USER-ADR-013 | Recommendation is not authorization |
| USER-ADR-014 | Rule recommendations precede broad agent recommendations |
| USER-ADR-015 | No Professional Score |
| USER-ADR-016 | Account & Tenant recommendation persistence are separated |
| USER-ADR-017 | Personal data requests are governed workflows |
| USER-ADR-018 | P0 is not silently rewritten |

---

## 6. Implementation roadmap target (§49, §54)

Recommended integration: **`BPRO-ROADMAP-001` → workstream `P1-U — User Account & My bPro`**,
preserving the existing P0 evidence gate unless approved change control modifies it.

`P1-U0` Contracts → `P1-U1` Identity Adapter → `P1-U2` Profile/Security →
`P1-U3` Membership/Invitation → `P1-U4` My bPro Aggregator → `P1-U5` Notifications →
`P1-U6` Recommendations → `P1-U7` Data/Developer → `P1-U8` Security/Isolation/Evidence.

Exit gate (§50) is evidence-only; no document may claim `EXIT_GATE_PASSED`.
Release blockers include: My bPro runtime `BYPASSRLS`, invitation granting tenant
data pre-acceptance, tenant selection bypassing membership validation, and
recommendation execution bypassing the governed Command/Authz/RLS path.

---

## 7. Relation to existing bst-sa collaboration record

- `TRANSFER-001-controller-purity.md` — MAW controller-purity pattern → bPro Agent
  Run engine (outbound research, M-BPRO-1 T1). Relevant to §34 Agent Recommendations
  and §35 Recommendation Authorization Boundary here.
- `TRANSFER-003-execution-fencing.md` — MAW execution-fencing → bPro. Relevant to
  the governed Command / step-up / authorization pipeline referenced in §35/§41.
- bst-sa issue **#5** (M-BPRO-1) is the standing bPro collaboration mission thread.

---

## 8. Registration actions & open items

- [x] Registered inbound reference under `docs/collab/bpro/` (this file).
- [ ] Confirm the baseline exists in bPro's canonical **Artifact Registry** (§0) — bPro-side action, via Gitea.
- [ ] Integrate into **BPRO-ROADMAP-001** as the `P1-U` workstream (§49/§54) — bPro-side action.
- [ ] If a bPro Gitea object/commit is later pinned for this spec, add the pin to the Provenance line above.

> Registered per SARCHI Knowledge Governance (check-existing → no-duplicate →
> map → owner+version → status). Source-of-truth is bPro; this record is the
> bst-sa awareness pointer only.
