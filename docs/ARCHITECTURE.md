# BAIOS Architecture

---

Layer 1

Kernel
(هسته مرکزی)

وظیفه:

هماهنگ‌سازی کل سیستم

---

Layer 2

Shared

کلاس‌های مشترک

مانند:

BaseEntity

Result

ValueObject

Event

---

Layer 3

Domains

هر کسب‌وکار مستقل

مانند

Contract

Citizen

Business

Meeting

Workflow

Insurance

---

Layer 4

Application

هماهنگی بین Domainها

---

Layer 5

Infrastructure

Database

API

Message Broker

Storage

Authentication

---

Layer 6

AI Layer

AI Agents

LLM

RAG

Recommendation Engine

Prediction Engine

---

Layer 7

Presentation

Dashboard

Web

Mobile

ChatBot

Voice
Entity

↓

Domain Event

↓

Event Bus

↓

Event Dispatcher

↓

AI Coordinator

↓

Domain Agents

↓

Infrastructure

---

## IN-33 — Birthday Economy Engine (v1.0)

Status: owner-approved capability; proposed architecture, implementation pending. Approved 2026-12-03. Cross-domain capability of Value Engine / Sales Boost Engine and first candidate for Life Event Commerce Engine. Preserve Customer Club pilot and existing domain code. IN-33 is the approved working identifier; reconcile against the master catalog before assigning a permanent identifier if a collision is found.

### Product and boundaries
- Citizens voluntarily register their preferred birthday calendar and month/day, city, adult eligibility, interests, and granular opt-in for network birthday offers. No full DOB or year is required for matching; no imported customer data without purpose-specific permission. Initial pilot adults only; no sale of personal data.
- Daily scheduler (Asia/Tehran) creates annual BirthdayOpportunity events for eligible opted-in citizens; explicitly define Persian/Gregorian leap-date behavior and test it before launch. Upcoming 7-day visibility is optional and aggregate only.
- Authorized local merchants see eligible counts and scoped pseudonymous opportunity handles (only where specifically consented, no identity/phone/DOB, no cross-tenant correlation or bulk export; suppress small cohorts where disclosure is possible). Merchants submit offers against permitted audiences or scoped opportunities through BAIOS; citizen sees a single in-app inbox/wallet and chooses whether to redeem. No direct contact until separately authorized.
- Merchants define benefit, exact terms, capacity, validity, eligibility, per-campaign limits, and approval. BAIOS validates and ranks eligible offers, caps frequency, prevents spam, rechecks consent and capacity on delivery/claim/redemption, supports opt-out/block and deletion. All offers can be declined. Initially use approved templates/rules; AI drafting and ranking optional, no personal data to external models, no autonomous price/contract decisions.
- Claim creates a short-lived, opaque one-use redemption token/QR; atomic redemption under concurrency, merchant-bound authorization; no tokens/PII in logs. Offers expire; cancellation/reversal and attribution are auditable. No production payment or outcome billing in MVP.

### Architecture / contracts
Citizen & Consent Context -> Life Event Engine -> Opportunity Engine -> Offer/Matching Context -> Citizen Wallet -> Redemption & Outcome. Reuse identity/authorization, tenant isolation, PostgreSQL, UnitOfWork, transactional Outbox, retry/DLQ, Audit, policy and existing Customer Club interfaces after inspection. Keep citizen-network identity separate from tenant customer records; do not change Core generic abstractions unnecessarily.
Proposed aggregates: BirthdayPreference, ConsentGrant, BirthdayOpportunity, OfferCampaign, OfferDelivery, Redemption. Proposed events: BirthdayOpportunityDetected, BirthdayOfferPublished, BirthdayOfferDelivered, BirthdayOfferClaimed, BirthdayOfferRedeemed, BirthdayOfferRevoked. Minimal event payloads; reference IDs only, restricted access. Unique annual occurrence key (citizen, anniversary year/calendar), unique delivery (occurrence, campaign), and unique redemption token; use atomic domain + Outbox writes, provider idempotency and reconciliation. Consent revocation cancels pending delivery and blocks claim where appropriate; define already-accepted offer policy explicitly. Enforce tenant-scoped permissions server-side.
Integration: IN-05 Outcome Contract Engine only through versioned contracts after compatibility/security gates; verified redemption is not automatically incremental revenue. Measure incremental margin using a lawful comparison cohort. No financial settlement until independently accepted.

### Sequential implementation queue
1. IN33-01: reconcile catalog ID, inspect latest main, existing consent/identity/customer club/outbox and CI; architecture ADR, threat model, calendar and access rules; synthetic fixtures only.
2. IN33-02: birthday preference + consent + daily detection, PostgreSQL migration, annual idempotency and transactional Outbox; unit/integration tests.
3. IN33-03: merchant offer CRUD, approval, matching/eligibility, scoped opportunity projection, consent rechecks, quotas, expiration; isolation and abuse tests.
4. IN33-04: citizen inbox/wallet, claim, QR token and atomic redemption, cancellation/replay/audit; concurrency and access tests.
5. IN33-05: outcome reporting, IN-05 compatibility if accepted, baseline/control measurement, operational dashboards and alerting.
6. IN33-06: synthetic end-to-end rehearsal, independent security/architecture review, pilot readiness; proposed 20 merchants and 1000 opt-in adults in Hamedan, actual onboarding only after human release/privacy approval. Future bundles, auctions, birthday week, AI agent and other life events gated on pilot outcomes.

### Acceptance / governance
For each stage: dedicated branch and draft PR, baseline plus new pytest, exact-head memory and real PostgreSQL CI, no skipped required tests, independent review before merge. Test Jalali/Gregorian boundaries, leap dates, timezone, duplicate scheduler/replay, failed atomic writes, cross-tenant access, opt-out between enqueue/send, no-PII payloads, expired offers, double redemption, tampered token, rate limits and cancellation. Record SHA/CI evidence and blockers; no direct main changes, auto-merge, real citizen data or production deployment. Scheduled automation must respect reviewed executable mission allowlist and dependency gates; do not insert an unsupported profile into runtime queue. Do not displace current Mission 50 or other approved work.


---

## BAIOS-AF-ADS-001 — App Factory & Advertising Network

Owner-approved product direction, 2026-12-03. Planned, not production-ready. Preserve the existing Core and Customer Club pilot, IN-33 and Mission 50. See the [architecture addendum (FA)](BAIOS_App_Factory_Architecture_Addendum_v1.0_FA.md) and [integrated roadmap (FA)](BAIOS_PROJECT_ROADMAP_Updated_2026-12-03_FA.md).

Shared PWA runtime, versioned per-business manifest and opt-in network advertising; Free/Pro, sponsorship, revenue sharing, loyalty, logistics and cross-business commerce are gated by the AF-01–AF-12 acceptance matrix. No direct table sharing, payment settlement, production activation or automated merge without the applicable gates. The roadmap is historical plus planned work, not current CI evidence.
