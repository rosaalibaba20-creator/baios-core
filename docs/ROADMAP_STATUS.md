# وضعیت اجرایی نقشهٔ راه BAIOS

آخرین تغییر اجرایی تأییدشده در ۲۰ نوامبر ۲۰۲۶ ثبت نتیجهٔ عملیات Sandbox در [`ce31f9b`](https://github.com/rosaalibaba20-creator/baios-core/commit/ce31f9bd2a70d7efe2fce14f80568abf939030ca) است. [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44704515345) شامل ۹۷ تست حافظه‌ای و ۴۳ تست PostgreSQL 16 موفق بود. [PR #15](https://github.com/rosaalibaba20-creator/baios-core/pull/15) · [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44704337391)

## MVP رسمی

| جزء | شواهد فعلی | شرط بعدی |
| --- | --- | --- |
| Core | `src/bootstrap`، Unit of Work، مسیر ثبت قرارداد، تست خطا و CI | قراردادهای مشترک، اجرای مسیر اصلی و پوشش خطاها و رصدپذیری در دروازهٔ MVP |
| EventBus | `src/core/event_bus`، Dispatcher، Outbox، Retry و Dead Letter، شناسهٔ مشترک رویداد | بازیابی عملیاتی و بررسی قرارداد مصرف‌کنندگان و اثرهای جانبی. دستور `outbox-status` شمارش وضعیت Worker را ارائه می‌کند. |
| Contract Sandbox | `src/domains/contracts` و `src/application`، CLI ایجاد و خواندن، خطاهای کاربردی، جلوگیری از ثبت تکراری، Rollback و Outbox | بررسی چهار محور دروازهٔ MVP و مسیر HTTP در مرحلهٔ API |
| یک دامنهٔ تجاری | Policy Context پیشنهاد فصل ۵۴ است. دامنهٔ تجاری قابل اجرا در درخت مبنا یافت نشد. | انتخاب فرایند و معیار ارزش پایلوت، سپس مسیر واقعی با دادهٔ آزمایشی |
| API | FastAPI ایجاد و خواندن Sandbox، هویت مستقل کاربر و سرویس، مجوز نقش و Audit پایدار تصمیم و نتیجهٔ HTTP | بررسی چهار محور دروازهٔ MVP و آزمون رصدپذیری یکپارچه |
| Database | PostgreSQL واقعی، مخزن داده و Migrationهای نسخهٔ ۱ تا ۴ از دستور `init-db` | تمرین پشتیبان‌گیری و بازیابی پیش از پایلوت |
| یک AI Assistant ساده | مسیر اجرایی دستیار یافت نشد. | یک دستیار پیشنهاددهندهٔ A1 با سناریوی آزمون و کنترل دسترسی |
| یک Daily Value Feature | مسیر اجرایی یافت نشد. | انتخاب یک قابلیت در جریان پایلوت، اندازه‌گیری ارزش و آزمون انتهابه‌انتها |

دروازهٔ تکمیل MVP، شواهد هم‌زمان L4 برای هر هشت جزء است. وضعیت ردیف‌ها به پوشش موجود اشاره دارد. صحت، رویدادمحوری، امنیت و رصدپذیری باید هنگام بررسی دروازه تأیید شوند.

## اولین اقدام باز

ارزیابی یکپارچهٔ چهار محور L4 برای Core، EventBus، Contract Sandbox، API و Database با دادهٔ ساختگی. آزمون پیشنهادی، دنبال‌کردن ایجاد قرارداد از درخواست هویت‌دار و Audit تا ثبت اتمی Outbox، تحویل رویداد و بازیابی در Container تازه است. نتیجهٔ HTTP عملیات مجاز در [PR #15](https://github.com/rosaalibaba20-creator/baios-core/pull/15) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44704515345) تأیید شد. مسیرهای باز شامل بازیابی عملیاتی و تصمیم مالک برای دامنهٔ تجاری و ارزش روزانه‌اند.

## ترتیب اجرا و خط مبنای پیشرفت

خط مبنای ۲۰ نوامبر ۲۰۲۶ بر پایهٔ کد ادغام‌شده در [`a5a76b2`](https://github.com/rosaalibaba20-creator/baios-core/commit/a5a76b28a446681629e26c4d0676bb5735f0b6bc) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44703803671) است. جمع امتیازها ۵۰۰ از ۱۴۰۰ و میانگین سادهٔ ۱۴ مرحله **۳۵٫۷٪** است. این نخستین خط مبنای مستند است. وضعیت هشت جزء و دروازهٔ L4 در جدول MVP آمده است.

| مرحله | امتیاز | شواهد و کار باقی‌مانده |
| --- | ---: | --- |
| ۱. ممیزی و تثبیت Core | ۷۵ | ثبت قرارداد و Outbox در یک تراکنش، Rollback و Retry در [PR #1](https://github.com/rosaalibaba20-creator/baios-core/pull/1) و CI. بررسی آمادگی عملیاتی باز است. |
| ۲. Shared Kernel | ۷۵ | `DomainEvent` به Outbox متصل است و `DateRange` مسیر واردسازی سازگار دارد. [PR #2](https://github.com/rosaalibaba20-creator/baios-core/pull/2) · [PR #4](https://github.com/rosaalibaba20-creator/baios-core/pull/4). مدل مشترک Result و قراردادهای باقی‌ماندهٔ Shared هنوز معیار تکمیل دارند. |
| ۳. Domain و Application | ۷۵ | ایجاد، خواندن، Replay و خطاها از CLI و HTTP با PostgreSQL آزموده شده‌اند. جریان دامنهٔ تجاری باید انتخاب و اجرا شود. [PR #8](https://github.com/rosaalibaba20-creator/baios-core/pull/8) · [PR #9](https://github.com/rosaalibaba20-creator/baios-core/pull/9). |
| ۴. PostgreSQL و Migration | ۷۵ | نصب خالی، ارتقای رکوردهای موجود، Rollback و رقابت اجراکنندگان آزموده شدند. تمرین بازیابی باز است. [PR #6](https://github.com/rosaalibaba20-creator/baios-core/pull/6) · [PR #13](https://github.com/rosaalibaba20-creator/baios-core/pull/13). |
| ۵. Event System | ۷۵ | مسیر قرارداد تا Outbox، Retry، Idempotency و Dead Letter در CI آزموده شد. `outbox-status` شمارش وضعیت دارد. قرارداد اثرهای جانبی و تمرین بازیابی بازند. [PR #1](https://github.com/rosaalibaba20-creator/baios-core/pull/1) · [PR #7](https://github.com/rosaalibaba20-creator/baios-core/pull/7). |
| ۶. API و کنترل دسترسی | ۷۵ | ایجاد و خواندن، ۴۰۱/۴۰۳، هویت و لغو، ثبت تصمیم و خطای Audit آزموده شدند. نتیجهٔ HTTP به همان شناسهٔ ردیابی پیوند می‌خورد. ارزیابی چهار محور L4 و رصدپذیری یکپارچه باز است. [PR #11](https://github.com/rosaalibaba20-creator/baios-core/pull/11) · [PR #13](https://github.com/rosaalibaba20-creator/baios-core/pull/13) · [PR #15](https://github.com/rosaalibaba20-creator/baios-core/pull/15). |
| ۷. Workflow و تأیید انسانی | ۰ | مسیر اجرایی Workflow با تایید انسانی در درخت مبنا یافت نشد. |
| ۸. AI | ۰ | مسیر اجرایی دستیار A1 در درخت مبنا یافت نشد. |
| ۹. Agent | ۰ | اجرای Agent در درخت مبنا یافت نشد. |
| ۱۰. Domain Pack | ۰ | اجرای دامنهٔ تجاری منتخب در درخت مبنا یافت نشد. |
| ۱۱. Automation | ۰ | اجرای خودکار قابلیت ارزش روزانه در درخت مبنا یافت نشد. |
| ۱۲. داشبورد | ۰ | رابط داشبورد در درخت مبنا یافت نشد. |
| ۱۳. امنیت و عملیات | ۲۵ | کنترل دسترسی، Audit و شمارش Outbox ادغام شده‌اند. مسیر عملیاتی، بازیابی و دروازهٔ ADR-072 بازند. [PR #7](https://github.com/rosaalibaba20-creator/baios-core/pull/7) · [PR #13](https://github.com/rosaalibaba20-creator/baios-core/pull/13). |
| ۱۴. تست جامع، پایلوت و عرضه | ۲۵ | CI حافظه و PostgreSQL برای اجزای موجود اجرا می‌شود. آزمون جامع هشت جزء، پایلوت و عرضه بازند. [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44703803671). |

پس از [PR #15](https://github.com/rosaalibaba20-creator/baios-core/pull/15) امتیاز هر ۱۴ مرحله ثابت است. میانگین اجرایی **۳۵٫۷٪** و تغییر نسبت به خط مبنا **۰ واحد درصد** است. [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44704515345).

مقیاس ثابت هر مرحله ۰ برای مستندات یا فقدان کد ادغام‌شده، ۲۵ برای بخشی از مسیر، ۵۰ برای مسیر اصلی همراه تست، ۷۵ برای مسیر انتهابه‌انتها و خطاهای اصلی با CI سبز و معیار باز، و ۱۰۰ برای همهٔ معیارهای پذیرش است.
