# گزارش امنیت کارخانه توسعه BAIOS (`AG-BAIOS-001`)

## نتیجهٔ بازبینی مستقل (عامل A07/A14)

- **شناسه مکالمهٔ بازبین:** `7a785a13-3340-4db4-9c0e-a8f132e8a483`
- **نتیجهٔ اولیه:** `PASS WITH NON-BLOCKING FINDINGS` (۰ یافتهٔ Critical؛ ۱ High، ۴ Medium، ۳ Low)
- **تأییدیهٔ پس از اصلاح (`4e80ab5`):** **`PASS`** — بازبین مستقل تأیید کرد هر ۸ یافته به‌طور کامل برطرف شده‌اند و رگرسیونی وجود ندارد (`328 passed, 217 deselected`).

## خلاصهٔ یافته‌ها و اصلاحات

| شدت | موضوع | اصلاح اعمال‌شده | تست متناظر |
| --- | --- | --- | --- |
| High | هجوم هم‌زمان probe در وضعیت `half_open` | رزرو تک‌پروب اتمیک `_half_open_probe_in_flight` همراه مصرف بودجه درون `_acquire_provider_slot()` زیر قفل | `test_gateway_rejects_unsafe_model_metadata_and_half_open_probe_failure_and_storm` |
| Medium | خواندن ساعت خارج از قفل | انتقال `_clock()` به داخل `self._lock` در `_acquire_provider_slot`، `_record_provider_failure` و `execute`/`metrics` | بررسی هم‌زمانی + زمان‌بندی پنجره |
| Medium | خطای `audit_sink` موجب کرش fallback می‌شد | محافظت `try/except` با ثبت لاگ محدود و بدون دادهٔ خام در `_record_audit` | `test_gateway_handles_unconfigured_oversized_cyclic_zero_budget_and_failing_sink` |
| Medium | پالایش‌نشدن کلیدهای Dict، پیشوند/پسوند کلیدهای PII و شماره‌های `0098`/خط‌تیره‌دار | پالایش کلیدهای نگاشت، الگوی مرزی برای `tel`/`telephone`، زیررشته‌های PII (`member_mobile`, `customer_phone`, `user_email`, `member_national_id`, `authorization_header`) و موبایل `0098`/جداکننده‌دار | `test_sanitizer_redacts_pii_and_secrets_and_enforces_size` |
| Medium | بررسی‌نشدن `model_id`/`provider` و `RecursionError` | اعتبارسنجی `contains_sensitive_content` روی `model_id`/`provider` و مهار `RecursionError` در `_prepare_context` | `test_gateway_rejects_unsafe_model_metadata_and_half_open_probe_failure_and_storm` |
| Low | پذیرش `NaN`/`inf`/`bool` در `AIGatewayPolicy` و import اضافی در `evaluation.py` | بررسی نوع دقیق `type(v) is int` و `math.isfinite`؛ حذف `Literal` بلااستفاده | `test_policy_rejects_invalid_bounds` |
| Low | پوشش تست موارد مرزی و مسیر بیمه | افزودن تست `context_too_large`، `provider_unconfigured`، `max_calls_per_window=0` و عدم نشت `policy_id` در `/v1/insurance/renewals` | `test_insurance_renewals_live_gateway_omits_policy_identifiers` |

## کنترل‌های فعال

- پیش‌فرض `live_model_enabled=False`؛ هیچ تماس پولی یا بیرونی فعال نیست.
- `/v1/ai-gateway/metrics` فقط برای نقش `owner` مجاز است (۴۰۱/۴۰۳ برای سایر نقش‌ها و هویت‌های scoped)، در `baios_access_audit` ثبت می‌شود و `Cache-Control: no-store` دارد.
- هیچ تداخلی با `postgres_schema.py` (Migration 9 در M85)، `IN-33` یا `App Factory` وجود ندارد.
