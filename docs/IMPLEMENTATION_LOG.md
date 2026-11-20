# دفتر پیاده‌سازی BAIOS

## ۲۰ نوامبر ۲۰۲۶، گزارش خطای CLI عملیاتی و بازصف بعد از قطع اتصال

- فرمان‌های عملیاتی، خطای پیکربندی، اتصال و عملیات دیتابیس را با خروج ۱ و پیام محدود گزارش می‌کنند. خطای schema خالی و دست‌نخوردن آن در PostgreSQL بررسی شد. اجرای محلی ۱۲۱ تست موفق و ۵۷ مورد PostgreSQL skip داشت. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44769868691) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44770108174) روی [`9a120ae`](https://github.com/rosaalibaba20-creator/baios-core/commit/9a120ae8b28bb5f4347da5525a17cd173f21a727) هر کدام ۱۲۱ تست حافظه‌ای و ۵۷ تست PostgreSQL 16 موفق ثبت کردند. [PR #37](https://github.com/rosaalibaba20-creator/baios-core/pull/37).
- آزمون بازصف، قطع ساختگی اتصال را پیش از گرفتن قفل و حفظ ردیف Dead Letter بررسی کرد. بعد از بازگشت اتصال، همان شناسه برای یک تلاش اضافه وارد صف شد. اجرای محلی ۱۲۱ تست موفق و ۵۸ مورد PostgreSQL skip داشت. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44770201771) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44770440790) روی [`90fe1cc`](https://github.com/rosaalibaba20-creator/baios-core/commit/90fe1cc965a1590599772d60331f792eda885a85) هر کدام ۱۲۱ تست حافظه‌ای و ۵۸ تست PostgreSQL 16 موفق ثبت کردند. [PR #38](https://github.com/rosaalibaba20-creator/baios-core/pull/38).
- گزینهٔ `--batch-size` انتخاب پیام را در PostgreSQL محدود می‌کند. آزمون، تحویل دو پیام به ترتیب و حفظ پیام سوم و شمار تلاش صفر تا دور بعد را تأیید کرد. اجرای محلی ۱۲۳ موفق و ۵۹ مورد PostgreSQL skip داشت. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44770512831) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44770713995) روی [`5c9d6f1`](https://github.com/rosaalibaba20-creator/baios-core/commit/5c9d6f118e49d9074a194253ebf86c3dfc46b309) هر کدام ۱۲۳ تست حافظه‌ای و ۵۹ تست PostgreSQL 16 موفق ثبت کردند. [PR #39](https://github.com/rosaalibaba20-creator/baios-core/pull/39).
- گام فنی مستقل بعدی، آزمون هم‌زمانی دسته‌های محدود Worker با پیام قفل‌شده و بررسی پیشروی صف پس از آزادشدن قفل است. مسیر تجاری همچنان به انتخاب دامنه و معیار ارزش روزانه از سوی مالک وابسته است.

## ۲۰ نوامبر ۲۰۲۶، زنده‌بودن Sandbox و آمادگی PostgreSQL

- HTTP زنده‌بودن فرایند را مستقل از اتصال می‌سنجد. آزمون‌ها خطای اتصال، schema خالی، نسخهٔ Migration غایب و جدول حذف‌شده را بررسی کردند. اجرای محلی ۱۱۵ تست موفق و ۵۳ مورد PostgreSQL skip داشت. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44765791883) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44766015429) روی [`70ece09`](https://github.com/rosaalibaba20-creator/baios-core/commit/70ece09686c78d8a21a098fcfbf518d921e64d1d) هر کدام ۱۱۵ تست حافظه‌ای و ۵۳ تست PostgreSQL 16 موفق ثبت کردند. [PR #31](https://github.com/rosaalibaba20-creator/baios-core/pull/31).
- CLI بررسی آماده‌بودن پیش از شروع Worker را با کد خروج و خروجی محدود فراهم کرد. اتصال پیکربندی‌نشده و رفتار پیش و پس از Migration آزموده شد. اجرای محلی ۱۱۶ تست موفق و ۵۴ مورد PostgreSQL skip داشت. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44766122514) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44766364271) روی [`2c44df4`](https://github.com/rosaalibaba20-creator/baios-core/commit/2c44df42dc87ee2b5d86093d0dcf25f52ee4b84b) هر کدام ۱۱۶ تست حافظه‌ای و ۵۴ تست PostgreSQL 16 موفق ثبت کردند. [PR #32](https://github.com/rosaalibaba20-creator/baios-core/pull/32).
- بررسی ساختار با پرس‌وجوی صفرردیفی، نبود ستون لازم Audit را حتی با دفتر Migration کامل تشخیص داد. اجرای محلی ۱۱۶ تست موفق و ۵۵ مورد PostgreSQL skip داشت. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44766439124) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44766614744) روی [`bbfda6f`](https://github.com/rosaalibaba20-creator/baios-core/commit/bbfda6fd4106730560969e21377ef8597c4f1b82) هر کدام ۱۱۶ تست حافظه‌ای و ۵۵ تست PostgreSQL 16 موفق ثبت کردند. [PR #33](https://github.com/rosaalibaba20-creator/baios-core/pull/33).
- آزمون بازیابی از دیتابیس خالی، پاسخ ناآمادهٔ HTTP و CLI را پیش از بازیابی و آمادگی هر دو را پیش از اجرای Worker تأیید کرد. اجرای محلی ۱۱۶ تست موفق و ۵۵ مورد PostgreSQL skip داشت. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44766692021) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44766909475) روی [`ecdc3a3`](https://github.com/rosaalibaba20-creator/baios-core/commit/ecdc3a373031e73076c1032e4bdfb2cd8b477187) هر کدام ۱۱۶ تست حافظه‌ای و ۵۵ تست PostgreSQL 16 موفق ثبت کردند. [PR #34](https://github.com/rosaalibaba20-creator/baios-core/pull/34).
- قطع ساختگی اتصال در آغاز دور Worker کد خروج ۱ و پیام محدود داد. شمار تلاش و وضعیت پیام حفظ شد و دور بعد همان پیام را یک‌بار تحویل داد. اجرای محلی ۱۱۶ موفق و ۵۶ مورد PostgreSQL skip داشت. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44767136337) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44767355669) روی [`d64b16d`](https://github.com/rosaalibaba20-creator/baios-core/commit/d64b16dc58f55d3da8f8c8f35b576734305a064b) هر کدام ۱۱۶ تست حافظه‌ای و ۵۶ تست PostgreSQL 16 موفق ثبت کردند. [PR #35](https://github.com/rosaalibaba20-creator/baios-core/pull/35).
- گام فنی مستقل بعدی، بررسی گزارش خطای فرمان‌های عملیاتی Sandbox هنگام اتصال ناموفق و محدودکردن خروجی به وضعیت قابل اقدام است. مسیر تجاری به انتخاب دامنه و معیار ارزش روزانه از سوی مالک وابسته است.

## ۲۰ نوامبر ۲۰۲۶، علت پیشنهاد A1 و سازگاری دادهٔ قدیمی

- پاسخ پیشنهاد کد علت و شمار روز تقویمی تا پایان را اضافه کرد. روز آغاز، قرارداد یک‌روزه، روز پایان، و آستانه‌های ۲۹، ۳۰ و ۳۱ روز آزموده شدند. کد اقدام و تاریخ ارزیابی موجود حفظ شدند. اجرای محلی ۱۱۲ موفق و ۵۱ مورد PostgreSQL skip داشت. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44759697909) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44759973934) روی [`732c634`](https://github.com/rosaalibaba20-creator/baios-core/commit/732c634a68932000e0beb45deb816eb4ae6d96d2) هر کدام ۱۱۲ تست حافظه‌ای و ۵۱ تست PostgreSQL 16 موفق ثبت کردند. [PR #28](https://github.com/rosaalibaba20-creator/baios-core/pull/28).
- دادهٔ قدیمی نامعتبر به بررسی دستی ارجاع می‌شود و علت، جزئیات خام را بازنمی‌گرداند. خطای ثبت Audit پیش از خواندن قرارداد پاسخ ۵۰۳ می‌دهد. اجرای محلی ۱۱۳ موفق و ۵۲ مورد PostgreSQL skip داشت. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44760078588) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44760287919) روی [`9cb894d`](https://github.com/rosaalibaba20-creator/baios-core/commit/9cb894d51bcf035cb33ac8b26ef28ecddaa09550) هر کدام ۱۱۳ تست حافظه‌ای و ۵۲ تست PostgreSQL 16 بدون skip موفق ثبت کردند. [PR #29](https://github.com/rosaalibaba20-creator/baios-core/pull/29).
- گام فنی مستقل بعدی، بررسی Health و Readiness داخلی Sandbox برای تشخیص زنده‌بودن فرایند و آماده‌بودن PostgreSQL بدون افشای جزئیات اتصال است. انتخاب دامنهٔ تجاری و معیار ارزش روزانه به تصمیم مالک وابسته است.

## ۲۰ نوامبر ۲۰۲۶، انتخاب و بازصف‌کردن Dead Letter در Sandbox

- بازصف‌کردن فقط برای یک شناسهٔ واجد شرایط یک تلاش اضافه می‌دهد. آزمون‌های PostgreSQL حفظ شناسه و زمان، رد بازصف‌کردن تکراری، پیام قفل‌شده یا تحویل‌شده، و بازگشت به Dead Letter در شکست تلاش تازه را پوشش دادند. اجرای محلی ۱۰۷ تست موفق و ۴۹ مورد PostgreSQL skip داشت. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44745196873) روی `ff10e65` و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44745418924) روی [`214686e`](https://github.com/rosaalibaba20-creator/baios-core/commit/214686e8422f2787a47af7aae01f8bf6bc74307c) هر کدام ۱۰۷ تست حافظه‌ای و ۴۹ تست PostgreSQL 16 موفق ثبت کردند. [PR #24](https://github.com/rosaalibaba20-creator/baios-core/pull/24).
- فهرست خواندنی و صفحه‌بندی‌شده فقط شناسه، زمان UTC و شمار و سقف تلاش را برمی‌گرداند. ترتیب و دست‌نخوردن ردیف‌ها آزموده شد. اجرای محلی ۱۰۹ تست موفق و ۵۰ مورد PostgreSQL skip داشت. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44745520868) روی `b3f5c18` و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44745717658) روی [`aad5c18`](https://github.com/rosaalibaba20-creator/baios-core/commit/aad5c186b7a81da0eb582586663c17c3b231df02) هر کدام ۱۰۹ تست حافظه‌ای و ۵۰ تست PostgreSQL 16 موفق ثبت کردند. [PR #25](https://github.com/rosaalibaba20-creator/baios-core/pull/25).
- آزمون یکپارچهٔ بعدی، ثبت یک اثر مستقل، رسیدن به Dead Letter، ماندن در صف متوقف و بازپخش با همان شناسه را بررسی کرد. همهٔ تلاش‌ها همان شناسه را داشتند و تنها یک رسید باقی ماند. اجرای محلی ۱۰۹ تست موفق و ۵۱ مورد PostgreSQL skip داشت. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44745821802) روی `f6215c3` و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44746010038) روی [`5acd1e2`](https://github.com/rosaalibaba20-creator/baios-core/commit/5acd1e2de62845e006afdb7cafc0d2746a376fe1) هر کدام ۱۰۹ تست حافظه‌ای و ۵۱ تست PostgreSQL 16 موفق داشتند. [PR #26](https://github.com/rosaalibaba20-creator/baios-core/pull/26).
- گام فنی مستقل بعدی، قابل‌توضیح‌کردن پیشنهاد A1 با ثبت علت قاعده و بررسی مرزهای زمانی آن است. انتخاب دامنهٔ تجاری و معیار ارزش روزانه به تصمیم مالک وابسته است.

## ۲۰ نوامبر ۲۰۲۶، Audit جداگانهٔ پیشنهاد پیگیری

- درخواست موفق، ناشناس و دارای قرارداد ناموجود با عمل `recommend` از خواندن عادی تفکیک شدند. بازیابی رکورد در Container تازه و حفظ قرارداد و Outbox آزموده شد.
- اجرای محلی ۱۰۶ موفق و ۴۶ مورد PostgreSQL skip داشت. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44743852063) روی `01fe838` و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44744044044) روی [`1a7a965`](https://github.com/rosaalibaba20-creator/baios-core/commit/1a7a96563e4d9a84b2788045a88d97c5a6350b94) هر کدام ۱۰۶ تست حافظه‌ای و ۴۶ تست PostgreSQL 16 موفق داشتند. [PR #22](https://github.com/rosaalibaba20-creator/baios-core/pull/22).
- برای جریان محصول، مالک باید نخستین دامنهٔ تجاری و مسئلهٔ روزانهٔ قابل سنجش را انتخاب کند. در کار فنی مستقل، قرارداد بازپخش پیام Dead Letter در Sandbox بررسی شود.

## ۲۰ نوامبر ۲۰۲۶، پیشنهاد پیگیری قرارداد در Sandbox

- مسیر خواندنی پیشنهاد، تاریخ UTC و کد توصیه را از تاریخ‌های قرارداد برمی‌گرداند. قواعد آغاز آتی، پایان گذشته، بازهٔ ۳۰ روزه و دادهٔ قدیمی ناسالم آزموده شدند. رد درخواست بدون احراز هویت، Audit و حفظ قرارداد و Outbox در حافظه و PostgreSQL بررسی شدند.
- اجرای محلی ۱۰۶ تست موفق داشت و ۴۶ تست PostgreSQL به‌دلیل محدودیت سوکت skip شدند. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44743490406) روی `cf88e1d` و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44743674614) روی [`4998ec7`](https://github.com/rosaalibaba20-creator/baios-core/commit/4998ec7486b31fc94adc2f04e796b79c3d104a17) هر کدام ۱۰۶ تست حافظه‌ای و ۴۶ تست PostgreSQL 16 موفق داشتند. [PR #21](https://github.com/rosaalibaba20-creator/baios-core/pull/21).
- پیشرفت ۳۹٫۳٪ شد. تفکیک Audit در گام بعدی بررسی شد.

## ۲۰ نوامبر ۲۰۲۶، تکرارناپذیری اثر ساختگی مصرف‌کننده

- اثر ساختگی در اتصال مستقل ثبت شد و ثبت تحویل Worker با خطای PostgreSQL شکست خورد. Worker تازه همان `event_id` را تکرار کرد. تنها یک رسید باقی ماند و تحویل در تلاش دوم ثبت شد.
- تست محلی ۹۷ موفق و ۴۵ مورد PostgreSQL skip داشت. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44743067562) روی `8555ead` و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44743347114) روی `3eb9e6c` هر کدام ۹۷ تست حافظه‌ای و ۴۵ تست PostgreSQL 16 موفق داشتند. [PR #20](https://github.com/rosaalibaba20-creator/baios-core/pull/20). اجرای جداگانهٔ خط مبنای تاریخی `c916dd8` نیز ۶۶ تست موفق داشت.

## ۲۰ نوامبر ۲۰۲۶، تکمیل مرحلهٔ PostgreSQL و Migration

- آزمون PostgreSQL با `pg_dump` و `pg_restore` نسخهٔ پشتیبان ساختگی را در دیتابیس خالی بازیابی کرد. خواندن قرارداد از HTTP، تصمیم و نتیجهٔ Audit، تاریخچهٔ Migration، جزئیات Outbox و نشانگر تحویل حفظ شدند. Worker پس از بازیابی فقط رویداد معلق را تحویل داد.
- اجرای حافظه‌ای محلی ۹۷ تست موفق داشت. در اجرای کامل محلی ۹۷ تست موفق بود و ۴۴ تست PostgreSQL به‌دلیل منع ساخت سوکت و نبود سرور ایزوله skip شدند. نخستین اجرای CI ناسازگاری نسخهٔ ابزار بازیابی Runner با PostgreSQL 16 را نشان داد. اجرای بعدی از ابزارهای داخل سرویس PostgreSQL 16 استفاده کرد. [CI اولیه](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44707834806). [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44708165119) روی `63476ab` و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44708329790) روی [`638624b`](https://github.com/rosaalibaba20-creator/baios-core/commit/638624bfdeea4c4a4b186862f62665b43e6502ff) هر کدام ۹۷ تست حافظه‌ای و ۴۴ تست PostgreSQL 16 موفق بدون skip ثبت کردند. [PR #18](https://github.com/rosaalibaba20-creator/baios-core/pull/18)
- امتیاز مرحلهٔ ۴ به ۱۰۰ و امتیاز کل به ۳۷٫۵٪ رسید. اقدام بعدی، آزمون قرارداد اثر جانبی مصرف‌کننده در Retry است.

## ۲۰ نوامبر ۲۰۲۶، آزمون سرتاسری Sandbox و Outbox

- سناریوی PostgreSQL احراز هویت، رد نوشتن برای خواننده، بازپخش ایجاد، ثبت Audit، شکست مصرف‌کننده، Retry پس از راه‌اندازی Worker تازه، تحویل با شناسه و زمان رویداد اولیه و بازیابی قرارداد را در یک مسیر اجرا کرد.
- آزمون حافظه‌ای محلی ۹۷ موفق بود. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44704747629) روی `b6bf874` و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44704890753) روی [`6255665`](https://github.com/rosaalibaba20-creator/baios-core/commit/6255665f03800bf8f0cd83cafc8dcb5561836a57) هر کدام ۹۷ تست حافظه‌ای و ۴۳ تست PostgreSQL 16 موفق داشتند. [PR #16](https://github.com/rosaalibaba20-creator/baios-core/pull/16)
- خط مبنا و امتیاز جاری ۳۵٫۷٪ است. اقدام بعدی، آزمون بازیابی نسخهٔ پشتیبان یک دیتابیس کاملاً آزمایشی است.

## ۲۰ نوامبر ۲۰۲۶، نتیجهٔ عملیات در Audit

- Migration ۴ کد HTTP نتیجه را با همان شناسهٔ ردیابی روی نخستین نتیجهٔ درخواست مجاز ثبت می‌کند. مسیرهای ۲۰۰، ۴۰۴، ۴۰۹، ۴۲۲ و ۵۰۳ و حفظ تصمیم ردشده آزموده شدند. در شکست ثبت نتیجه، رکورد تصمیم باقی می‌ماند، نتیجه خالی می‌ماند و شناسهٔ ردیابی در لاگ محدود ثبت می‌شود.
- آزمون حافظه‌ای محلی ۹۷ موفق بود. در اجرای کامل محلی ۴۳ تست به‌علت محدودیت سوکت ایزوله skip شدند. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44704337391) روی `3e41de6` و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44704515345) پس از ادغام در [`ce31f9b`](https://github.com/rosaalibaba20-creator/baios-core/commit/ce31f9bd2a70d7efe2fce14f80568abf939030ca) هر کدام ۹۷ تست حافظه‌ای و ۴۳ تست PostgreSQL 16 موفق داشتند. [PR #15](https://github.com/rosaalibaba20-creator/baios-core/pull/15)
- امتیاز کل ۳۵٫۷٪ ماند. اقدام بعدی، ارزیابی مسیر یکپارچهٔ چهار محور L4 از هویت API تا Audit و Outbox است.

## ۲۰ نوامبر ۲۰۲۶، هویت مستقل Sandbox

- هویت‌های هم‌نقش کاربر و سرویس در Audit با شناسه‌های جدا ثبت شدند. خواندن، نوشتن، رد نقش نادرست، رد شناسهٔ اعلام‌شده در درخواست و لغو یک هویت پس از راه‌اندازی دوباره با دادهٔ ساختگی آزموده شدند. Migration ۳ سوابق نسخهٔ ۲ را نگه داشت. توکن در Audit، لاگ و پاسخ ثبت نمی‌شود.
- آزمون محلی ۹۵ تست موفق داشت. ۴۲ تست PostgreSQL بدون سرور محلی skip شدند و تلاش برای راه‌اندازی سرور ایزوله با منع بازکردن سوکت روبه‌رو شد. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44703557404) روی رأس `b89cf04` و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44703803671) پس از ادغام در [`a5a76b2`](https://github.com/rosaalibaba20-creator/baios-core/commit/a5a76b28a446681629e26c4d0676bb5735f0b6bc) هر کدام ۹۵ تست حافظه‌ای و ۴۲ تست PostgreSQL 16 موفق و بدون skip داشتند. [PR #13](https://github.com/rosaalibaba20-creator/baios-core/pull/13)
- خط مبنای ۱۴ مرحله در [نقشهٔ راه](ROADMAP_STATUS.md) ثبت شد. اقدام بعدی، ثبت نتیجهٔ عملیات به‌ازای شناسهٔ ردیابی است.

## ۲۰ نوامبر ۲۰۲۶، ثبت تصمیم دسترسی Sandbox

- Migration ۲ و ثبت تصمیم دسترسی، عدم احراز هویت، عدم مجوز و مجازبودن را با شناسهٔ ردیابی مستقل و بدون دادهٔ قرارداد یا اعتبارنامه در PostgreSQL ذخیره می‌کنند. در خطای ثبت، اقدام مجاز شروع نمی‌شود و دلیل در لاگ محدود ثبت می‌شود. ۸۹ تست حافظه‌ای محلی موفق شدند. [CI روی رأس `73492ed`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44682397618) شامل ۸۹ تست حافظه‌ای و ۴۰ تست PostgreSQL 16 موفق و بدون skip بود. ارتقا از نسخهٔ ۱، بازیابی سوابق با Container جدید و رفتار خطای Audit تأیید شد. تغییر در `3ab9322` ادغام شد. [PR #11](https://github.com/rosaalibaba20-creator/baios-core/pull/11)
- اقدام بعدی، اتصال هویت فردی کاربر و سرویس به مجوز و Audit است.

## ۲۰ نوامبر ۲۰۲۶، مرز HTTP برای Contract Sandbox

- FastAPI دو مسیر ایجاد و خواندن با مجوز نقش‌های جداگانه دارد. تست‌ها انکار دسترسی، Replay، اعتبارسنجی، تعارض، خواندن قرارداد در Container تازه و خروجی محدود خطای دیتابیس را پوشش می‌دهند. آزمون‌های حافظه‌ای محلی ۸۸ موفق بودند. نتیجهٔ [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44681786639) شامل ۸۸ تست حافظه‌ای و ۳۸ تست PostgreSQL 16 موفق و بدون skip بود. رأس شاخه `8ec524c` در `389796b` ادغام شد. [PR #9](https://github.com/rosaalibaba20-creator/baios-core/pull/9)
## ۲۰ نوامبر ۲۰۲۶، اجرای Contract Sandbox

- CLI قرارداد، ورودی صریح و خروجی JSON برای ایجاد و خواندن قرارداد دارد. تست‌ها اجرای دو فرایند جدا، تکرار درخواست، شناسهٔ ناموجود، تعارض، دادهٔ نامعتبر و خطای امن دیتابیس را بررسی می‌کنند. آزمون حافظه‌ای محلی ۸۵ موفق بود. هر دو job در [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44681287820) موفق شدند. تغییر در `5a0508c` ادغام شد. [PR #8](https://github.com/rosaalibaba20-creator/baios-core/pull/8)

## ۲۰ نوامبر ۲۰۲۶، رصد وضعیت Outbox

- دستور `outbox-status` تعداد پیام‌های تازه، آمادهٔ Retry، تحویل‌شده، Dead Letter و گیرکرده را به‌صورت JSON می‌دهد. تست‌های تکمیلی، خروجی صفر و وضعیت ترکیبی را بدون نمایش شناسه، payload یا متن خطا بررسی می‌کنند. آزمون‌های حافظه‌ای محلی ۸۴ موفق بودند. CI نخست نشان داد متن راه‌اندازی EventBus قالب JSON را مختل می‌کند. پیام به لاگ debug منتقل شد و هر دو job در [اجرای مجدد](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44681087588) موفق شدند. تغییر در `39c675b` ادغام شد. [PR #7](https://github.com/rosaalibaba20-creator/baios-core/pull/7)
- زمان‌بندی ادامهٔ توسعه برای هر روز ساعت ۱۲ تهران فعال شد.

## ۲۰ نوامبر ۲۰۲۶، Migration PostgreSQL

- دستور `init-db` نسخهٔ پایهٔ schema را در یک تراکنش و با قفل هم‌زمانی اعمال می‌کند. سناریوهای نصب خالی، ارتقای schema دارای داده، شکست و Rollback و رقابت دو اجرا در CI موفق شدند. تغییر در `403aac5` ادغام شد. [PR #6](https://github.com/rosaalibaba20-creator/baios-core/pull/6) · [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44680651706)

## ۲۰ نوامبر ۲۰۲۶، خواندن قرارداد

- برای Contract Sandbox، مسیر `Container().get_contract_use_case.execute(contract_id)` از مخزن موجود خواند و برای شناسهٔ ناشناخته `None` برگرداند. آزمون‌های جدید بازیابی قرارداد ثبت‌شده و فقدان اثر رویدادی هنگام خواندن را بررسی می‌کنند. آزمون‌های حافظه‌ای محلی ۸۴ موفق بودند. آزمون PostgreSQL خواندن پس از ساخت Container تازه را تأیید کرد. هر دو job در [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44680367936) موفق شدند. تغییر در `c5ca449` ادغام شد. [PR #5](https://github.com/rosaalibaba20-creator/baios-core/pull/5)

## ۲۰ نوامبر ۲۰۲۶، حافظهٔ اجرایی و DateRange

- پنج فایل حافظهٔ اجرایی و دروازهٔ MVP در `d2aa57c` ادغام شدند. هر دو job در [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44679988429) موفق شدند. [PR #3](https://github.com/rosaalibaba20-creator/baios-core/pull/3)
- `DateRange` در Shared Kernel قرار دارد، با برابری مقداری و تغییرناپذیری. قرارداد از مسیر مشترک استفاده می‌کند و مسیر واردسازی قبلی به همان کلاس اشاره دارد. چهار تست، روز کبیسه، روز یکسان، ترتیب نامعتبر و واردسازی قبلی را پوشش می‌دهند. آزمون‌های حافظه‌ای محلی ۸۳ موفق بودند. هر دو job در [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44680165557) موفق شدند. تغییر در `886d31c` ادغام شد. [PR #4](https://github.com/rosaalibaba20-creator/baios-core/pull/4)
## ۲۰ نوامبر ۲۰۲۶، Shared Kernel رویداد دامنه

- رأس بازبینی‌شدهٔ PR شمارهٔ ۲، `92aac60`، در `3b1dc65` ادغام شد. `DomainEvent`، شناسهٔ پایدار، زمان و قالب سازگار پیام را به مرز دامنه و Outbox متصل می‌کند.
- هر دو job در [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44618797826) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44679487738) موفق شدند. آزمون ثبت‌شدهٔ PostgreSQL 16.2 در شاخهٔ PR شامل ۱۰۶ تست موفق بود. آزمون سازگاری پیام، شناسه، زمان و payload را پس از خواندن پیام ساخته‌شده قبل از تغییر بررسی کرد. [PR #2](https://github.com/rosaalibaba20-creator/baios-core/pull/2)

## Core نسخهٔ 0.1.0

- PR شمارهٔ ۱، کامیت ادغام `3756cd3)، PostgreSQL و مسیر تراکنشی قرارداد و Outbox را اضافه کرد. شکست SQL در Handler، Retry در نشست تازه، رسیدن به Dead Letter، شکست ثبت وضعیت، رقابت Workerها، تکرار درخواست و Rollback در تست‌ها پوشش داده شدند.
- آزمون ثبت‌شده پس از تکمیل این PR روی PostgreSQL 16.2 شامل ۱۰۴ تست موفق بود. هر دو job در [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44617658918) موفق شدند. [PR #1](https://github.com/rosaalibaba20-creator/baios-core/pull/1)
- مبنای پیش از ادغام `c916dd8` بود. ممیزی آن نسخه ۶۶ تست موفق ثبت کرد. مسیر حافظه‌ای و Stubهای پایگاه داده به آن مقطع مربوط بودند.

برای هر اقدام بعدی نتیجهٔ آزمون، شناسهٔ PR و کامیت، معیار پذیرش، وضعیت CI و اولین کار باقی‌مانده را ثبت کنید.
