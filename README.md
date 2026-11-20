# baios-core
Business Artificial Intelligence Operating System - Core Platform

## توسعه و تست

```sh
python -m pip install -e . -r requirements.txt
pytest -q
```

با `Container()` و بدون تنظیم آدرس دیتابیس، مخزن‌های حافظه‌ای برای توسعه فعال می‌شوند. می‌توان این حالت را با `Container(backend="memory")` صریح انتخاب کرد.

## PostgreSQL و Outbox

متغیر محیطی `BAIOS_DATABASE_URL` را در محیط اجرا تنظیم کنید یا آدرس را از طریق `Container(database_url=...)` بدهید. دستور زیر Migrationهای اجرا‌نشده را در یک تراکنش اعمال می‌کند. اجرای دوباره مجاز است و شمارهٔ نسخه‌های اعمال‌شده در جدول `baios_schema_migrations` ثبت می‌شود.

```sh
python -m bootstrap.postgres_cli init-db
```

ایجاد قرارداد از طریق `Container().get_create_contract_handler().handle(command)` انجام می‌شود. در حالت PostgreSQL، قرارداد و پیام `ContractCreated` در یک تراکنش ثبت می‌شوند. پردازشگر پس از commit پیام‌ها را جداگانه می‌خواند. این فرمان هر بار یک دور پیام‌های آماده را پردازش می‌کند و می‌توان آن را از زمان‌بند محیط اجرا فراخواند.

### اجرای Contract Sandbox

پس از `init-db` روی دیتابیس آزمایشی، می‌توانید با دادهٔ ساختگی قرارداد را ایجاد و از یک اجرای جداگانه بخوانید.

```sh
python -m bootstrap.contract_cli create --contract-id C-SANDBOX --customer-id CU-DEMO \
  --title "قرارداد آزمایشی" --start-date 2026-11-01 --end-date 2027-11-01
python -m bootstrap.contract_cli get --contract-id C-SANDBOX
python -m bootstrap.postgres_cli process-outbox
python -m bootstrap.postgres_cli outbox-status
```

فرمان‌های قرارداد خروجی موفق را به‌صورت JSON می‌دهند. خطاهای دیتابیس (۱)، اعتبارسنجی (۲)، شناسهٔ ناشناخته (۳) و تعارض (۴) کد خروج جداگانه دارند.

برای خواندن یک قرارداد ثبت‌شده، از `container.get_contract_use_case.execute(contract_id)` استفاده کنید. این مسیر در هر دو backend فعال است و برای شناسهٔ ناشناخته `None` برمی‌گرداند.

تا زمانی که قرارداد موجود است، `contract_id` کلید تکرار درخواست ایجاد است. همان شناسه و همان مشتری، عنوان و تاریخ‌ها، قرارداد ثبت‌شده را برمی‌گرداند و پیام جدیدی در Outbox ایجاد نمی‌کند. اگر یکی از این مقادیر متفاوت باشد، درخواست با `ContractCreationConflict` رد می‌شود.

برای ایجاد قرارداد، عنوان باید متن داشته باشد. هر تاریخ می‌تواند رشتهٔ معتبر `YYYY-MM-DD` یا شیء `datetime.date` باشد. تاریخ شروع و پایان یکسان مجاز است. عنوان نامعتبر، تاریخ نامعتبر یا پایان پیش از شروع، پیش از آغاز تراکنش با `ContractValidationError` رد می‌شود. رکوردهای موجود با مقادیر ذخیره‌شده خوانده می‌شوند.

```sh
python -m bootstrap.postgres_cli process-outbox
```

برای بررسی تعداد پیام‌های هر وضعیت در PostgreSQL، دستور زیر یک خروجی JSON فقط‌خواندنی می‌دهد. وضعیت `stalled` شامل پیام‌هایی است که Worker نمی‌تواند دوباره پردازش کند و وضعیت نهایی معتبری ندارند.

```sh
python -m bootstrap.postgres_cli outbox-status
```

وضعیت تلاش‌ها، رویدادهای پردازش‌شده و Dead Letter در PostgreSQL می‌ماند. تحویل رویداد با امکان تکرار انجام می‌شود. برای عملیات بیرونی مانند پیامک واقعی، از `event_id` به‌عنوان کلید جلوگیری از اجرای تکراری استفاده کنید. پردازشگرهای فعلی پیامک و ایمیل نمونهٔ محلی‌اند.

### HTTP برای Contract Sandbox

با دیتابیس آزمایشی مقداردهی‌شده، `BAIOS_DATABASE_URL` و `BAIOS_SANDBOX_IDENTITIES` را در محیط اجرا تنظیم کنید. مقدار تنظیم هویت آرایه‌ای JSON از رکوردهای `id`، `kind` (`user` یا `service`)، `role` (`reader` یا `writer`) و `token` است. برای هر هویت شناسهٔ پایدار و توکن تصادفی مستقل استفاده کنید. برای لغو دسترسی، رکورد را از تنظیمات حذف و همهٔ فرایندهای Sandbox را دوباره راه‌اندازی کنید. تا قبل از تنظیم آرایهٔ هویت، دو متغیر قبلی `BAIOS_SANDBOX_READ_TOKEN` و `BAIOS_SANDBOX_WRITE_TOKEN` همچنان قابل استفاده‌اند. با تنظیم آرایه، توکن‌های نقش‌محور محیط معتبر نیستند. سرور محلی با دستور زیر اجرا می‌شود.

```sh
python -m uvicorn presentation.http_api:create_app --factory --host 127.0.0.1 --no-access-log
```

| درخواست | دسترسی و ورودی |
| --- | --- |
| `POST /v1/contracts` | توکن نوشتن، بدنهٔ JSON شامل `contract_id`، `customer_id`، `title`، `start_date` و `end_date` |
| `GET /v1/contracts?contract_id=…` | توکن خواندن یا نوشتن |

توکن را در هدر `Authorization: Bearer …` قرار دهید. درخواست همسان ایجاد، پاسخ ۲۰۰ و قرارداد قبلی را برمی‌گرداند. تعارض ۴۰۹، ورودی نامعتبر ۴۲۲ و شناسهٔ ناموجود ۴۰۴ دریافت می‌کند. پاسخ‌ها شناسهٔ ردیابی `X-Request-ID` دارند. Migration نسخهٔ ۳ شناسه و نوع هویت تأییدشده را به جدول `baios_access_audit` اضافه می‌کند. برای سوابق قدیمی و توکن‌های نقش‌محور، این دو ستون خالی‌اند. پیش از اجرای سرور، `init-db` را روی دیتابیس آزمایشی اجرا کنید. اگر تصمیم مجاز ثبت نشود، API عملیات قرارداد را آغاز نمی‌کند و پاسخ ۵۰۳ می‌دهد. این جریان برای Sandbox تک‌سازمانی با دادهٔ آزمایشی است.

برای اجرای تست‌های یکپارچگی، `BAIOS_TEST_POSTGRES_URL` را روی یک دیتابیس آزمایشی با مجوز ایجاد schema تنظیم کنید و `pytest -q` را اجرا کنید. هر تست schema موقت خودش را ایجاد می‌کند.

Migration نسخهٔ ۴ کد HTTP نتیجه را برای درخواست‌های دارای تصمیم مجاز در همان رکورد Audit ثبت می‌کند. اگر عملیات مجاز شروع نشده یا ثبت نتیجه ناموفق بوده باشد، ستون نتیجه خالی می‌ماند. خطای ذخیرهٔ نتیجه با شناسهٔ ردیابی ثبت می‌شود و پاسخ عملیات انجام‌شده را تغییر نمی‌دهد.

در GitHub Actions، تست‌ها روی PRهای مقصد `main` و پس از push به `main` اجرا می‌شوند. تست‌های حافظه‌ای با `pytest -q -m "not postgres"` اجرا می‌شوند. تست‌های یکپارچگی با `pytest -q -m postgres` از سرویس PostgreSQL 16 استفاده می‌کنند و در صورت skip شدن هر تست، job آن‌ها ناموفق می‌شود.
