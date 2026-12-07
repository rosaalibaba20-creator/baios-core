# گزارش امنیت کارخانه توسعه BAIOS (`SECURITY_REPORT.md`)

## ۱. ممیزی نهایی پیش از ادغام برای PR #171 (`integration/m85-antigravity-core`)

- **دامنهٔ ممیزی:** بررسی کامل ۸۷ فایل تغییریافته بین `main` (`10c3fd4`) و `integration/m85-antigravity-core` (`acce5948`) شامل `M85 #166` (Migration 9 و Consent Lifecycle)، `AG-BAIOS-003 #169` (Event Envelope)، `AG-BAIOS-002 #168` (Business Memory) و `AG-BAIOS-001 #167` (Product AI Gateway).
- **ممیزان مستقل (`A07/A14`):**
  - بخش ۱ (M85 Migration 9، Consent Lifecycle، Staging و Presentation): `b70ff7c1-46df-46db-a55f-3c35e9d91eef` — ۰ یافتهٔ Critical، ۰ High، ۲ Medium، ۵ Low.
  - بخش ۲ (AI Gateway، Business Memory، Event Envelope و مستندات): `91cdb947-18d4-4677-942b-2d09f557747b` — ۰ یافتهٔ Critical، ۰ High در کد اجرایی (۴ High به‌روزبودن فایل‌های `.agents/factory/*`)، ۲ Medium، ۲ Low.
- **اصلاحات اعمال‌شده پس از ممیزی:**
  - رفع race هم‌زمانی `operation_id` بین اعضای مختلف در `SingleConsent._append` با `append_idempotent` (`ON CONFLICT (evidence_id) DO NOTHING`) و پاسخ قطعی `409 consent_operation_conflict`.
  - افزودن کنترل `granted_at <= %s` در `PostgresTenantMemoryRepository.list_active_entries` برای هم‌ارزی fail-closed با `MemoryConsent.is_active` و مخزن حافظه‌ای.
  - پشتیبانی `from_payload()` و ADR-056 در `BusinessMemoryRecorded`/`BusinessMemoryConsentRevoked` و ثبت آن‌ها در `OutboxProcessor._EVENT_TYPES`.
  - تکمیل بررسی `recorded_at` (`timestamptz`) و ایندکس یکتای فوری `baios_club_consent_evidence(evidence_id)` در `postgres_schema_is_ready`.
  - افزودن `latest()` به `ConsentEvidenceRepository` Protocol، پیام `consent_operation_conflict` در `club.js` و هم‌ترازسازی کامل فایل‌های `.agents/factory/*` و `docs/ROADMAP_STATUS.md`.

## ۲. کنترل‌های امنیتی تأییدشده در PR #171

- **عدم وجود مدل پولی و تماس بیرونی:** `live_model_enabled=False` پیش‌فرض در `AIGatewayPolicy`، صفر کلید API واقعی، صفر URL مدل بیرونی و صفر دادهٔ واقعی مشتری در کد و دیپلوی.
- **پالایش و حفاظت داده:** پالایش کلیدها و مقادیر PII/اسرار (شامل ارقام فارسی/عربی، `+989`/`0098`/`09`، توکن‌های `Bearer`/`sk-`/`gh*`/`AIza` و `\x00`) در `AI Gateway` و رد صریح آن‌ها در `Business Memory`.
- **کنترل دسترسی و جداسازی Tenant:** `authorize_tenant_action`، نگاشت `src/shared/role_policy.py` (`consent.withdraw` و `memory.*` با رد `service`)، ایزوله‌سازی `tenant_paths` در `http_api.py`، قیدهای کلید مرکب و `FOR UPDATE` در PostgreSQL و `Cache-Control: no-store` روی `/v1/`.
- **تضمین ایمنی CI و Staging:** `permissions: contents: read`، پین ۴۰کاراکتری Actionها، ممنوعیت skip در JUnit برای Memory/PostgreSQL/Chromium، فایل `.staging.env` با `0o600` و کانتینر غیرامتیازی (`USER 10001`, `cap_drop: [ALL]`, `127.0.0.1`).
