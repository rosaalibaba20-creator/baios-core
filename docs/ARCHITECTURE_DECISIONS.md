# تصمیم‌های معماری BAIOS

## مصوبات Architecture Bible v1.4

| مرجع | تصمیم قابل اجرا |
| --- | --- |
| ADR-084 و شکل ۵۴.۱ | MVP شامل Core، EventBus، Contract Sandbox، یک دامنهٔ تجاری واقعی، API، Database، یک AI Assistant ساده و یک Daily Value Feature است. هر هشت جزء پیش از گسترش دامنه به موتورهای دیگر باید هم‌زمان به L4 برسند. |
| ADR-085 | هر وظیفه باید جزء رسمی MVP، پیشرفت بلوغ و معیار قابل آزمون را مشخص کند. استثنا به تأیید صریح مالک پروژه نیاز دارد. |
| شکل ۵۱.۱، بخش‌های ۵۲.۱۲ و ۵۴.۴، ADR-073 | سطح L4 به آزمون خودکار و بازبینی کد نیاز دارد. چهار محور دروازهٔ MVP صحت، رویدادمحوری، امنیت و رصدپذیری‌اند. شواهد در [وضعیت نقشهٔ راه](ROADMAP_STATUS.md) ثبت می‌شوند. آمادگی استقرار واقعی دروازهٔ جداگانهٔ ADR-072 دارد. |
| فصل ۵۴، جدول ۵۴.۱ | نخستین MVP برای یک سازمان و یک دستیار در سطح A1 ساخته می‌شود. چندمستأجری SaaS، Trust Engine، City OS و موتورهای پیشرفته پس از دروازهٔ MVP قرار دارند. |

## تصمیم‌های تثبیت‌شده در مخزن

- مرز HTTP فصل ۳۸ با FastAPI کار می‌کند و ایجاد و خواندن را به Application می‌سپارد. پیکربندی هویت Sandbox به هر کاربر و سرویس شناسهٔ پایدار و نقش می‌دهد. در حالت هویت، توکن‌های محیطی نقش‌محور پذیرفته نمی‌شوند. حذف رکورد و راه‌اندازی دوبارهٔ فرایندها دسترسی آن هویت را لغو می‌کند. Migration ۳ ستون‌های اختیاری شناسه و نوع را به Audit نسخهٔ ۲ اضافه می‌کند. سوابق قدیمی حفظ می‌شوند. ثبت تصمیم پیش از عملیات و رفتار توقف هنگام خطای Audit باقی‌اند. قرارداد HTTP و تراکنش قرارداد و Outbox تغییر نکردند. Migration ۴ نتیجهٔ HTTP را برای تصمیم مجاز به همان رکورد می‌افزاید. ثبت نتیجه بعد از عملیات است و هر شکست با شناسهٔ ردیابی و کد HTTP ثبت می‌شود. ردیف‌های قبلی نتیجهٔ خالی دارند. تراکنش قرارداد و Outbox مستقل می‌ماند. [PR #15](https://github.com/rosaalibaba20-creator/baios-core/pull/15) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44704515345). [PR #13](https://github.com/rosaalibaba20-creator/baios-core/pull/13) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44703803671)

- تراکنش ایجاد قرارداد، قرارداد و Outbox را با هم ثبت می‌کند. `contract_id` کلید تکرار این Command است. یک درخواست با همان داده نتیجهٔ قبلی را می‌گیرد و درخواست متعارض رد می‌شود. [PR #1](https://github.com/rosaalibaba20-creator/baios-core/pull/1)
- بعد از rollback نشست Handler، شمارندهٔ Retry و Dead Letter با همان شناسهٔ پیام در تراکنش جدا ثبت می‌شوند. قفل PostgreSQL شکاف میان دو تراکنش را می‌پوشاند. مصرف‌کنندهٔ بیرونی باید تکرار تحویل را با `event_id` مدیریت کند. [PR #1](https://github.com/rosaalibaba20-creator/baios-core/pull/1)
- `DomainEvent` شناسه و زمان رویداد را یک‌بار تولید می‌کند. `ContractCreated` نام و قالب دادهٔ موجود را حفظ می‌کند و Outbox همان شناسه و زمان را ذخیره می‌کند. [PR #2](https://github.com/rosaalibaba20-creator/baios-core/pull/2)
- فصل ۵۴ Policy Context را برای دامنهٔ تجاری پیشنهاد می‌کند. کد فعلی Contract Sandbox مبنای تمرین جریان فنی است. انتخاب مشتری پایلوت، فرایند تجاری و قابلیت ارزش روزانه در [فهرست موانع](BLOCKERS.md) پیگیری می‌شود.

- آزمون یکپارچهٔ Sandbox از مسیر عمومی HTTP و Worker موجود عبور می‌کند. تصمیم HTTP با شناسهٔ درخواست و گزارش Outbox با شناسهٔ رویداد ارزیابی می‌شوند. سازگاری قرارداد HTTP، شکل رویداد و رفتار Retry حفظ شد. آزمون اثرهای واقعی بیرونی و دروازهٔ عملیاتی بازند. [PR #16](https://github.com/rosaalibaba20-creator/baios-core/pull/16) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44704890753).

- تمرین بازیابی Database از نسخهٔ پشتیبان منطقی در دو دیتابیس موقت با دادهٔ ساختگی اجرا شد. بازیابی جداول و تاریخچهٔ Migration در یک تراکنش و سازگاری با API و Worker موجود بررسی شد. حفظ نشانگر تحویل از تکرار رویداد تحویل‌شده در این سناریو جلوگیری کرد. دروازهٔ بازیابی عملیاتی ADR-072 باز است. [PR #18](https://github.com/rosaalibaba20-creator/baios-core/pull/18) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44708329790).

- آزمون EventBus رسید مصرف‌کننده را در تراکنش مستقل با کلید `event_id` ثبت می‌کند. Retry تحویل را از سر می‌گیرد. یکتایی اثر از کلید ذخیره‌شدهٔ مصرف‌کننده می‌آید. اتصال واقعی باید همین قرارداد را رعایت کند. [PR #20](https://github.com/rosaalibaba20-creator/baios-core/pull/20) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44743347114).
- نخستین مسیر A1 در Sandbox فقط پیشنهاد مبتنی بر قواعد تاریخ می‌دهد. مجوز خواندن، Audit و مرز Application موجود را به کار می‌گیرد. قرارداد، Outbox و شکل پاسخ مسیرهای قبلی تغییر نکردند. آستانهٔ ۳۰ روز قاعدهٔ Sandbox است. [PR #21](https://github.com/rosaalibaba20-creator/baios-core/pull/21) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44743674614).
- Audit مسیر پیشنهاد از عمل `recommend` استفاده می‌کند. خواندن و نوشتن معمول نام پیشین دارند و ردیف‌های ذخیره‌شده دست‌نخورده‌اند. [PR #22](https://github.com/rosaalibaba20-creator/baios-core/pull/22) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44744044044).

- بازصف Dead Letter از همان قفل Worker و به‌روزرسانی شرطی PostgreSQL استفاده می‌کند. پیام واجد شرایط یک تلاش جدید می‌گیرد. شمار تلاش پیشین، آخرین خطا و شناسهٔ رویداد حفظ می‌شوند. نشانگر تحویل از بازصف‌کردن جلوگیری می‌کند. CLI پیام را مستقیماً تحویل نمی‌دهد و Worker مسیر معمول را اجرا می‌کند. فهرست فقط فرادادهٔ لازم برای انتخاب پیام را می‌خواند. [PR #24](https://github.com/rosaalibaba20-creator/baios-core/pull/24) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44745418924) · [PR #25](https://github.com/rosaalibaba20-creator/baios-core/pull/25) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44745717658).
- ثبت اثر خارج از تراکنش Worker به تکرارناپذیری ارائه‌دهنده نیاز دارد. در آزمون ساختگی، رسید یکتا در Retry و بازپخش دستی حفظ شد. [PR #26](https://github.com/rosaalibaba20-creator/baios-core/pull/26) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44746010038).
