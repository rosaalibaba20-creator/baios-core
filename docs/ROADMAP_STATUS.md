# وضعیت اجرایی نقشهٔ راه BAIOS

آخرین تغییر اجرایی تأییدشده در ۲۰ نوامبر ۲۰۲۶، بررسی سازگاری نوع شناسهٔ درخواست در Readiness است. [PR #65](https://github.com/rosaalibaba20-creator/baios-core/pull/65) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44804613857) · [`1edcf6b`](https://github.com/rosaalibaba20-creator/baios-core/commit/1edcf6b375d3ca20f64b39a5ad523a29494e283a).

## MVP رسمی

| جزء | شواهد فعلی | شرط بعدی |
| --- | --- | --- |
| Core | `src/bootstrap`، Unit of Work، مسیر ثبت قرارداد، تست خطا و CI | قراردادهای مشترک، اجرای مسیر اصلی و پوشش خطاها و رصدپذیری در دروازهٔ MVP |
| EventBus | `src/core/event_bus`، Dispatcher، Outbox، Retry و Dead Letter، شناسهٔ مشترک رویداد | دستهٔ محدود در حضور قفل Worker، قفل ردیف و شکست مصرف‌کننده آزموده شد. [PR #41](https://github.com/rosaalibaba20-creator/baios-core/pull/41) · [PR #42](https://github.com/rosaalibaba20-creator/baios-core/pull/42) · [PR #43](https://github.com/rosaalibaba20-creator/baios-core/pull/43) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44774597754). قرارداد Retry با اثر ساختگی تأیید شد. اعتبارسنجی اتصال ارائه‌دهندهٔ واقعی منوط به تصمیم پایلوت است. فرمان‌های CLI، وضعیت، فهرست محدود و بازگرداندن یک پیام واجد شرایط به صف را ارائه می‌کنند. |
| Contract Sandbox | `src/domains/contracts` و `src/application`، CLI ایجاد و خواندن، خطاهای کاربردی، جلوگیری از ثبت تکراری، Rollback و Outbox | بررسی چهار محور دروازهٔ MVP و مسیر HTTP در مرحلهٔ API |
| یک دامنهٔ تجاری | Policy Context پیشنهاد فصل ۵۴ است. دامنهٔ تجاری قابل اجرا در درخت مبنا یافت نشد. | انتخاب فرایند و معیار ارزش پایلوت، سپس مسیر واقعی با دادهٔ آزمایشی |
| API | FastAPI ایجاد و خواندن Sandbox، هویت مستقل کاربر و سرویس، مجوز نقش و Audit پایدار تصمیم و نتیجهٔ HTTP | شواهد مسیر یکپارچه در CI و ارزیابی همهٔ معیارهای دروازهٔ MVP |
| Database | PostgreSQL واقعی، مخزن داده و Migrationهای نسخهٔ ۱ تا ۵ از دستور `init-db` | بازیابی منطقی آزمایشگاهی از دیتابیس خالی تأیید شد. معیارهای بازیابی عملیاتی در ADR-072 پیگیری می‌شوند. |
| یک AI Assistant ساده | پیشنهاد خواندنی پیگیری Sandbox با قواعد تاریخ با کد علت و فاصلهٔ روزانه، احراز هویت و Audit | Audit مستقل پیشنهاد تأیید شد. اعتبارسنجی A1 در جریان تجاری باز است. |
| یک Daily Value Feature | مسیر اجرایی یافت نشد. | انتخاب یک قابلیت در جریان پایلوت، اندازه‌گیری ارزش و آزمون انتهابه‌انتها |

دروازهٔ تکمیل MVP، شواهد هم‌زمان L4 برای هر هشت جزء است. وضعیت ردیف‌ها به پوشش موجود اشاره دارد. صحت، رویدادمحوری، امنیت و رصدپذیری باید هنگام بررسی دروازه تأیید شوند.

## اولین اقدام باز

در آزمون قطع ساختگی اتصال PostgreSQL، فرمان `outbox-trace` با کد خروج ۱، stdout خالی و خطای `database_unavailable` در stderr خاتمه یافت. [PR #56](https://github.com/rosaalibaba20-creator/baios-core/pull/56) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44795276711) · [`0d96064`](https://github.com/rosaalibaba20-creator/baios-core/commit/0d960642a7f82e55c169f315b510913cccb9fdb9).

در PostgreSQL 16 آزمایشی با schema خالی، `outbox-trace` با کد خروج ۱ و stdout خالی خاتمه یافت، خطای `database_operation_failed` را در stderr گزارش کرد و جدول نسخه‌های Migration ایجاد نشد. [PR #57](https://github.com/rosaalibaba20-creator/baios-core/pull/57) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44795842074) · [`69274b3`](https://github.com/rosaalibaba20-creator/baios-core/commit/69274b3dd513481629d23f79b4aeed20e6ac58a8).

در PostgreSQL 16 آزمایشی، پس از حذف ستون `request_id` فقط در schema ایزوله و با دفتر Migration در نسخهٔ ۵، `/health/ready` پاسخ `503` و `not_ready` داد و `/health/live` پاسخ `200` داد. [PR #58](https://github.com/rosaalibaba20-creator/baios-core/pull/58) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44796357349) · [`fc34fcd`](https://github.com/rosaalibaba20-creator/baios-core/commit/fc34fcd9ceb214f0604a2567fcfce956e0f687c4).

در هر دو مسیر دیتابیس نسخهٔ ۴ و دیتابیس بدون دفتر نسخه، Readiness پیش از `init-db` پاسخ `503` و پس از Migration ۵ پاسخ `200` داد. قرارداد ساختگی و پیام معلق قبلی با همان فراداده بازیابی شدند. [PR #60](https://github.com/rosaalibaba20-creator/baios-core/pull/60) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44797350790) · [`c361e84`](https://github.com/rosaalibaba20-creator/baios-core/commit/c361e84d30e3cd8fcab0677369de77c5539e260f).

در بازیابی منطقی PostgreSQL 16، پیشنهاد خواندنی A1 با تاریخ ثابت UTC همان نتیجه، علت و فاصلهٔ ۳۰روزه را داد. Audit پیشنهاد مبدأ بازیابی شد و درخواست مقصد Audit جداگانه با شناسهٔ تازه گرفت. آزمون برابری قرارداد و وضعیت Outbox نیز موفق شد. [PR #61](https://github.com/rosaalibaba20-creator/baios-core/pull/61) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44797864992) · [`a441b26`](https://github.com/rosaalibaba20-creator/baios-core/commit/a441b26a876bef328036095d307029d22664a3e5).

مدل مشترک `Result` در خواندن قرارداد از CLI و دو مسیر HTTP استفاده شد. پیدا شدن قرارداد با `Success` و نبود آن با `Failure` نمایش داده می‌شود. قرارداد سازگار `execute` همچنان قرارداد یا `None` برمی‌گرداند و خطاهای مخزن به رسیدگی موجود می‌رسند. [PR #63](https://github.com/rosaalibaba20-creator/baios-core/pull/63) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44803528516) · [`29e7442`](https://github.com/rosaalibaba20-creator/baios-core/commit/29e7442845db2b42b504ff49c455072440e224d6).

در دو مسیر خواندن قرارداد و پیشنهاد A1، نبود جدول قرارداد در schema ایزولهٔ PostgreSQL پاسخ `503` با `database_unavailable` داد. Audit به‌ترتیب عملیات `read` و `recommend` را با تصمیم مجاز و وضعیت `503` ثبت کرد. [PR #64](https://github.com/rosaalibaba20-creator/baios-core/pull/64) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44804081796) · [`227bd4a`](https://github.com/rosaalibaba20-creator/baios-core/commit/227bd4a48bb9b3f1d378f9f186e8ec01ef478af0).

در PostgreSQL 16 با دفتر Migration کامل، تبدیل ستون شناسهٔ درخواست Outbox یا Audit به `text` در schema آزمایشی باعث `503` در Readiness HTTP و کد خروج ۱ در CLI شد. Liveness همچنان `200` بود. بررسی با پرس‌وجوی صفرردیفی و مقایسهٔ نوع‌دار انجام می‌شود. [PR #65](https://github.com/rosaalibaba20-creator/baios-core/pull/65) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44804613857) · [`1edcf6b`](https://github.com/rosaalibaba20-creator/baios-core/commit/1edcf6b375d3ca20f64b39a5ad523a29494e283a).

در رقابت دو تراکنش ایجاد قرارداد، پیام تراکنش اول قبل از commit فقط در همان نشست دیده شد. پس از Rollback، یک پیام با شناسهٔ درخواست تراکنش موفق باقی ماند. بازپخش با شناسهٔ تازه پیوند را عوض نکرد و برای دو شناسهٔ دیگر نتیجهٔ ردیابی خالی بود. [PR #66](https://github.com/rosaalibaba20-creator/baios-core/pull/66) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44805198060) · [`6eb1d5b`](https://github.com/rosaalibaba20-creator/baios-core/commit/6eb1d5bb7bb40b38e59c83c90e45fdb66e2ed054).

در PostgreSQL 16 آزمایشی، با قفل انحصاری جدول قرارداد، Liveness پاسخ `200` داد و Readiness با پایان مهلت پرس‌وجو پاسخ `503` داد. پس از آزادشدن قفل، Readiness به `200` برگشت. [PR #67](https://github.com/rosaalibaba20-creator/baios-core/pull/67) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44805703990) · [`d2eed98`](https://github.com/rosaalibaba20-creator/baios-core/commit/d2eed98e338ee1e2fc961a3ecd1f71a5336a1b8d).

گام بعدی برای مرحلهٔ ۳ Domain و Application، قطعی‌شدن فرایند تجاری پایلوت و معیار قابل‌اندازه‌گیری ارزش روزانه از سوی مالک است. پس از آن، معیار پذیرش مسیر تجاری، مصرف‌کنندهٔ رویداد و دستیار A1 در همان جریان با دادهٔ ساختگی مشخص می‌شود. انتخاب دامنهٔ تجاری، معیار ارزش روزانه و اتصال واقعی مصرف‌کننده به تصمیم مالک وابسته‌اند.

## شواهد یکپارچهٔ L4 برای Sandbox

در [PR #16](https://github.com/rosaalibaba20-creator/baios-core/pull/16) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44704890753) این چهار محور برای یک مسیر سرتاسری آزموده شدند.

| محور | شواهد تأییدشده |
| --- | --- |
| صحت | ایجاد و خواندن قرارداد پس از ساخت Container تازه، بازپخش درخواست و یک پیام Outbox. |
| رویدادمحوری | شکست ساختگی مصرف‌کننده، ماندگاری Retry، راه‌اندازی Worker تازه و تحویل با همان شناسه و زمان رویداد. |
| امنیت | رد نوشتن برای هویت خواننده پیش از ایجاد پیام و ثبت هویت سروری مجاز یا ردشده در Audit. |
| رصدپذیری | شناسهٔ مستقل درخواست و ثبت تصمیم و نتیجهٔ HTTP در Audit، همراه با شمارندهٔ Retry و تحویل Outbox. |

این مسیر به Core، EventBus، Contract Sandbox، API و Database مربوط است. اعتبارسنجی مصرف‌کنندهٔ واقعی، دامنهٔ تجاری، تکمیل دستیار A1 و قابلیت ارزش روزانه بازند. دروازهٔ هم‌زمان هشت جزء باز است.

### تطبیق Core، EventBus و API با چهار محور L4

| محور | شواهد و شکاف باز |
| --- | --- |
| صحت | ایجاد تراکنشی قرارداد و Outbox و بازپخش بدون ایجاد رویداد دوم در دو مسیر شکست Audit و خطای درج Outbox پس از ثبت مجوز بررسی شدند. [PR #49](https://github.com/rosaalibaba20-creator/baios-core/pull/49) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44777232751). [PR #47](https://github.com/rosaalibaba20-creator/baios-core/pull/47) · [PR #48](https://github.com/rosaalibaba20-creator/baios-core/pull/48) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44776954226). |
| رویدادمحوری | Worker به پیام‌های دیگر در زمان قفل یا شکست رسیدگی کرد و Retry با شناسه ثابت ماند. اعتبارسنجی اثر مصرف‌کنندهٔ واقعی باز است. [PR #43](https://github.com/rosaalibaba20-creator/baios-core/pull/43) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44774597754). |
| امنیت | شکست نوشتن تصمیم مجوز در PostgreSQL، ایجاد قرارداد و Outbox را متوقف کرد. احراز هویت و جداسازی خواندن و نوشتن در Sandbox آزموده شده‌اند. [PR #47](https://github.com/rosaalibaba20-creator/baios-core/pull/47) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44776695955). |
| رصدپذیری | خطای ثبت نتیجه، با شناسهٔ پاسخ و کد HTTP در لاگ محدود دیده شد. Audit و Outbox پایدارند. پیوند شناسهٔ سروری HTTP و رویداد در فرادادهٔ Outbox از ایجاد تا Retry، Dead Letter و بازصف تأیید شد. [PR #51](https://github.com/rosaalibaba20-creator/baios-core/pull/51) · [PR #52](https://github.com/rosaalibaba20-creator/baios-core/pull/52) · [PR #53](https://github.com/rosaalibaba20-creator/baios-core/pull/53) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44793831885). [PR #48](https://github.com/rosaalibaba20-creator/baios-core/pull/48) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44776954226). |


## ترتیب اجرا و خط مبنای پیشرفت

خط مبنای ۲۰ نوامبر ۲۰۲۶ بر پایهٔ کد ادغام‌شده در [`a5a76b2`](https://github.com/rosaalibaba20-creator/baios-core/commit/a5a76b28a446681629e26c4d0676bb5735f0b6bc) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44703803671) است. جمع امتیازها ۵۰۰ از ۱۴۰۰ و میانگین سادهٔ ۱۴ مرحله **۳۵٫۷٪** است. این نخستین خط مبنای مستند است. وضعیت هشت جزء و دروازهٔ L4 در جدول MVP آمده است.

| مرحله | امتیاز | شواهد و کار باقی‌مانده |
| --- | ---: | --- |
| ۱. ممیزی و تثبیت Core | ۷۵ | ثبت قرارداد و Outbox در یک تراکنش، Rollback و Retry در [PR #1](https://github.com/rosaalibaba20-creator/baios-core/pull/1) و CI. بررسی آمادگی عملیاتی باز است. |
| ۲. Shared Kernel | ۱۰۰ | قرارداد از `BaseEntity` و `DateRange` مشترک استفاده می‌کند و `DomainEvent` به Outbox متصل است. آخرین معیار باز، مدل مشترک `Result`، در CLI و API عملیاتی شد و CI روی main موفق بود. [PR #2](https://github.com/rosaalibaba20-creator/baios-core/pull/2) · [PR #4](https://github.com/rosaalibaba20-creator/baios-core/pull/4) · [PR #63](https://github.com/rosaalibaba20-creator/baios-core/pull/63) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44803528516) · [`29e7442`](https://github.com/rosaalibaba20-creator/baios-core/commit/29e7442845db2b42b504ff49c455072440e224d6). |
| ۳. Domain و Application | ۷۵ | ایجاد، خواندن، Replay و خطاها از CLI و HTTP با PostgreSQL آزموده شده‌اند. جریان دامنهٔ تجاری باید انتخاب و اجرا شود. [PR #8](https://github.com/rosaalibaba20-creator/baios-core/pull/8) · [PR #9](https://github.com/rosaalibaba20-creator/baios-core/pull/9). |
| ۴. PostgreSQL و Migration | ۱۰۰ | نصب خالی، ارتقای رکوردهای موجود، Rollback و رقابت اجراکنندگان آزموده شدند. بازیابی منطقی قرارداد، Audit، Migration و وضعیت تحویل در مقصد خالی تأیید شد. [PR #18](https://github.com/rosaalibaba20-creator/baios-core/pull/18) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44708329790) · [PR #6](https://github.com/rosaalibaba20-creator/baios-core/pull/6) · [PR #13](https://github.com/rosaalibaba20-creator/baios-core/pull/13). |
| ۵. Event System | ۷۵ | مسیر قرارداد تا Outbox، Retry، Idempotency و Dead Letter در CI آزموده شد. `outbox-status` شمارش وضعیت دارد. بازیابی وضعیت تحویل تأیید شد. اثر ساختگیِ ثبت‌شده مستقل، در Retry با همان شناسه تکرار نشد. بازصف‌کردن با شناسهٔ ثابت، فهرست بدون محتوا و خطا و حفظ یک اثر ساختگی بعد از Dead Letter تأیید شدند. [PR #26](https://github.com/rosaalibaba20-creator/baios-core/pull/26) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44746010038). اتصال واقعی باز است. [PR #24](https://github.com/rosaalibaba20-creator/baios-core/pull/24) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44745418924) · [PR #25](https://github.com/rosaalibaba20-creator/baios-core/pull/25) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44745717658). [PR #20](https://github.com/rosaalibaba20-creator/baios-core/pull/20) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44743347114). [PR #18](https://github.com/rosaalibaba20-creator/baios-core/pull/18). [PR #1](https://github.com/rosaalibaba20-creator/baios-core/pull/1) · [PR #7](https://github.com/rosaalibaba20-creator/baios-core/pull/7). |
| ۶. API و کنترل دسترسی | ۷۵ | ایجاد و خواندن، ۴۰۱/۴۰۳، هویت و لغو، ثبت تصمیم و خطای Audit آزموده شدند. نتیجهٔ HTTP به همان شناسهٔ ردیابی پیوند می‌خورد. مسیر یکپارچهٔ چهار محور در [PR #16](https://github.com/rosaalibaba20-creator/baios-core/pull/16) آزموده شد. معیارهای باز در جدول MVP و دروازه آمده‌اند. [PR #11](https://github.com/rosaalibaba20-creator/baios-core/pull/11) · [PR #13](https://github.com/rosaalibaba20-creator/baios-core/pull/13) · [PR #15](https://github.com/rosaalibaba20-creator/baios-core/pull/15). |
| ۷. Workflow و تأیید انسانی | ۰ | مسیر اجرایی Workflow با تایید انسانی در درخت مبنا یافت نشد. |
| ۸. AI | ۲۵ | مسیر خواندنی A1 برای پیشنهاد پیگیری قرارداد با قواعد تاریخ، احراز هویت و آزمون ادغام شد. مرزهای زمانی، علت و رفتار سوابق قدیمی یا خطای Audit آزموده شدند. بازیابی پیشنهاد و Audit در محیط آزمایشی تأیید شد. [PR #61](https://github.com/rosaalibaba20-creator/baios-core/pull/61) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44797864992) · [`a441b26`](https://github.com/rosaalibaba20-creator/baios-core/commit/a441b26a876bef328036095d307029d22664a3e5). مسیر کامل AI و اعتبارسنجی در جریان تجاری بازند. [PR #28](https://github.com/rosaalibaba20-creator/baios-core/pull/28) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44759973934) · [PR #29](https://github.com/rosaalibaba20-creator/baios-core/pull/29) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44760287919). [PR #21](https://github.com/rosaalibaba20-creator/baios-core/pull/21) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44743674614). |
| ۹. Agent | ۰ | اجرای Agent در درخت مبنا یافت نشد. |
| ۱۰. Domain Pack | ۰ | اجرای دامنهٔ تجاری منتخب در درخت مبنا یافت نشد. |
| ۱۱. Automation | ۰ | اجرای خودکار قابلیت ارزش روزانه در درخت مبنا یافت نشد. |
| ۱۲. داشبورد | ۰ | رابط داشبورد در درخت مبنا یافت نشد. |
| ۱۳. امنیت و عملیات | ۲۵ | کنترل دسترسی، Audit و شمارش Outbox ادغام شده‌اند. بازیابی آزمایشگاهی تأیید شد. معیارهای بازیابی عملیاتی و دروازهٔ ADR-072 بازند. Health و Readiness آزمایشگاهی در HTTP و CLI تأیید شدند. [PR #31](https://github.com/rosaalibaba20-creator/baios-core/pull/31) · [PR #32](https://github.com/rosaalibaba20-creator/baios-core/pull/32) · [PR #33](https://github.com/rosaalibaba20-creator/baios-core/pull/33) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44766614744). [PR #7](https://github.com/rosaalibaba20-creator/baios-core/pull/7) · [PR #13](https://github.com/rosaalibaba20-creator/baios-core/pull/13). |
| ۱۴. تست جامع، پایلوت و عرضه | ۲۵ | CI حافظه و PostgreSQL برای اجزای موجود اجرا می‌شود. آزمون جامع هشت جزء، پایلوت و عرضه بازند. [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44703803671). |

پس از [PR #21](https://github.com/rosaalibaba20-creator/baios-core/pull/21)، مرحلهٔ ۸ از ۰ به ۲۵ رسید. جمع امتیازها ۵۵۰ از ۱۴۰۰ و میانگین اجرایی **۳۹٫۳٪** است. تغییر نسبت به گزارش قبلی **۱٫۸ واحد درصد** است. [`4998ec7`](https://github.com/rosaalibaba20-creator/baios-core/commit/4998ec7486b31fc94adc2f04e796b79c3d104a17) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44743674614).

Audit پیشنهاد در [PR #22](https://github.com/rosaalibaba20-creator/baios-core/pull/22) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44744044044) تأیید شد. امتیاز مرحلهٔ ۸ همچنان ۲۵ است. [`1a7a965`](https://github.com/rosaalibaba20-creator/baios-core/commit/1a7a96563e4d9a84b2788045a88d97c5a6350b94).

پس از [PR #26](https://github.com/rosaalibaba20-creator/baios-core/pull/26) و تأیید [`5acd1e2`](https://github.com/rosaalibaba20-creator/baios-core/commit/5acd1e2de62845e006afdb7cafc0d2746a376fe1) در [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44746010038)، مرحلهٔ ۵ همچنان ۷۵ است. میانگین ۱۴ مرحله **۳۹٫۳٪** و تغییر نسبت به گزارش قبلی **۰ واحد درصد** است. [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44745717658).

پس از [PR #29](https://github.com/rosaalibaba20-creator/baios-core/pull/29)، مرحلهٔ ۸ در ۲۵ باقی است. میانگین ۱۴ مرحله **۳۹٫۳٪** و تغییر نسبت به گزارش قبلی **۰ واحد درصد** است. [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44760287919).

پس از [PR #33](https://github.com/rosaalibaba20-creator/baios-core/pull/33)، مرحلهٔ ۱۳ همچنان ۲۵ است. میانگین ۱۴ مرحله **۳۹٫۳٪** و تغییر نسبت به گزارش قبلی **۰ واحد درصد** است. [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44766614744).

Readiness قبل و پس از بازیابی با HTTP و CLI تأیید شد. [PR #34](https://github.com/rosaalibaba20-creator/baios-core/pull/34) · [`ecdc3a3`](https://github.com/rosaalibaba20-creator/baios-core/commit/ecdc3a373031e73076c1032e4bdfb2cd8b477187) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44766909475).

در [PR #35](https://github.com/rosaalibaba20-creator/baios-core/pull/35) توقف Worker هنگام قطع اتصال و تحویل یک‌باره پس از بازگشت تأیید شد. [`d64b16d`](https://github.com/rosaalibaba20-creator/baios-core/commit/d64b16dc58f55d3da8f8c8f35b576734305a064b) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44767355669).

پس از [PR #38](https://github.com/rosaalibaba20-creator/baios-core/pull/38)، مرحلهٔ ۱۳ همچنان ۲۵ است. میانگین ۱۴ مرحله **۳۹٫۳٪** و تغییر نسبت به گزارش قبلی **۰ واحد درصد** است. [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44770440790).

انتخاب دستهٔ محدود در [PR #39](https://github.com/rosaalibaba20-creator/baios-core/pull/39) آزموده شد. امتیاز مرحلهٔ ۵ همچنان ۷۵ است و پیشرفت کل ۳۹٫۳٪ باقی ماند. [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44770713995).

پس از [PR #43](https://github.com/rosaalibaba20-creator/baios-core/pull/43)، مرحلهٔ ۵ در ۷۵ باقی است. جمع امتیازها ۵۵۰ از ۱۴۰۰ و میانگین **۳۹٫۳٪** است. تغییر نسبت به گزارش قبلی **۰ واحد درصد** است. [`cde0547`](https://github.com/rosaalibaba20-creator/baios-core/commit/cde05474a51f34240fa847315b6c34917b1d6037) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44774597754).

گزارش اختیاری شمار پیام‌های منتخب و نتیجهٔ تحویل در [PR #44](https://github.com/rosaalibaba20-creator/baios-core/pull/44) تأیید شد. امتیاز مرحلهٔ ۵ در ۷۵ باقی است. [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44774877951).

آزمون گزارش JSON در شکست مصرف‌کننده و صف خالی نیز در [PR #45](https://github.com/rosaalibaba20-creator/baios-core/pull/45) تأیید شد. [`4530297`](https://github.com/rosaalibaba20-creator/baios-core/commit/4530297840e115485350c4ca5ba7167c329a498e) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44775343862) شامل ۱۲۴ تست حافظه‌ای و ۶۴ تست PostgreSQL 16 موفق بود.

پس از [PR #48](https://github.com/rosaalibaba20-creator/baios-core/pull/48) جمع امتیازها ۵۵۰ از ۱۴۰۰ و میانگین ۱۴ مرحله **۳۹٫۳٪** است. تغییر نسبت به گزارش قبلی **۰ واحد درصد** است. دروازهٔ L4 هشت‌جزئی باز است. [`b0190ff`](https://github.com/rosaalibaba20-creator/baios-core/commit/b0190ff6b5e598600a1bf4b784eb67023bd76b31) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44776954226).

شکست ثبت Outbox از مسیر HTTP در [PR #49](https://github.com/rosaalibaba20-creator/baios-core/pull/49) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44777232751) تأیید شد. [`402b62f`](https://github.com/rosaalibaba20-creator/baios-core/commit/402b62f8397bc82b788bc1a1375a015ecc8f34e5) شامل ۱۲۴ تست حافظه‌ای و ۶۷ تست PostgreSQL 16 موفق بود.

پس از [PR #53](https://github.com/rosaalibaba20-creator/baios-core/pull/53)، جمع امتیازها ۵۵۰ از ۱۴۰۰ و میانگین **۳۹٫۳٪** است. تغییر نسبت به گزارش قبلی **۰ واحد درصد** است. دروازهٔ L4 هشت‌جزئی باز است. [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44793831885).

ردیابی مقصد بازیابی پیش و پس از اجرای Worker با شناسهٔ درخواست اصلی تأیید شد. [PR #54](https://github.com/rosaalibaba20-creator/baios-core/pull/54) · [`cdd3df8`](https://github.com/rosaalibaba20-creator/baios-core/commit/cdd3df8f7d5ced80aae915d92c6a3bdad6112575) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44794085790).

مقیاس ثابت هر مرحله ۰ برای مستندات یا فقدان کد ادغام‌شده، ۲۵ برای بخشی از مسیر، ۵۰ برای مسیر اصلی همراه تست، ۷۵ برای مسیر انتهابه‌انتها و خطاهای اصلی با CI سبز و معیار باز، و ۱۰۰ برای همهٔ معیارهای پذیرش است.

آزمون‌های خطای اتصال و Schema ردیابی و بررسی Readiness در [PR #56](https://github.com/rosaalibaba20-creator/baios-core/pull/56)، [PR #57](https://github.com/rosaalibaba20-creator/baios-core/pull/57) و [PR #58](https://github.com/rosaalibaba20-creator/baios-core/pull/58) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44796357349) · [`fc34fcd`](https://github.com/rosaalibaba20-creator/baios-core/commit/fc34fcd9ceb214f0604a2567fcfce956e0f687c4) تأیید شدند. میانگین ۱۴ مرحله با ۵۵۰ از ۱۴۰۰ امتیاز **۳۹٫۳٪** است. تغییر نسبت به گزارش قبلی **۰ واحد درصد** است. دروازهٔ L4 هشت‌جزئی باز است.

مرحلهٔ ۲ Shared Kernel پس از [PR #63](https://github.com/rosaalibaba20-creator/baios-core/pull/63) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44803528516) · [`29e7442`](https://github.com/rosaalibaba20-creator/baios-core/commit/29e7442845db2b42b504ff49c455072440e224d6) به ۱۰۰ رسید. جمع امتیازها ۵۷۵ از ۱۴۰۰ و متوسط ۱۴ مرحله **۴۱٫۱٪** است. تغییر نسبت به گزارش قبلی **۱٫۸ واحد درصد** است. دروازهٔ L4 هشت‌جزئی باز است.
