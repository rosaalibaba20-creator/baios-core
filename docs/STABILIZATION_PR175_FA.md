# BAIOS-INFRA-STABILIZATION-001 — ثبت شواهد مرحله ۱

تاریخ: ۱۸ دسامبر ۲۰۲۶ | جزء MVP: Core / Database / EventBus | مبنای کد: `f116a3099d3b83178df80381caa180e54d32c988` (PR #175، Draft)

## مرحله ۱ — اصلاح دو شکست قبلی

- اجرای ناموفق GitHub: [50128540930](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/50128540930)، روی همان head. حافظه 402 پاس/1 شکست؛ PostgreSQL 244 پاس/1 شکست؛ Chromium اجرا نشد.
- `test_in_memory_use_cases_propagate_correlation_id_to_event_bus`: شکست `RenewalNotEligible` با تاریخ انقضای ثابت ۱۰ دسامبر در ساعت واقعی ۱۸ دسامبر در تهران، محلی نیز بازتولید شد. ساعت فقط در همان تست روی ۷ دسامبر ثابت شد؛ رفتار تولید تغییر نکرد. بررسی `occurred_at` رویداد نیز افزوده شد.
- `test_v2_migration_upgrades_a_versioned_database`: جمع‌کردن ۹ ردیف در ۹ متغیر، با مهاجرت ۱۰ سازگار نبود. تاریخچهٔ کامل نسخه‌های ۱ تا ۱۰، حفظ رکورد اولیه و وجود جدول `baios_budget_ledger` اکنون صریحاً آزموده می‌شود.

## شواهد آزمون محلی

سورس PR175 از GitHub checkout شد؛ Python 3.12.16، PostgreSQL واقعی 16.2 (موقت، loopback، داده ساختگی، schema ایزوله)؛ هیچ داده تولیدی، مدل زنده یا سرویس پولی استفاده نشد.

| فرمان | نتیجه |
|---|---|
| `python -m pytest -q -m 'not postgres'` | 403 پاس، 0 شکست، 245 deselected، 0 skip |
| `python -m pytest -q tests/tests/test_postgres_schema.py::test_v2_migration_upgrades_a_versioned_database` | 1 پاس |
| `python -m pytest -q -m postgres` | 245 پاس، 0 شکست، 403 deselected، 0 skip |
| `git diff --check` | بدون خطای whitespace |

مجموع دو suite مستقل 648 پاس؛ تست هدف در مجموعه PostgreSQL نیز وجود دارد و دوباره جمع نشده است. Chromium محلی اجرا نشده. آزمون تغییرات روی CI شاخه مستقل و بازبینی انسانی پیش از ادغام لازم است. PR175 اصلی و main تغییر نکرده‌اند. امتیاز پیشرفت کلی جدید اعلام نمی‌شود؛ اختلاف 41.1% و 53.6% (امتیازهای تاریخی ۱۴مرحله‌ای) جداگانه بررسی می‌شود.

مرحله بعد: آزمون دفتر رزرو پایدار بودجه با چند اتصال، restart، idempotency، refund/commit، tenant و fail-closed؛ نه فعال‌سازی مدل واقعی یا استقرار تولید.
