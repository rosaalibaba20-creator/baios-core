# وضعیت اجرایی نقشهٔ راه BAIOS

آخرین تغییر اجرایی تأییدشده در ۲۰ نوامبر ۲۰۲۶ ثبت نتیجهٔ عملیات Sandbox در [`ce31f9b`](https://github.com/rosaalibaba20-creator/baios-core/commit/ce31f9bd2a70d7efe2fce14f80568abf939030ca) است. [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44704515345) شامل ۹۷ تست حافظه‌ای و ۴۳ تست PostgreSQL 16 موفق بود. [PR #15](https://github.com/rosaalibaba20-creator/baios-core/pull/15) · [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44704337391)

## MVP رسمی

| جزء | شواهد فعلی | شرط بعدی |
| --- | --- | --- |
| Core | `src/bootstrap`، Unit of Work، مسیر ثبت قرارداد، تست خطا و CI | قراردادهای مشترک، اجرای مسیر اصلی و پوشش خطاها و رصدپذیری در دروازهٔ MVP |
| EventBus | `src/core/event_bus`، Dispatcher، Outbox، Retry و Dead Letter، شناسهٔ مشترک رویداد | بازیابی عملیاتی و بررسی قرارداد مصرف‌کنندگان و اثرهای جانبی. دستور `outbox-status` شمارش وضعیت Worker را ارائه می‌کند. |
| Contract Sandbox | `src/domains/contracts` و `src/application`، CLI ایجاد و خواندن، خطاهای کاربردی، جلوگیری از ثبت تکراری، Rollback و Outbox | بررسی چهار محور دروازهٔ MVP و مسیر HTTP در مرحلهٔ API |
| یک دامنهٔ تجاری | Policy Context پیشنهاد فصل ۵۴ است. دامنهٔ تجاری قابل اجرا در درخت مبنا یافت نشد. | انتخاب فرایند و معیار ارزش پایلوت، سپس مسیر واقعی با دادهٔ آزمایشی |
| API | FastAPI ایجاد و خواندن Sandbox، هویت مستقل کاربر و سرویس، مجوز نقش و Audit پایدار تصمیم و نتیجهٔ HTTP | شواهد مسیر یکپارچه در CI و ارزیابی همهٔ معیارهای دروازهٔ MVP |
| Database | PostgreSQL واقعی، مخزن داده و Migrationهای نسخهٔ ۱ تا ۴ از دستور `init-db` | بازیابی منطقی آزمایشگاهی از دیتابیس خالی تأیید شد. معیارهای بازیابی عملیاتی در ADR-072 پیگیری می‌شوند. |
| یک AI Assistant ساده | مسیر اجرایی دستیار یافت نشد. | یک دستیار پیشنهاددهندهٔ A1 با سناریوی آزمون و کنترل دسترسی |
| یک Daily Value Feature | مسیر اجرایی یافت نشد. | انتخاب یک قابلیت در جریان پایلوت، اندازه‌گیری ارزش و آزمون انتهابه‌انتها |

دروازهٔ تکمیل MVP، شواهد هم‌زمان L4 برای هر هشت جزء است. وضعیت ردیف‌ها به پوشش موجود اشاره دارد. صحت، رویدادمحوری، امنیت و رصدپذیری باید هنگام بررسی دروازه تأیید شوند.

## اولین اقدام باز

آزمون قرارداد مصرف‌کنندهٔ EventBus با اثر جانبی ساختگی. معیار پذیرش، شبیه‌سازی موفقیت اثر جانبی و شکست ثبت تحویل، سپس Retry با همان `event_id` و تأیید ثبت اثر فقط یک‌بار است.

## شواهد یکپارچهٔ L4 برای Sandbox

در [PR #16](https://github.com/rosaalibaba20-creator/baios-core/pull/16) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44704890753) این چهار محور برای یک مسیر سرتاسری آزموده شدند.

| محور | شواهد تأییدشده |
| --- | --- |
| صحت | ایجاد و خواندن قرارداد پس از ساخت Container تازه، بازپخش درخواست و یک پیام Outbox. |
| رویدادمحوری | شکست ساختگی مصرف‌کننده، ماندگاری Retry، راه‌اندازی Worker تازه و تحویل با همان شناسه و زمان رویداد. |
| امنیت | رد نوشتن برای هویت خواننده پیش از ایجاد پیام و ثبت هویت سروری مجاز یا ردشده در Audit. |
| رصدپذیری | شناسهٔ مستقل درخواست و ثبت تصمیم و نتیجهٔ HTTP در Audit، همراه با شمارندهٔ Retry و تحویل Outbox. |

این مسیر به Core، EventBus، Contract Sandbox، API و Database مربوط است. بررسی اثرهای جانبی مصرف‌کننده، دامنهٔ تجاری، دستیار A1 و قابلیت ارزش روزانه بازند. دروازهٔ هم‌زمان هشت جزء باز است.

## ترتیب اجرا و خط مبنای پیشرفت

خط مبنای ۲۰ نوامبر ۲۰۲۶ بر پایهٔ کد ادغام‌شده در [`a5a76b2`](https://github.com/rosaalibaba20-creator/baios-core/commit/a5a76b28a446681629e26c4d0676bb5735f0b6bc) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44703803671) است. جمع امتیازها ۵۰۰ از ۱۴۰۰ و میانگین سادهٔ ۱۴ مرحله **۳۵٫۷٪** است. این نخستین خط مبنای مستند است. وضعیت هشت جزء و دروازهٔ L4 در جدول MVP آمده است.

| مرحله | امتیاز | شواهد و کار باقی‌مانده |
| --- | ---: | --- |
| ۱. ممیزی و تثبیت Core | ۷۵ | ثبت قرارداد و Outbox در یک تراکنش، Rollback و Retry در [PR #1](https://github.com/rosaalibaba20-creator/baios-core/pull/1) و CI. بررسی آمادگی عملیاتی باز است. |
| ۲. Shared Kernel | ۷۵ | `DomainEvent` به Outbox متصل است و `DateRange` مسیر واردسازی سازگار دارد. [PR #2](https://github.com/rosaalibaba20-creator/baios-core/pull/2) · [PR #4](https://github.com/rosaalibaba20-creator/baios-core/pull/4). مدل مشترک Result در معماری مستند است و در درخت اجرایی یافت نشد. |
| ۳. Domain و Application | ۷۵ | ایجاد، خواندن، Replay و خطاها از CLI و HTTP با PostgreSQL آزموده شده‌اند. جریان دامنهٔ تجاری باید انتخاب و اجرا شود. [PR #8](https://github.com/rosaalibaba20-creator/baios-core/pull/8) · [PR #9](https://github.com/rosaalibaba20-creator/baios-core/pull/9). |
| ۴. PostgreSQL و Migration | ۱۰۰ | نصب خالی، ارتقای رکوردهای موجود، Rollback و رقابت اجراکنندگان آزموده شدند. بازیابی منطقی قرارداد، Audit، Migration و وضعیت تحویل در مقصد خالی تأیید شد. [PR #18](https://github.com/rosaalibaba20-creator/baios-core/pull/18) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44708329790) · [PR #6](https://github.com/rosaalibaba20-creator/baios-core/pull/6) · [PR #13](https://github.com/rosaalibaba20-creator/baios-core/pull/13). |
| ۵. Event System | ۷۵ | مسیر قرارداد تا Outbox، Retry، Idempotency و Dead Letter در CI آزموده شد. `outbox-status` شمارش وضعیت دارد. بازیابی وضعیت تحویل تأیید شد. قرارداد اثرهای جانبی باز است. [PR #18](https://github.com/rosaalibaba20-creator/baios-core/pull/18). [PR #1](https://github.com/rosaalibaba20-creator/baios-core/pull/1) · [PR #7](https://github.com/rosaalibaba20-creator/baios-core/pull/7). |
| ۶. API و کنترل دسترسی | ۷۵ | ایجاد و خواندن، ۴۰۱/۴۰۳، هویت و لغو، ثبت تصمیم و خطای Audit آزموده شدند. نتیجهٔ HTTP به همان شناسهٔ ردیابی پیوند می‌خورد. مسیر یکپارچهٔ چهار محور در [PR #16](https://github.com/rosaalibaba20-creator/baios-core/pull/16) آزموده شد. معیارهای باز در جدول MVP و دروازه آمده‌اند. [PR #11](https://github.com/rosaalibaba20-creator/baios-core/pull/11) · [PR #13](https://github.com/rosaalibaba20-creator/baios-core/pull/13) · [PR #15](https://github.com/rosaalibaba20-creator/baios-core/pull/15). |
| ۷. Workflow و تأیید انسانی | ۰ | مسیر اجرایی Workflow با تایید انسانی در درخت مبنا یافت نشد. |
| ۸. AI | ۰ | مسیر اجرایی دستیار A1 در درخت مبنا یافت نشد. |
| ۹. Agent | ۰ | اجرای Agent در درخت مبنا یافت نشد. |
| ۱۰. Domain Pack | ۰ | اجرای دامنهٔ تجاری منتخب در درخت مبنا یافت نشد. |
| ۱۱. Automation | ۰ | اجرای خودکار قابلیت ارزش روزانه در درخت مبنا یافت نشد. |
| ۱۲. داشبورد | ۰ | رابط داشبورد در درخت مبنا یافت نشد. |
| ۱۳. امنیت و عملیات | ۲۵ | کنترل دسترسی، Audit و شمارش Outbox ادغام شده‌اند. بازیابی آزمایشگاهی تأیید شد. معیارهای بازیابی عملیاتی و دروازهٔ ADR-072 بازند. [PR #7](https://github.com/rosaalibaba20-creator/baios-core/pull/7) · [PR #13](https://github.com/rosaalibaba20-creator/baios-core/pull/13). |
| ۱۴. تست جامع، پایلوت و عرضه | ۲۵ | CI حافظه و PostgreSQL برای اجزای موجود اجرا می‌شود. آزمون جامع هشت جزء، پایلوت و عرضه بازند. [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44703803671). |

پس از [PR #18](https://github.com/rosaalibaba20-creator/baios-core/pull/18)، مرحلهٔ ۴ از ۷۵ به ۱۰۰ رسید. جمع امتیازها ۵۲۵ از ۱۴۰۰ و میانگین اجرایی **۳۷٫۵٪** است. تغییر نسبت به گزارش قبلی **۱٫۸ واحد درصد** است. [`638624b`](https://github.com/rosaalibaba20-creator/baios-core/commit/638624bfdeea4c4a4b186862f62665b43e6502ff) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44708329790).

مقیاس ثابت هر مرحله ۰ برای مستندات یا فقدان کد ادغام‌شده، ۲۵ برای بخشی از مسیر، ۵۰ برای مسیر اصلی همراه تست، ۷۵ برای مسیر انتهابه‌انتها و خطاهای اصلی با CI سبز و معیار باز، و ۱۰۰ برای همهٔ معیارهای پذیرش است.
