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

## مرحله ۲ — مدیریت پایدار شمار اجرای مأموریت و تلاش فراخوانی مدل

نامزد زیرساختی، نه استقرار واقعی. سقف‌ها **تعدادی و در پنجره زمانی با scope و tenant** هستند؛ قیمت توکن، بودجه ریالی یا صورتحساب واقعی مدل تأیید نشده است. پیکربندی سقف/پنجره بین workerهای یک tenant باید یکسان و کنترل‌شده بماند؛ سقف سراسری سازمان بین همهٔ tenantها و مدیریت صورتحساب بیرونی هنوز کار مستقل است. `AIGateway` سفارشیِ صریحاً تزریق‌شده در Container همان قرارداد قبلی را حفظ می‌کند؛ برای مدل زنده آینده باید `DurableAICallGuard` و تنظیمات امن اجباری/بازبینی شوند. هرگونه مدل زنده، پرداخت یا deployment همچنان غیرفعال/فاقد مجوز است.

- دفتر PostgreSQL پیش از شروع handler در تراکنش مستقل رزرو می‌کند؛ پیوستن به UoW فعال رد می‌شود تا rollback نتواند رزرو را بعد از اجرا پاک کند. قفل advisory تراکنشی tenant/scope با Read Committed، ساعت DB به‌عنوان مرجع، timeout قفل/statement، پاک‌سازی transaction پس از شکست commit. شمارنده محلی worker مبنای ledger پایدار نیست.
- `run-once` CLI با ledger در session مستقل سیم‌کشی شده؛ handler واقعی/زمان‌بندی خودکار فعال نشده است. خطای ledger به `budget_unavailable`، کد خروج 1 و بدون شروع handler گزارش می‌شود؛ سقف پر به `budget_exhausted` متمایز است.
- درگاه AI پیش‌فرض PostgreSQL گارد scope مستقل `ai_call` دارد؛ `live_model_enabled=False` و provider واقعی تعریف نشده. Adapter قبل از فراخوانی provider رزرو و commit می‌کند؛ تلاش خطادار نیز مصرف شمرده می‌شود؛ tenant نامعتبر و خرابی ledger به fallback بدون فراخوانی مدل می‌رسند. آزمون provider کاملاً ساختگی است.
- Readiness علاوه بر نسخه 10، وجود جدول/ستون‌های لازم، نوع داده، ستون‌های الزامی و کلید فوری یکتای idempotency دفتر را کنترل می‌کند. قرارداد مهاجرت قبلی حفظ شده.
- آزمون‌های PostgreSQL افزوده: restart، دو فرایند مستقل (20 تلاش با سقف مشترک 10، دقیقاً 10 رزرو)، کلید تکراری هم‌زمان، refund/commit، تفکیک tenant/scope، انقضا، ساعت DB، خطای جدول، شکست commit، منع رزرو در تراکنش فعال، ارتقا از 9 به 10 با داده قبلی، حفظ سقف و شناسه در pg_dump/pg_restore، دو runner تازه، رفتار CLI، و سهم provider ساختگی و fail-closed. 4 حالت تخریب schema در readiness نیز اضافه شد.

[چک‌لیست دروازهٔ هشت‌جزئی MVP و ممیزی امتیاز تاریخی](MVP_GATE_STABILIZATION_FA.md) آماده است؛ همچنان HOLD تا CI همان head و بازبینی مستقل و تمرین پذیرش صاحب کسب‌وکار. مرحله‌های ۴ تا ۶ فعال نشده‌اند.

Chromium محلی: فایل اجرایی سیستم موجود نبود و دانلود headless shell در محیط محلی با HTTP 403 رد شد؛ هیچ جایگزین غیرواقعی برای آزمون مرورگر گزارش نمی‌شود. آزمون استاندارد Chromium در workflow موجود GitHub باید روی نامزد مستقل اجرا شود.

### نتیجه آزمون نامزد مرحله ۲

- `pytest -q -m 'not postgres'`: **403 پاس، صفر شکست، صفر skip**.
- `pytest -q -m postgres`: **260 پاس، صفر شکست، صفر skip** در اجرای جداگانه، سپس تست جدید backup/restore دفتر افزوده و به‌صورت هدفمند 1 پاس شد.
- اجرای نهایی جامع همان سورس (`pytest -q --junitxml=...` با PostgreSQL 16.2 ایزوله و pg_dump/pg_restore): **664 پاس، صفر شکست، صفر error، صفر skip**؛ 403 حافظه + 261 PostgreSQL. گزارش JUnit محلی شمارش شد و آزمون‌های هدفمند جداگانه دوباره به مجموع افزوده نشده‌اند.
- `git diff --check` موفق. Chromium در این مجموع نیست و فقط روی CI بررسی می‌شود. هیچ داده واقعی یا درخواست مدل زنده در آزمون وارد نشد. بررسی CI و بازبینی مستقل برای ادغام همچنان باز است.
