# تمرین پذیرش باشگاه مشتریان، همدان

## معیار جاری برای تکرار تمرین

جدول پایین شواهد تاریخی پیش از D01 و D02 است. برای HMD-08 و HMD-13 اولین خرید و مراجعه در یک روز باید ۱ عضو جدید، ۱ خرید، ۱ مراجعه و ۰ بازگشتی بدهد. در اجرای مجزا برای عضو دارای مراجعه دیروز، دو مراجعه امروز یک بازگشت محسوب می‌شود. HMD-09 و HMD-10 نیاز به بررسی عدم نمایش مشخصات و تاریخچه پس از لغو دارند. کد D01/D02 در PR #180 ‏(کامیت `cd008c7`) ادغام شد؛ تمرین پیوسته و پذیرش انسانی هنوز بازند و ردیف‌های PASS جدول پایین شاهد تاریخی پیش از D01/D02 هستند، نه وضعیت جاری HMD-08، HMD-09 و HMD-13 که در ماتریس HOLD می‌مانند.

محیط: PostgreSQL 16.16 ایزوله، Chromium و دو نقش ساختگی. نتایج زیر **سناریوهای فنی جداگانه** هستند، نه تأیید یک اجرای پیوسته در یک فروشگاه واقعی یا تأیید انسانی. PASS در این جدول فقط برای شاهد محدود فنی است.

| شناسه | سناریو | مورد انتظار | نتیجهٔ مشاهده‌شده | وضعیت فنی | شاهد |
|---|---|---|---|---|---|
| HMD-01 | ایجاد فروشگاه همدان | Tenant مصنوعی با هویت فروشگاه مشخص | دو tenant مصنوعی و schema ایزوله اجرا شدند؛ ایجاد فروشگاه مشخص همدان در یک اجرای واحد ثبت نشد | HOLD | [test_mission50_tenant_club.py](../tests/tests/test_mission50_tenant_club.py) |
| HMD-02 | ورود فروشنده | ورود آزمایشی با کلید فروشنده | کلید نقش فروشنده در Chromium و API استفاده شد | PASS | [customer_club.cjs](../tests/browser/customer_club.cjs) |
| HMD-03 | ثبت مشتری جدید | یک شناسهٔ عضو | عضو مصنوعی ثبت شد و شناسه در پاسخ شناخته شد | PASS | [customer_club.cjs](../tests/browser/customer_club.cjs) |
| HMD-04 | ثبت رضایت | رد بدون رضایت و پذیرش با رضایت صریح | هر دو مسیر در رابط و API آزموده شدند | PASS | [customer_club.cjs](../tests/browser/customer_club.cjs) |
| HMD-05 | جلوگیری از ثبت تکراری | شمارهٔ نرمال‌شده همان عضو باشد | در Chromium دو درخواست مستقل همان شناسه را برگرداندند | PASS | [customer_club.cjs](../tests/browser/customer_club.cjs) |
| HMD-06 | جست‌وجوی مشتری | هر قالب شماره به همان عضو برسد | قالب فارسی، ASCII و بین‌المللی آزموده شدند | PASS | [customer_club.cjs](../tests/browser/customer_club.cjs) |
| HMD-07 | ثبت مراجعه | یک مراجعه و یک بار اثر | مراجعه در مرورگر و بازپخش در API آزموده شدند | PASS | [test_mission50_tenant_club.py](../tests/tests/test_mission50_tenant_club.py) |
| HMD-08 | مشتری بازگشتی | یک عضو پس از خرید و مراجعه | شمارندهٔ یک عضو بازگشتی مشاهده شد؛ تعریف نیازمند تأیید مالک | PASS | [customer_club.cjs](../tests/browser/customer_club.cjs) |
| HMD-09 | لغو رضایت | فعالیت بعدی منع شود | لغو در مرورگر، سپس رد ثبت خرید آزموده شد | PASS | [customer_club.cjs](../tests/browser/customer_club.cjs) |
| HMD-10 | کنترل نقش و جداسازی | فروشنده به گزارش مالک نرسد و tenantها جدا بمانند | ۴۰۳ در مرورگر؛ جداسازی با دو tenant در PostgreSQL | PASS | [test_mission50_tenant_club.py](../tests/tests/test_mission50_tenant_club.py) |
| HMD-11 | ورود مالک | پذیرش کلید آزمایشی مالک | هویت‌های ساختگی در رابط تک‌فروشگاهی و API scoped آزموده شدند | PASS | [customer_club.cjs](../tests/browser/customer_club.cjs) |
| HMD-12 | گزارش روزانه | روز تهران | گزارش روز تهران در مرورگر و آزمون دامنه | PASS | [test_customer_club.py](../tests/tests/test_customer_club.py) |
| HMD-13 | صحت شاخص | چهار مقدار ۱ | عضو تازه، خرید، مراجعه و عضو بازگشتی هر کدام ۱ | PASS | [customer_club.cjs](../tests/browser/customer_club.cjs) |
| HMD-14 | پیشنهاد دستیار | پیشنهاد با دلیل و بدون مدل واقعی | fallback در مرورگر؛ پیشنهاد مالک در API scoped با tenant احرازشده و ورودی تجمیعی | PASS | [test_mission50_tenant_club.py](../tests/tests/test_mission50_tenant_club.py) |
| HMD-15 | محدودیت بودجه | رد تلاش مازاد و توقف امن | دفتر پایدار با ارائه‌دهندهٔ ساختگی آزموده شد، جدا از رابط فروشگاه | PASS | [test_budget_ledger_postgres.py](../tests/tests/test_budget_ledger_postgres.py) |
| HMD-16 | راه‌اندازی مجدد | گزارش پس از بازشدن همان داده ثابت باشد | فرایند واقعی API متوقف شد؛ فرایند تازه همان گزارش را خواند؛ نه restart سرور PostgreSQL | PASS | [customer_club_browser.py](../tests/browser/customer_club_browser.py) |
| HMD-17 | نسخه پشتیبان و بازیابی | مقصد جدا و گزارش برابر | pg_dump و pg_restore در آزمون PostgreSQL؛ سوابق و گزارش برابر | PASS | [test_postgres_restore.py](../tests/tests/test_postgres_restore.py) |
| HMD-18 | رویداد و سوابق | تطبیق درخواست و Outbox پس از بازیابی | همان شناسه در مقصد و گذار از pending به processed با یک تحویل | PASS | [test_postgres_restore.py](../tests/tests/test_postgres_restore.py) |


برای تکمیل: فروشگاه مصنوعی مشخص همدان را در sandbox scoped برپا کنید، چرخه را در یک نشست شاهددار اجرا کنید، بازگشایی API و بازیابی PostgreSQL را با همان شناسه‌ها ثبت کنید. سپس فروشنده متن رضایت و ثبت مراجعه را و مالک تعریف مشتری برگشتی، چهار شاخص و گزارش بازیابی‌شده را تأیید کنند. هیچ دادهٔ مشتری واقعی وارد نشده است.
