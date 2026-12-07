# گزارش امنیت کارخانه توسعه BAIOS (`SECURITY_REPORT.md`)

## ۱. ممیزی کنترل‌های امنیتی در `AG-BAIOS-006` (`antigravity/mission-ag-baios-006`)

- **کنترل تأیید خودکار در زمان‌بند:** `MissionSchedule` و قید دیتابیس `CHECK (NOT auto_approve_low_risk OR (risk_level = 'low' AND agent_level <> 'A3'))` تضمین می‌کنند هیچ مأموریت `A3`، `medium`، `high` یا `critical` هرگز خودکار تأیید نشود و سطح `A4` طبق `ADR-075` در کل زنجیره رد گردد.
- **حفاظت از بودجه و مدل پولی:** `RunnerExecutionContext.invoke_ai` سقف `max_ai_calls_per_mission`، ایزوله‌سازی `tenant_id` و منع اجرای مدل زنده هنگام `require_live_model_disabled_dry_run=True` را به‌صورت fail-closed اعمال می‌کند.
- **عدم نشت اسرار/PII در خطای اجرا:** خطاهای handler تنها با نام نوع خطا (`runner_error:<ClassName>`) در چک‌پوینت ثبت می‌شوند تا متن خام استثنا شامل اسرار یا PII احتمالی در دیتابیس/Outbox ذخیره نگردد.

## ۲. ممیزی پس از #171 برای Mission Engine (`PR #170` - ادغام‌شده در `1f697a9`)

- **دامنهٔ ممیزی:** تغییرات `antigravity/mission-ag-baios-004` نسبت به `main` (`3628252d4a491a40debc9b2f9f8b038dd0d3ef86`): موتور مأموریت‌های حاکمیتی (`src/domains/missions/*`، `src/application/use_cases/mission_engine.py`، `src/infrastructure/repositories/mission_repository.py`، `src/infrastructure/tenancy/mission_store.py`)، متمرکزسازی مجوزها در `src/shared/role_policy.py`، سازگاری ADR-056 در رویدادها و `OutboxProcessor._EVENT_TYPES`، آزمون‌های یکپارچگی/بازیابی و آپلود JUnit در `.github/workflows/tests.yml`.
- **کنترل‌های امنیتی و حاکمیتی تاییدشده در `PR #170`:**
  - **سقف اختیار ADR-075:** تنها سطوح `A0..A3` مجاز هستند و `A4` هم در دامنه (`Mission.create`) و هم در قید PostgreSQL (`CHECK (agent_level IN ('A0', 'A1', 'A2', 'A3'))`) صراحتاً رد می‌شود.
  - **تفکیک نقش و کنترل دوگانه (Dual Control):** تمام عملیات نوشتن/اجرا در `MissionEngineService` از مسیر واحد `authorize_tenant_action` و `src/shared/role_policy.py` (`reader`/`writer`/`owner`؛ رد `service` و بافت تهی) عبور می‌کنند و برای سطوح `high`/`critical` الزام `requires_approval=true` و `approver_id != requester_id` هم در کد و هم در قید `CHECK` دیتابیس برقرار است.
  - **پالایش ورودی و جلوگیری از نشت PII/اسرار:** `validate_safe_text` الگوهای `sk-`، `gh*`، `AIza`، `Bearer`، URI دیتابیس، ایمیل، شماره‌های موبایل (`+989`/`0098`/`09` و ارقام فارسی/عربی) و کاراکتر NUL را پیش از ذخیره در عنوان و checkpoint رد می‌کند.
  - **عدم فعال‌سازی مدل پولی و دادهٔ واقعی:** پیش‌فرض `live_model_enabled=False` دست‌نخورده است و تمام آزمون‌ها از دادهٔ مصنوعی استفاده می‌کنند.

## ۲. ممیزی نهایی پیش از ادغام برای PR #171 (`integration/m85-antigravity-core` - ادغام‌شده در `3628252`)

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
