# IN33-01 — Birthday Economy: domain boundary and threat model

Status: proposed for independent review; not implementation acceptance.
Owner-approved parent architecture: Core #154, merge 10c3fd4cd48d58db9e4912be95ba988df88d36af. Team tracking: baios-ai-team#29 and #30. Identifier IN-33 remains a working ID until master catalog reconciliation. Preserve Mission 50 and current Customer Club pilot. No production data, sends, or billing.

## Observed baseline and integration gaps

The following files were inspected at 10c3fd4cd48d58db9e4912be95ba988df88d36af; revalidate against the candidate's actual base before implementing.

| Existing boundary | Observed behavior | IN-33 decision |
| --- | --- | --- |
| src/application/use_cases/customer_club.py and src/domains/customer_club/membership.py | Enrollment requires literal True consent; Member stores member_id, mobile, first_name, joined_at. Lookup is by normalized mobile. | Membership consent does not authorize network marketing. Create distinct citizen identity and purpose-specific revocable grant. Never copy member mobiles into audience projections. |
| src/presentation/sandbox_identity.py and src/shared/tenant_context.py | Sandbox supports optional tenant scope; TenantContext validates nonzero UUIDs and compares resource tenant. | Require authenticated tenant scope at every merchant boundary; no default tenant, no trust in request body tenant. Sandbox identity is not production identity. |
| src/bootstrap/container.py | Existing repository provider, UoW, dispatcher and Outbox wiring. | Reuse ports after contract inspection; add a domain-specific repository, do not extend unrelated club Member. |
| src/application/use_cases/customer_club.py | Uses UoW.run for membership and activity plus Outbox save; reporting uses Asia/Tehran. | Atomic opportunity plus Outbox record; use same timezone convention but a separate scheduling policy. |
| src/infrastructure/outbox/outbox_processor.py | Fixed event-type registry; unknown type fails dispatch, PostgreSQL processing uses lock and UoW. | Register and version birthday events only together with compatible consumer/worker tests. Never enqueue a type unsupported by deployed workers. |
| tests/tests/test_customer_club.py and tests/tests/test_postgres_outbox_integration.py | Existing concurrency, rollback, replay and restart tests. | Preserve regressions; add birthday-specific unique constraints, opt-out race and replay tests in both applicable backends. |

Core post-merge CI 47118723421 had successful Memory and PostgreSQL jobs for the architecture baseline. This is not birthday feature acceptance.

## Proposed decisions for MVP

1. New bounded context: birthday opportunity preferences, consent, occurrence, offer delivery and redemption. Initial implementation scope IN33-02 is only preferences, consent, date matching and atomic occurrence/outbox; subsequent stages have distinct acceptance gates.
2. Citizen identity is opaque, independent of tenant club membership. Merchant sees aggregate counts only by default; individual scoped handles are disabled until separate explicit consent and cohort-risk review. Merchant never receives date of birth, mobile, year, or identity by default. No real data on public branches, model prompts, event payloads or logs.
3. Consent has purpose, scope, version, grant/revoke timestamps and actor. Adult eligibility is a separately attested prerequisite, not inferred from birthday day/month. Fail closed for missing, expired, withdrawn or uncertain consent. No external notification until approved; recheck consent within delivery transaction and at dispatch, with documented race semantics.
4. Date representation: calendar enum (Gregorian or Solar Hijri), month/day, no year required. Calculate Tehran local date from aware UTC instant; do not accept a naive timestamp. On nonexistent anniversary dates, skip the occurrence in that year in V1 rather than shift without permission. This is a proposed product choice requiring review. Persian conversion must use an independently reviewed calendar implementation and version-pinned fixtures before enabling Persian detection. No guessed conversion or new dependency without review.
5. One occurrence per citizen per Tehran-local calendar year in their selected calendar; calendar preference changes must not allow a second campaign within the same already-awarded anniversary window. Store stable occurrence and policy version; specify preference-change lock/transition in implementation before deployment. Database uniqueness and transactional retry, not a process-only lock, protect duplicate emission. Offer delivery later has unique occurrence/campaign and redemption unique opaque token.
6. No billing, SMS, direct contact, or merchant-side raw birthday list in V1. IN-05 integration later uses separately approved versioned contracts and causal measurement, not gross redemption attribution.

## Threat model and required negative tests

| Threat | Mitigation / acceptance test |
| --- | --- |
| Merchant enumerates citizens or combines handles across stores | Server-side tenant checks, opaque tenant-bound identifiers, no bulk export, low-cohort suppression; two-tenant adversarial tests. |
| Reuse of membership consent | Separate consent grant, deny missing/withdrawn grants, assert club enrollment alone never creates an opportunity. |
| Retry or concurrent scheduler creates multiple events | Unique DB key, transactional outbox, deterministic retry semantics; two concurrent transactions and rollback tests. |
| Unknown event causes worker failures | Versioned registry compatibility, replay with old types, reject unregistered event before commit; verify retry/dead-letter behavior. |
| Calendar conversion or timezone error | Tehran midnight cases, leap-day rules, Persian year boundaries, aware timestamp only; fixed reference calendar fixtures. |
| Consent revoked while queued | Recheck at dispatch; cancellation and deterministic transaction ordering; no send after committed revocation where dispatcher controls send. Document unavoidable already-in-flight delivery boundary. |
| Log or model exposure | Synthetic identifiers only in tests, no mobile/full DOB/QR tokens in audit metadata, redaction and payload assertions. |
| Fake acceptance or premature next stage | Exact-head CI, independent reviewer and merge/accepted evidence; no acceptance written by model output alone. |

## Acceptance checklist for IN33-01

- [x] Inspect named baseline identity, membership, UoW, Outbox and regression tests.
- [x] Record boundary decisions, threat model and proposed date policy.
- [ ] Reconcile master innovation catalog ID and verify current main has no conflicting birthday capability.
- [ ] Independent architecture/privacy review of this ADR, especially calendar choice, consent revocation and cross-tenant identity.
- [ ] Confirm exact candidate CI and reviewed merge, then record accepted evidence through a trusted gate.
- [ ] IN33-02 remains gated until prior acceptance; no automatic changes to the current pilot or production configuration.

This document does not implement the birthday engine or enable an agent. It is the first concrete stage artifact, with unresolved gates deliberately visible.

## Status reconciliation — 2026-12-23

- **Current `main` baseline:** `ba49213a1a00861a1e5c4ce036e2b7b1d81ce707` (CI [`51287543650`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51287543650): **SUCCESS**; PR #208 exact-head suite [`51285898507`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51285898507): `535` Memory + `19` staging `unittest` + `8` staging `pytest` + `285` PostgreSQL 16 + `2` Chromium, 0 failed, 0 skipped).
- **Conflicting capability check:** Verified on `origin/main` (`ba49213`) that `src/` and `tests/` contain **no** birthday/IN-33 implementation.
- **Related PR decisions (2026-12-23):**
  - **PR #155** (this ADR): kept open for independent review and updated with today's status.
  - **PR #157** (`spike/in33-birthday-eligibility`): kept open as an isolated synthetic spike.
  - **PR #156** (App Factory & Ad Network): closed as superseded by Product Factory.
- **Relevant core policies and capabilities now on `main` (not IN-33 acceptance):**
  - Owner-approved policies in `docs/L4_HUMAN_ACTIONS_FA.md` (PR #190, `4059f38`): retention/deletion (12-month inactivity anonymization, deletion request executed within 7 business days, backup purge within 30 days, non-personal audit logs max 12 months), official small-count suppression threshold **`5`** (no longer provisional), and pilot recovery targets **`RTO ≤ 4h` / `RPO ≤ 24h`**.
  - Scoped tenant club now includes `baios_tenant_club_consent` (append-only consent ledger, D02 visibility hiding after withdrawal), `baios_tenant_club_deletion_requests` (`pending_owner_policy` → `completed`, PR #186/#193), inactivity anonymization (PR #198), `baios_tenant_audit.recorded_at` and retention CLI (PR #197/#199), bounded `trace_request` and validated `get_pending_ids` (PR #202/#204), and non-nil scope checks on `OutcomeStore`/`OutcomeProjection` (PR #205/#207).
- **Real-data / MVP L4 gate:** Overall L4 status remains honestly **HOLD / NO-GO** pending independent human review, real shop 18-step rehearsal, legal review of consent and retention wording, and target-host restore drill. IN33-01 remains **proposed** (not accepted/merged) and IN33-02 remains gated. No real data, live model, external messaging, or new costs are authorized.
