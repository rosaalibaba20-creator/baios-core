# دفتر پیاده‌سازی BAIOS

## ۳۰ دسامبر ۲۰۲۶ | حفظ تعداد تلاش‌های تحویل پس از بازیابی

در شاخهٔ `dev/l4-outbox-recovery-20261230` بر پایهٔ `8e41783`، آزمون `test_restore_preserves_outbox_retry_budget_and_dead_letters` در [آزمون‌های بازیابی](../tests/tests/test_postgres_restore.py) صف عمومی EventBus را در دو پایگاه مجزای PostgreSQL می‌سنجد. پس از بازیابی، یک پیام در آخرین فرصت تحویل شد، پیام دوم پس از آخرین شکست به صف پیام‌های ناموفق رفت و پیام سوم که پیش‌تر از چرخه خارج شده بود دوباره انتخاب نشد. پس از راه‌اندازی مجدد، تعداد پیام‌های انتخاب‌شده صفر بود.

در چهار اجرای منفی محلی و موقت، هر بار روی مقصد ساختگی تازه، آزمون صفر شدن شمارنده، حذف آخرین خطا، افزایش سقف تلاش و برداشتن علامت خروج از چرخه را جداگانه تشخیص داد. شناسه و محتوای رویداد پیش و پس از بازیابی مقایسه می‌شوند. طرح پایگاه و رفتار اجرایی تغییری نکردند.

اجرای محلی با ۵۸۱ آزمون بدون پایگاه، ۲۹۰ آزمون PostgreSQL و ۲ آزمون Chromium در مجموع ۸۷۳ آزمون و ۱۶۳ زیرآزمون موفق داشت. شکست و پرش صفر بود. هشدار سازگاری AnyIO با pytest 10 باقی است. شواهد به صف عمومی و مصرف‌کنندهٔ داخلی محدود است. تمرین همدان روی میزبان مجاز و بازبینی مستقل باقی است و پذیرش L4 در وضعیت HOLD است.

## ۳۰ دسامبر ۲۰۲۶ | تطبیق رویدادهای باشگاه پس از بازیابی

در شاخهٔ `dev/l4-hmd18-trace-20261230` بر پایهٔ `5ac28bc`، آزمون پیوستهٔ همدان از [پرس‌وجوی فقط‌خواندنی](../deploy/staging/hmd18_trace.sql) برای بررسی سه درخواست عضویت، خرید و مراجعه استفاده می‌کند. شناسهٔ پیام و زمان‌های رویداد و ممیزی در مبدأ، پس از بازگشایی و پس از بازیابی مقایسه می‌شوند. [راهنمای ثبت شاهد](CUSTOMER_CLUB_REHEARSAL_RECORDER_FA.md) روش اجرا روی فروشگاه ساختگی جدا را توضیح می‌دهد.

در پنج تمرین منفی مجزا با PostgreSQL 16.2 ایزوله، پس از بازیابی یکی از این تغییرات عمدی در مقصد ایجاد شد. شناسهٔ پیام عضویت عوض شد، یک فیلد اضافی به محتوای پیام افزوده شد، مجوز فعالیت در ممیزی به منع تغییر یافت، یک پیام بدون درخواست اضافه شد یا شناسه‌های درخواست خرید و مراجعه جابه‌جا شدند. آزمون قبلی هر پنج مورد را پذیرفت. در آزمون جدید تغییر شناسه در مقایسه با مبدأ آشکار شد و چهار مورد دیگر خروجی نامعتبر دادند. در اجرای عادی نیز فروشندهٔ دیگر، فروشگاه دیگر و جابه‌جایی درخواست‌ها رد می‌شوند. این آزمایش‌ها نقص پوشش آزمون قبلی را نشان می‌دهند و شواهد خرابی واقعی نیستند.

مجموعهٔ محلی با ۵۸۱ آزمون بدون پایگاه، ۲۸۹ آزمون PostgreSQL و ۲ آزمون Chromium، در مجموع ۸۷۲ آزمون و ۱۶۳ زیرآزمون بدون شکست یا پرش موفق بود. هشدار سازگاری AnyIO با pytest 10 باقی است. تحویل صف عمومی آزمون جداگانه دارد. گام بعد تطبیق روی میزبان مجاز و ثبت مشاهدهٔ انسان است. پذیرش L4 همچنان HOLD است.

## ۲۹ دسامبر ۲۰۲۶ | تطبیق خرید و گزارش بازیابی باشگاه مشتریان

در شاخهٔ `dev/l4-hmd-probe-20261229` بر پایهٔ `39f8ba3`، [تمرین HMD-16 و HMD-17](../deploy/staging/README_FA.md) تاریخچهٔ خرید ساختگی و چهار شاخص هر دو فروشگاه را در بازهٔ اصلی تهران بررسی می‌کند. اجرای `verify` به فایل مرجع محلی ساخته‌شده توسط `write` نیاز دارد. این تغییر بر API و ساختار پایگاه اثر ندارد.

در نسخهٔ قبلی، جایگزین شدن خرید با حفظ تعداد یک و تغییر شمارندهٔ مراجعه تشخیص داده نمی‌شد. آزمون عبور از نیمه‌شب تهران نیز شکست خورد. شش آزمون جدید، از جمله رد فایل ناقص و جلوگیری از ثبت دوباره، در نسخهٔ اصلاح‌شده گذشتند. آزمون قدیمی مسیر پیشنهاد به شکل نوشتن نشانی در کد وابسته بود. مسیر صریح حفظ شد و آزمون بدون تغییر گذشت.

در تمرین محلی با API و PostgreSQL 16.2 و واسط محلی Compose، گزارش مالک پیش از راه‌اندازی مجدد، پس از آن و بعد از بازیابی یکسان بود. زمان مشاهده‌شده تا آمادگی HTTP برابر ۱٫۰۱۹ ثانیه بود. در مقصد آزمایشی جداگانه فقط شناسهٔ خرید تغییر کرد. با وجود ثابت بودن تعداد خرید، ابزار مغایرت را اعلام کرد.

در اجرای نهایی محلی، ۵۸۱ آزمون بدون پایگاه، ۲۸۹ آزمون PostgreSQL و دو آزمون Chromium بدون شکست یا پرش موفق شدند. جمع بدون تکرار ۸۷۲ آزمون اصلی و ۱۶۳ زیرآزمون است. هشدار سازگاری AnyIO با pytest 10 باقی است. گام بعد، تکرار روی میزبان مجاز و ثبت نظر فروشنده و مالک است. وضعیت L4 همچنان HOLD است.

## ۲۹ دسامبر ۲۰۲۶ | اعتبار تأییدهای تمرین باشگاه مشتریان

در شاخهٔ `dev/l4-hmd-evidence-20261229` بر پایهٔ `ea92b44`، اصلاح یا افزودن مرحلهٔ تمرین همدان پس از ثبت نظر انسانی، تأییدهای همان نسخه را با مراحلش در تاریخچه نگه می‌دارد. نظر پیشین به نسخهٔ تغییرکرده منتقل نمی‌شود. پیش از پذیرش، فروشنده و مالک باید نسخهٔ جاری را بررسی کنند. [راهنمای جلسه](CUSTOMER_CLUB_REHEARSAL_RECORDER_FA.md) به‌روز شد.

چهار آزمون پیش از اصلاح شکست خوردند. پس از اصلاح، هر ۱۵ آزمون ابزار گذشت. در تمرین ساختگی ۱۸مرحله‌ای، پس از دو تصحیح HMD-17، هر دو نسخه در تاریخچهٔ JSON باقی ماندند. ثبت نامعتبر اثری بر تأیید جاری نداشت. گزارش روی فایل جلسه یا پیوند سخت و نمادین به آن نوشته نشد. فایل‌های معتبر قبلی بدون تاریخچه قابل خواندن‌اند. ابزار اصالت گفته‌ها یا تغییرات دستی بیرون از برنامه را تأیید نمی‌کند.

آزمون محلی با PostgreSQL 16.2 ایزوله شامل ۸۶۴ آزمون بود. اجرای جداگانهٔ بدون پایگاه ۵۷۵ آزمون را تأیید کرد و ۲۸۹ آزمون پایگاه را کنار گذاشت. با دو آزمون Chromium، در مجموع ۸۶۶ آزمون و ۱۶۱ زیرآزمون بدون شکست یا پرش گذشتند. هشدار سازگاری AnyIO با pytest 10 برقرار است. گام بعد، بازبینی فنی و تمرین مشاهده‌شده با فروشنده و مالک است. پذیرش L4 همچنان HOLD است.

## ۲۹ دسامبر ۲۰۲۶ | بازبینی و یکپارچه‌سازی [درخواست ۲۱۷](https://github.com/rosaalibaba20-creator/baios-core/pull/217)

اصلاحات بازیابی با [نسخهٔ شامل درخواست ۲۱۸](https://github.com/rosaalibaba20-creator/baios-core/commit/b0bd7f48e4add788aabe5ec1381853f8513bcb05) تطبیق یافتند. سوابق هر دو درخواست و آزمون پیوستهٔ همدان حفظ شدند. دو بازبینی فنی، کنترل مسیر فایل، جلوگیری از بازنویسی و بررسی ساختار لازم برای حذف مشخصات عضو را بهبود دادند.

- در بازبینی استانداردها، مسیر نسبی با `CDPATH` می‌توانست فایل کنترل چندسطری بسازد. مسیر شامل پیوند و `..` هم می‌توانست چک‌سام فایل دیگری را تأیید کند. اکنون خواندن چک‌سام از همان فایل باز با موقعیت خواندن مستقل انجام می‌شود و نام دقیق فایل حفظ می‌شود.
- در تطبیق با الزامات، برخورد نام در حین تولید پشتیبان و کمبود ستون‌های رضایت و حذف بازتولید شدند. انتشار با پیوند سخت فایل موجود را جایگزین نمی‌کند. بررسی سخت‌گیرانه، امکان تهی‌کردن هر دو فیلد نام و موبایل را هم کنترل می‌کند. آزمون PostgreSQL قبل از تکرار درخواست، داده‌های ذخیره‌شدهٔ هر دو فروشگاه را مستقیم بررسی می‌کند.
- در PostgreSQL 16.2 محلی با واسط Compose، ۶۳۱ ردیف در ۱۸ جدول بازگشتند. هنگام چرخش، نسخهٔ انتخابی ۱۰۰ و نسخهٔ جدید ۱۰۱ فعالیت داشت. چهار ساختار ناسازگار شامل قید اجباری موبایل یا نبود هر یک از ستون‌های `first_name`، `policy_version` و `completed_by` رد شدند. [راهنمای تمرین](BACKUP_RESTORE_DRILL_FA.md) پیش‌نیازهای فایل‌سیستم را توضیح می‌دهد.

در آزمون محلی نسخهٔ ترکیبی ۵۷۱ آزمون بدون پایگاه، ۲۸۹ آزمون PostgreSQL و ۲ آزمون Chromium موفق شدند. جمع بدون تکرار ۸۶۲ آزمون و ۱۶۱ زیرآزمون، بدون شکست یا پرش است. هشدار سازگاری AnyIO با pytest 10 در محیط محلی باقی است.

برای پذیرش L4 رأی مستقل انسانی، تأیید فروشگاه، بررسی حقوقی و تمرین روی میزبان مجاز همچنان لازم‌اند. ورود دادهٔ واقعی **NO-GO** است.

## ۲۹ دسامبر ۲۰۲۶ — BAIOS-MVP-L4-ACCEPTANCE-001

نامزد فنی `497a235f13560f18a456963277d82a058552bc47` از main روی `586ee2ca85553623d17db0be5e7b37e9fa21200b`. رفع باقی‌ماندن نام مشتری، تکرار اثر مصنوعی پس از شکست جزئی، اصلاح نوع‌ها و افزودن آزمون پیوستهٔ همدان. اجرای محلی pytest روی PostgreSQL 16.2 ایزوله ۸۴۲ موفق (۵۵۴ Memory و ۲۸۸ PostgreSQL)، ۱۴۵ زیرآزمون، صفر شکست و صفر ردشده داشت. دو آزمون Chromium موفق شدند. اجرای مجزای staging شامل ۱۹ unittest و ۸ pytest موفق است و به جمع یکتا افزوده نشده است. وضعیت پذیرش HOLD و تصمیم NO-GO است. گام بعدی بررسی CI و موارد باز در L4_GO_NO_GO_FA.md است.

## سوابق پیشین

## ۲۸ دسامبر ۲۰۲۶ | هم‌زمانی پشتیبان‌گیری و بازیابی در [درخواست ۲۱۷](https://github.com/rosaalibaba20-creator/baios-core/pull/217)

بازبینی مجری روی [نسخهٔ پیشین](https://github.com/rosaalibaba20-creator/baios-core/commit/f8c536847bf4772a01d7100fc1d1abb8c77685b4) دو ایراد را نشان داد. قرارداد API، ساختار پایگاه و قالب پشتیبان تغییر نکردند. زمان گزارش‌شده در خروجی متنی اکنون سه رقم اعشار دارد.

- [آزمون هم‌زمانی](../deploy/staging/test_backup_restore_scripts.py) با نگهداری یک نسخه، پس از کنترل چک‌سام و پیش از اجرای `pg_restore` پشتیبان دیگری ساخت. پیش از اصلاح، حذف نام فایل اول موجب توقف بازیابی شد. اکنون اسکریپت همان فایل را باز نگه می‌دارد و اگر در پایان کنترل، مسیر به فایل دیگری اشاره کند، پیش از تماس با Compose متوقف می‌شود.
- [آزمون زمان بازیابی](../deploy/staging/test_restore_drill_tables.py) ساعت سیستم را ثابت نگه داشت و ۱٫۱ ثانیه تأخیر ایجاد کرد. پیش از اصلاح، تمرین با سقف یک ثانیه موفق گزارش شد. اکنون مدت با ساعت یکنواخت سنجیده می‌شود و این آزمون عبور از حد را تشخیص می‌دهد. سن نسخه همچنان براساس UTC در شروع تمرین برآورد می‌شود.

در تمرین محلی PostgreSQL 16.2 با همان واسط محلی Compose و دو فروشگاه مصنوعی، پاک‌سازی فایل اول و چک‌سام آن در فاصلهٔ تأیید تا بازیابی انجام شد. محتوای پایگاه بازیابی‌شده با تمام ۶۳۱ ردیف در ۱۸ جدول نسخهٔ اولیه برابر بود. بازیابی پشتیبان دوم در پایگاهی جدا هم با تمام محتوای مبدأ پس از مراجعهٔ جدید تطبیق داشت. اولی ۱۰۰ فعالیت و دومی ۱۰۱ فعالیت داشت. در تمرینی جدا، نسخهٔ بدون ستون `completed_by` دوباره رد شد.

اجرای محلی `python -m pytest -q` شامل ۸۵۳ آزمون اصلی بود. اجرای مستقل با `-m 'not postgres'` تعداد ۵۶۵ آزمون را تأیید کرد و ۲۸۸ آزمون PostgreSQL از آن کنار گذاشته شد. ۲۶ آزمون unittest و ۱۳ آزمون pytest محیط staging تکرار همین مجموعه‌اند. با ۲ آزمون Chromium، جمع بدون تکرار ۸۵۵ آزمون اصلی و ۱۵۱ زیرآزمون، صفر شکست و صفر پرش است. هشدار سازگاری AnyIO با pytest 10 در محیط محلی باقی است.

[CI قبلی](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/52309049929) روی `f8c5368` موفق بود. شواهد جدید محلی‌اند. نتیجهٔ CI این اصلاح را با شناسهٔ دقیق نسخه در کاربرگ پذیرش ثبت کنید. رأی مستقل و تمرین Docker Compose روی میزبان مجاز همچنان لازم‌اند.

## ۲۸ دسامبر ۲۰۲۶ | شواهد بازیابی Database در شاخهٔ مستقل

مبنای کار [`586ee2c`](https://github.com/rosaalibaba20-creator/baios-core/commit/586ee2ca85553623d17db0be5e7b37e9fa21200b) است. تغییرات در `dev/l4-recovery-evidence-20261228` به ابزار تمرین، آزمون و مستندات محدودند. API، داده‌های جاری و نسخهٔ مهاجرت تغییری ندارند.

- در نسخهٔ پایه، تاریخ آینده با سن صفر پذیرفته می‌شد، چک‌سامِ فایل دیگری می‌توانست معتبر گزارش شود و با سقف یک نسخه، وجود فایل آینده می‌توانست باعث حذف پشتیبان تازه شود. آزمون‌های بازتولید در [بازیابی](../deploy/staging/test_restore_drill_tables.py) و [پشتیبان‌گیری](../deploy/staging/test_backup_restore_scripts.py) ثبت شدند.
- ساخت پشتیبان و پاک‌سازی قبلی‌ها در یک پوشه قفل می‌شود. در برخورد نام، شکست تولید چک‌سام یا حد نگهداری صفر، نسخه‌های معتبر قبلی حفظ می‌شوند. در بازیابی، گزینهٔ اختیاری `--enforce-rpo` سن فایل را در آغاز تمرین کنترل می‌کند. کنترل سخت‌گیرانهٔ باشگاه، وجود ستون‌های رضایت و حذف را نیز بررسی می‌کند.
- در [آزمون بازیابی دو فروشگاه](../tests/tests/test_postgres_restore.py) شمارهٔ ساختگی و شناسهٔ عملیات یکسان بود. پس از بازیابی، تکرار حذف تکمیل‌شده زمان تکمیل را عوض نکرد، ثبت‌نام تازه به سابقهٔ قبلی متصل نشد و در فروشگاه دوم، درخواست معلق و سابقهٔ خرید حفظ شدند.

### نتیجهٔ آزمون نهایی محلی

- `python -m pytest -q` با PostgreSQL 16.2 ایزوله، ۸۵۱ آزمون اصلی شامل ۲۸۸ آزمون PostgreSQL و ۱۵۱ زیرآزمون جداگانه را با موفقیت اجرا کرد.
- اجرای جداگانهٔ `python -m pytest -q -m 'not postgres'` هم ۵۶۳ آزمون اصلی و ۱۵۱ زیرآزمون را تأیید کرد. ۲۵ آزمون unittest و ۱۲ آزمون pytest بستهٔ staging نیز جداگانه تکرار شدند و در جمع دوباره شمرده نشدند.
- `python -m pytest -q tests/browser/customer_club_browser.py` با Chromium 158 دو آزمون موفق دیگر داشت. در مجموع ۸۵۳ آزمون اصلی و ۱۵۱ زیرآزمون با صفر شکست و صفر پرش ثبت شد. هشدار سازگاری افزونهٔ AnyIO با pytest 10 باقی است. این نتایج مربوط به محیط محلی‌اند. [اجرای سبز قبلی](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51407847527) فقط برای نسخهٔ پایه است.

### تمرین محلی با PostgreSQL 16.2

در دو فروشگاه آزمایشی، ۱۰۰ عضو، ۱۰۰ خرید و ۱۰ درخواست حذف ثبت شد. در فروشگاه اول ۵ درخواست تکمیل شد و در دومی ۵ درخواست معلق ماند. اسکریپت‌های همین شاخه با `pg_dump`، `pg_restore` و `psql` واقعی اجرا شدند. در این محیط، یک واسط محلی فرمان‌های Compose را به ابزارهای نصب‌شدهٔ PostgreSQL هدایت کرد. Docker و میزبان هدف در این تمرین ارزیابی نشدند.

در اجرای نهایی، پشتیبان‌گیری ۰٫۲۴۳ ثانیه و بازیابی تا تأیید آمادگی ساختار پایگاه ۰٫۴۲۱ ثانیه طول کشید. مقایسهٔ محتوای مرتب‌شدهٔ همهٔ جدول‌های عمومی، برابری ۶۳۱ ردیف در ۱۸ جدول را نسبت به لحظهٔ پشتیبان‌گیری نشان داد. یک مراجعهٔ اضافی پس از پشتیبان‌گیری فقط در مبدأ ماند. فاصلهٔ زمان رخداد فرضی تا آخرین فعالیت بازیابی‌شده ۰٫۳۵۰ ثانیه بود. بازیابی دوم با نبود ستون `completed_by` در نسخهٔ قدیمی آزمایشی، خطا داد و موفق گزارش نشد.

این زمان‌ها یک نمونهٔ کوچک آزمایشگاهی‌اند. حد پیش‌فرض ۲۴ ساعت مطابق سند ۲۳ دسامبر حفظ شد و تمرین با حد سخت‌گیرانه‌تر ۳۶۰۰ ثانیه انجام گرفت. برآورد سن فایل، تضمین سقف افت داده یا زمان بازگشت کامل سرویس را فراهم نمی‌کند. [راهنمای اجرای مجدد](BACKUP_RESTORE_DRILL_FA.md) و بررسی روی میزبان مجاز برای پذیرش لازم‌اند.

## ۲۳ دسامبر ۲۰۲۶ (ادامه)، ادغام PR #210 تا #214 روی `4f99016`

- **PR #210 (`7d49508`)** — هم‌سان‌سازی محافظ پاسخ قدیمی `ownerViewVersion` / `resetOwnerView()` و متن `owner_permission_required` در `src/presentation/tenant_club_assets/club.js` همراه با آزمون رگرسیون پاسخ تأخیردار در `tests/browser/tenant_club.cjs`.
- **PR #211 (`a5481de`)** — هم‌ترازسازی اسناد L4، ماتریس و نقطهٔ بازیابی با `fe18acf` (ادغام‌های `#208`، `#209` و `#103` تا `#106` / `#126`).
- **PR #212 (`8d0c357`، [CI روی `main`: `51397987313`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51397987313))** — ارتقای پین‌شدهٔ `actions/upload-artifact` به `v7.0.2` (`node24`) و حذف کامل هشدار deprecation نسخهٔ Node.js 20.
- **PR #213 (`dd3b42c`، [CI روی `main`: `51398473262`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51398473262))** — افزودن `allow_abbrev=False` و رد UUID صفر پیش از اتصال به DB در `audit_retention_cli.py` و `club_retention_cli.py`.
- **PR #214 (`4f99016`، [CI سرشاخه: `51398267546`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51398267546): `553` Memory + `145` subtest + `19` staging `unittest` + `8` staging `pytest` + `287` PostgreSQL 16 + `2` Chromium = **869 موفق، 0 شکست، 0 skip، 0 annotation**)** — افزودن `allow_abbrev=False` و رد UUID صفر پیش از اتصال به DB در `mission_runner_cli.py` و `postgres_cli.py`.
- هیچ دادهٔ واقعی، مدل زنده یا هزینهٔ تازه استفاده نشده و وضعیت رسمی L4 برای دادهٔ واقعی همچنان **HOLD / NO-GO** است. درصد تازه اعلام نمی‌شود.

## ۲۳ دسامبر ۲۰۲۶ (ادامه)، ادغام PR #208، #209 و #103 تا #106 / #126 روی `fe18acf`

- **PR #208 (`ba49213`)** — هم‌ترازسازی اسناد L4 و `.agents/factory/RECOVERY_CHECKPOINT.md` با ادغام‌های #205 تا #207.
- **PR #209 (`1af56e5`)** — تجمیع ۸ فایل تست رگرسیون مرزی شمارهٔ موبایل از پیش‌نویس‌های منسوخ #108 تا #124 (بدون حذف شاخه‌ها؛ هر ۸ پیش‌نویس با یادداشت جانشینی بسته شدند).
- **PR #103 (`3c03539`)** — بازسازی تمرین بازیابی A1 با فرمان مستقل `process-outbox`، حفظ `delivered_ids` و ردیابی رد ۴۰۳ فروشنده (`seller_denials`).
- **PR #104 (`68b70ba`)** — بازسازی آزمون مرورگر A1، بازپخش idempotent مراجعه پس از قطع پاسخ (`route.abort()`)، محافظ `ownerViewVersion` در `src/presentation/customer_club_assets/club.js` و بذر D01-سازگار روز `2025-01-13`.
- **PR #105 (`386520a`)** — الزامی‌کردن گزینه‌های صریح CLI خط مبنای بیمه (`allow_abbrev=False`).
- **PR #126 (`8291e3d`)** — افزودن تابع کمکی مستقل `summarize_counts` در `src/domains/customer_club/report_summary.py`.
- **PR #106 (`fe18acf`، [CI `BAIOS tests` روی `main`: `51344366299`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51344366299) با `548` Memory + `145` subtest + `19` staging `unittest` + `8` staging `pytest` + `287` PostgreSQL 16 + `2` Chromium = **864 موفق، 0 شکست، 0 skip** و [CI `BAIOS agent candidate staging`: `51365674424`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51365674424) با `66` موفق)** — مقایسهٔ بازه‌های باشگاه مشتریان از یک snapshot واحد با حفظ قاعدهٔ D01.
- هم‌سان‌سازی `src/presentation/tenant_club_assets/club.js` با محافظ `ownerViewVersion` در PR `#210` در جریان است. هیچ دادهٔ واقعی، مدل زنده یا هزینهٔ تازه استفاده نشده و وضعیت رسمی L4 برای دادهٔ واقعی همچنان **HOLD / NO-GO** است. درصد تازه اعلام نمی‌شود.

## ۲۳ دسامبر ۲۰۲۶ (بستن چرخهٔ فنی)، ادغام PR #205 تا #207

- **PR #205 (`8a6a4ed`، [CI روی main: `51283391481`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51283391481))** — رد UUID صفر `tenant_id` و `actor` در `OutcomeStore.__init__` (`src/infrastructure/outcome_store.py`) و آزمون واحد در `tests/tests/test_in05_scope_validation.py`.
- **PR #206 (`347317d`، [CI روی main: `51284881583`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51284881583))** — هم‌ترازسازی اسناد L4 و `.agents/factory/RECOVERY_CHECKPOINT.md` با ادغام‌های #199 تا #204.
- **PR #207 (`bc6068e`، CI سرشاخه [`51283668325`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51283668325): `535` Memory + `19` staging `unittest` + `8` staging `pytest` + `285` PostgreSQL 16 + `2` Chromium، صفر شکست و صفر skip)** — رد UUID صفر `tenant_id` در `OutcomeProjection.__init__` (`src/infrastructure/outcome_projection.py`).
- تمام PRهای فنی این چرخه (`#187` تا `#207`) ادغام شده‌اند؛ هیچ دادهٔ واقعی، مدل زنده یا هزینهٔ تازه استفاده نشده و وضعیت رسمی L4 برای دادهٔ واقعی همچنان **HOLD / NO-GO** است. درصد تازه اعلام نمی‌شود.

## ۲۳ دسامبر ۲۰۲۶ (ادامه)، ادغام سخت‌سازی‌های Contract، Outbox، Audit CLI و Readiness (PR #199 تا #204)

- **PR #199 (`e1b1540`)** — افزودن `--scope {access,tenant,all}` و `--tenant-id` با rollback اتمیک در `src/bootstrap/audit_retention_cli.py`.
- **PR #200 (`1fe0c86`)** — هم‌ترازسازی اسناد L4، `BACKUP_RESTORE_DRILL_FA.md` و `.agents/factory/RECOVERY_CHECKPOINT.md` با ادغام‌های #192 تا #198.
- **PR #201 (`4a77e35`، [CI روی main: `51281224978`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51281224978))** — رد `customer` خالی یا غیررشته‌ای در `Contract.__init__`، حفظ `from_storage` و به‌روزرسانی بذر رکورد قدیمی در `tests/tests/test_http_api.py`.
- **PR #202 (`ea69e81`، [CI روی main: `51280223302`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51280223302))** — محدودسازی `PostgresOutboxRepository.trace_request` (`limit` پیش‌فرض `100`، حداکثر `1000`) و اعتبارسنجی `limit` در `get_pending_ids`.
- **PR #203 (`2b38a44`، [CI روی main: `51280312488`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51280312488))** — بررسی ستون `baios_tenant_audit.recorded_at` (`timestamptz`) در `tenant_club_schema_is_ready`.
- **PR #204 (`abeca12`، CI سرشاخه [`51280581327`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51280581327): `526` Memory + `19` staging `unittest` + `8` staging `pytest` + `285` PostgreSQL 16 + `2` Chromium، صفر شکست و صفر skip)** — محدودسازی `_ScopedJourneyOutbox.trace_request` (`limit` پیش‌فرض `100`، حداکثر `1000`).
- وضعیت رسمی L4 برای دادهٔ واقعی همچنان **HOLD / NO-GO** است؛ هیچ دادهٔ واقعی، مدل زنده یا هزینهٔ تازه استفاده نشده و درصد تازه اعلام نمی‌شود.

## ۲۳ دسامبر ۲۰۲۶، ادغام ابزارهای اجرای سیاست‌های نگهداری، حذف، ممیزی و بازیابی (PR #192 تا #198)

- **PR #192 (`a5f0f03`)** — هم‌ترازسازی اسناد L4، `BACKUP_RESTORE_DRILL_FA.md` و کامنت `SMALL_COUNT_THRESHOLD = 5` با مصوبات رسمی `docs/L4_HUMAN_ACTIONS_FA.md`.
- **PR #193 (`5b69809`)** — اجرای ناشناس‌سازی درخواست حذف عضو با پیش‌فرض dry-run (`execute_deletion`)، خلاصهٔ بدون داده شخصی (`retention_summary`)، ارتقای اسکیما و `src/bootstrap/club_retention_cli.py`.
- **PR #194 (`c113228`)** — پاک‌سازی سقف سنی ۳۰روزه (`BAIOS_BACKUP_MAX_AGE_DAYS`) در `deploy/staging/backup.sh` همراه با آزمون‌های چرخش و خطای ورودی.
- **PR #195 (`f0996b3`)** — پاک‌سازی ۱۲ماههٔ `baios_access_audit` با پیش‌فرض dry-run و `src/bootstrap/audit_retention_cli.py`.
- **PR #196 (`1977855`)** — بررسی ۷ جدول scoped باشگاه و مستأجر، پرچم‌های `--require-checksum`/`--require-tenant-club`/`--enforce-rto` و گزارش RTO/RPO در `deploy/staging/restore_drill.sh` همراه با `test_restore_drill_tables.py`.
- **PR #197 (`cf89c2a`، [CI روی main: `51276529157`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51276529157))** — ستون `recorded_at` روی `baios_tenant_audit`، تابع idempotent `upgrade_tenant_schema` در `deploy/staging/start.py` و `purge_expired_tenant_audit` با پیش‌فرض dry-run.
- **PR #198 (`05a2925`، سرشاخه [CI `51206257655`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51206257655): `485` Memory + `14` staging `unittest` + `6` staging `pytest` + `282` PostgreSQL 16 + `2` Chromium، صفر شکست و صفر skip)** — متد `anonymize_inactive_members` و دستور `anonymize-inactive` در `club_retention_cli.py` (پیش‌فرض dry-run، rollback اتمیک، حفظ آمار فعالیت و جداسازی مستأجرها).
- وضعیت رسمی L4 برای دادهٔ واقعی همچنان **HOLD / NO-GO** است؛ هیچ دادهٔ واقعی، مدل زنده یا هزینهٔ تازه استفاده نشده و درصد تازه اعلام نمی‌شود.

## ۲۲ دسامبر ۲۰۲۶ (ادامهٔ چهارم)، هم‌ترازسازی اسناد و کامنت کد با مصوبات رسمی مالک

- PR #190 (`4059f38`، افزودن `docs/L4_HUMAN_ACTIONS_FA.md`) و PR #191 (`2e28c78`، [CI `51201910109`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51201910109): `472` Memory + `14` staging `unittest` + `6` staging `pytest` + `280` PostgreSQL 16 + `2` Chromium موفق، صفر شکست و صفر skip) در `main` ادغام شدند.
- کامنت `SMALL_COUNT_THRESHOLD = 5` در `src/application/use_cases/recommend_club_follow_up.py` از «پیش‌فرض مهندسی موقت» به سیاست رسمی تأییدشدهٔ مالک (`docs/L4_HUMAN_ACTIONS_FA.md`) به‌روز شد (بدون تغییر رفتار اجرایی).
- اسناد `BACKUP_RESTORE_DRILL_FA.md` (اهداف RTO ≤ ۴ ساعت / RPO ≤ ۲۴ ساعت)، `L4_INDEPENDENT_REVIEW_FA.md`، `L4_ACCEPTANCE_REPORT_FA.md`، `L4_GO_NO_GO_FA.md`، `L4_ACCEPTANCE_EVIDENCE_MATRIX.csv` و `.agents/factory/RECOVERY_CHECKPOINT.md` هم‌تراز شدند. وضعیت رسمی L4 برای دادهٔ واقعی همچنان **HOLD / NO-GO** است و درصد تازه اعلام نمی‌شود.

## ۲۲ دسامبر ۲۰۲۶ (ادامهٔ سوم)، اتصال تست‌های staging به CI و هم‌ترازسازی نقطهٔ بازیابی

- PR #189 در `main` (`73af43b`، [CI `51200457232`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51200457232): `472` Memory + `280` PostgreSQL 16 + `2` Chromium موفق، صفر شکست و صفر skip) ادغام شد.
- در `.github/workflows/tests.yml` گام اجرای آزمون‌های موجود `deploy/staging/` (`unittest discover -s deploy/staging -p 'test_*.py'` با ۱۴ تست و `pytest -q deploy/staging/test_backup_restore_scripts.py` با ۶ تست) به جاب `memory` افزوده شد تا ابزارهای `backup.sh`، `restore_drill.sh`، `init_env.py` و `rehearsal_recorder.py` در هر PR و push به‌صورت خودکار آزموده شوند (محلی: هر ۲۰ تست سبز در زیر ۰٫۳ ثانیه).
- `.agents/factory/RECOVERY_CHECKPOINT.md` (که روی `1f697a96` قدیمی مانده بود) و اسناد L4 با شاهد `73af43b` به‌روز شدند. وضعیت L4 همچنان HOLD/NO-GO است و درصد تازه اعلام نمی‌شود.

## ۲۲ دسامبر ۲۰۲۶ (ادامهٔ دوم)، تکمیل بررسی راه‌اندازی و پروب staging

- PR #188 در `main` (`4d0546f`، [CI `51198607676`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51198607676): `470` Memory + `280` PostgreSQL 16 + `2` Chromium موفق، صفر شکست و صفر skip) ادغام شد.
- در `deploy/staging/start.py` بررسی کامل‌بودن جداول scoped پس از ارتقا فقط ۶ جدول را می‌سنجید و جدول `baios_tenant_club_deletion_requests` (افزوده‌شده در PR #186) جا افتاده بود؛ این بررسی اکنون هر ۷ جدول را پس از `upgrade_tenant_club_schema` تأیید می‌کند.
- در `deploy/staging/probe.py` بررسی فقط‌خواندنی مسیر پیشنهاد A1 مالک (هدرهای `X-AI-Source: rule_based` و `X-AI-Fallback-Reason: live_model_disabled`) و رد ۴۰۳ فروشنده روی پیشنهاد افزوده شد.
- تست رگرسیون `tests/tests/test_staging_schema_check.py` برای اجرا در Memory CI بدون نیاز به PostgreSQL اضافه شد؛ `py_compile` و ۱۴/۱۴ تست واحد `deploy/staging` محلی سبز شدند. محدودیت محلی: `psycopg` و `httpx2` نصب نیستند و CI کامل روی رأس دقیق PR تأیید می‌شود. L4 همچنان HOLD/NO-GO است.

## ۲۲ دسامبر ۲۰۲۶ (ادامه)، سخت‌سازی دفاعی P2: پالایش URI دیتابیس و محافظت رابط

- PR #187 در `main` (`a75b811`، [CI `51197091897`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51197091897): `469` Memory + `280` PostgreSQL 16 + `2` Chromium موفق، صفر شکست و صفر skip) ادغام شد.
- در `src/core/ai_gateway/sanitizer.py` الگوی `(?i)\bpostgres(?:ql)?://\S+` هم‌راستا با `validate_safe_text` در موتور مأموریت‌ها افزوده شد تا URIهای حاوی رمز عبور یا نشانی داخلی پیش از هر آداپتور مدل پالوده شوند. تست رگرسیون `test_sanitizer_redacts_database_uris` در `tests/tests/test_ai_gateway.py` افزوده شد و در اجرای محلی پایتون (بخش stdlib) نیز تأیید شد.
- در هر دو رابط باشگاه (`src/presentation/tenant_club_assets/club.js` و `src/presentation/customer_club_assets/club.js`) دسترسی به `recommendations[result.reason]` با `Object.hasOwn` محافظت شد تا دلیل ناشناخته هرگز متن `undefined` نمایش ندهد (`node --check` سبز).
- محدودیت محلی: `psycopg` و `httpx2` روی ماشین محلی نصب نیستند؛ اجرای کامل Memory، PostgreSQL 16 و Chromium روی رأس دقیق PR در GitHub Actions تأیید می‌شود. L4 همچنان HOLD/NO-GO است و درصد تازه اعلام نمی‌شود.

## ۲۲ دسامبر ۲۰۲۶، دکمهٔ درخواست حذف و گسترش تمرین مرورگر scoped باشگاه

- در رابط scoped باشگاه (`/tenant-club`)، دکمهٔ «ثبت درخواست حذف» کنار «لغو رضایت» با همان مجوز موجود `consent.withdraw` و شناسهٔ تکرارناپذیر `deletionOperation` افزوده شد (`src/presentation/tenant_club_assets/index.html` و `club.js`). هیچ داده یا رضایتی با این اقدام تغییر نمی‌کند، پیام فارسی صریح وضعیت `pending_owner_policy` را نشان می‌دهد و پنل عضو و تاریخچه همچنان قابل مشاهده باقی می‌مانند. هیچ مسیر خواندنی یا grant جدیدی برای مالک/اپراتور تعریف نشد تا سیاست نگهداری/حذف تصمیم مالک بماند.
- تمرین مرورگر scoped (`tests/browser/tenant_club.cjs` و `tests/browser/customer_club_browser.py`) گسترش یافت تا این موارد را در یک جریان پیوسته روی PostgreSQL ایزوله و Chromium بیازماید: D01 عضو تازهٔ هم‌روز (`1, 1, 1, 0`) و عضو دارای فعالیت روز پیشین تهران (`1, 1, 2, 1`)، پیشنهاد فقط‌خواندنی مالک با هدرهای `X-AI-Source: rule_based` و `X-AI-Fallback-Reason: live_model_disabled`، رد ۴۰۳ فروشنده روی پیشنهاد و مالک روی جست‌وجو، ثبت درخواست حذف (`202 pending_owner_policy`) با باقی‌ماندن ردیف عضو و ۲ فعالیت در دیتابیس، D02 لغو رضایت و ۴۰۴ مستقیم روی تاریخچه، جداسازی دو مستأجر، ثبات گزارش و پیشنهاد پس از راه‌اندازی دوبارهٔ API ‏(HMD-16) و صفر ماندن ردیف‌های `baios_budget_ledger`.
- محدودیت محیط محلی: `node --check`، `py_compile` و ۱۴ تست واحد `deploy/staging` محلی سبز بودند؛ بسته‌های `psycopg` و `httpx2` روی این ماشین نصب نبودند، بنابراین اجرای کامل Memory، PostgreSQL 16 و Chromium روی رأس دقیق PR در GitHub Actions تأیید می‌شود. اسناد L4 با شاهد `dffb46e` (PR #186، اجرای `51028142131`) به‌روز شدند؛ وضعیت L4 همچنان HOLD/NO-GO است و درصد تازه اعلام نمی‌شود.

## ۲۱ دسامبر ۲۰۲۶، ثبت درخواست حذف عضو باشگاه (بدون اجرای حذف)

- مسیر تازهٔ scoped `POST /v1/sandbox/tenant-club/members/{member_id}/deletion-request` با همان مجوز موجود نویسنده (`consent.withdraw`؛ مجوز تازه‌ای ساخته نشد و مرز خواننده/مالک تغییر نکرد) درخواست حذف را در جدول تازهٔ `baios_tenant_club_deletion_requests` به‌صورت مستأجر-محدود و تکرارناپذیر با وضعیت `pending_owner_policy` ثبت می‌کند و پاسخ ۲۰۲ می‌دهد؛ پیش یا پس از لغو رضایت قابل ثبت است و در ممیزی مستأجر (`member.deletion_request`) و اپراتور (`tenant_club_deletion_request` با پیامد HTTP) دیده می‌شود.
- ثبت درخواست هیچ داده‌ای را حذف یا ناشناس نمی‌کند و رضایت را تغییر نمی‌دهد؛ عضو، تاریخچه و شمارنده‌ها سر جایشان می‌مانند. سیاست نگهداری، حذف سخت یا ناشناس‌سازی، سرنوشت ممیزی/Outbox و اجرای درخواست همچنان تصمیم مالک‌اند و پیش از دادهٔ واقعی پایلوت باید تعیین شوند؛ این گام فقط خلأ «رسیدگی به درخواست حذف» را به ثبت قابل‌راستی‌آزمایی می‌رساند، نه اجرای آن را.
- آمادگی اسکیمای scoped جدول تازه را هم می‌سنجد و ارتقای اسکیمای قدیمی (`upgrade_tenant_club_schema`، نام قبلی همچنان کار می‌کند) آن را بدون دست‌کاری داده اضافه می‌کند. تست رگرسیون تازه با دادهٔ مصنوعی: ثبت و بازپخش تکرارناپذیر، تعارض شناسهٔ عملیات (از جمله بازاستفادهٔ شناسهٔ ثبت‌نام/لغو رضایت برای درخواست حذف)، عضو ناشناخته/مستأجر دیگر ۴۰۴، خواننده/مالک ۴۰۳، باقی‌ماندن عضو و تاریخچه پس از ثبت، ثبت پس از لغو، ممیزی‌ها و ارتقای اسکیما. اسناد شواهد با شاهد ادغام PR #185 به‌روز شدند. L4 همچنان HOLD/NO-GO است؛ درصد تازه اعلام نمی‌شود.

## ۲۱ دسامبر ۲۰۲۶، سرکوب آمار کم‌تعداد در مرز دروازهٔ مدل

- `recommend_club_follow_up_via_gateway`: شمارش دقیق ۱ تا ۴ عضو برگشتی دیگر وارد زمینهٔ دروازهٔ مدل نمی‌شود و با نشانگر `suppressed_small_count` جایگزین می‌شود؛ صفر و شمارش ۵ به بالا دقیق می‌مانند. دلیل کیفی همچنان از شمارش دقیق در داخل محاسبه می‌شود و شمارش کوچک دقیق را آشکار نمی‌کند. سطوح مالک (گزارش باشگاه، API/رابط پیشنهاد، checkpoint مأموریت `CLUB-FOLLOW-UP`) شمارش دقیق دادهٔ خود مالک را نگه می‌دارند.
- آستانهٔ ۵ پیش‌فرض مهندسی موقت است؛ پیش از دادهٔ واقعی پایلوت به تأیید مالک نیاز دارد و این گام ارزیابی قابلیت انتساب آمار کم‌تعداد را در مرز خارجی می‌بندد، نه سیاست نهایی حریم خصوصی را.
- تست رگرسیون تازه با دادهٔ مصنوعی: مرزهای ۰/۱/۴/۵، رد ورودی نامعتبر، سرکوب در زمینهٔ دروازه و دقیق‌ماندن پیشنهاد مالک. اسناد شواهد L4 و وضعیت نقشه راه با شاهدهای ادغام PR #183 و #184 به‌روز شدند. L4 همچنان HOLD/NO-GO است؛ درصد تازه اعلام نمی‌شود.

## ۲۱ دسامبر ۲۰۲۶، ثبت‌کنندهٔ شواهد تمرین HMD و نخستین مأموریت فقط‌خواندنی باشگاه

- `deploy/staging/rehearsal_recorder.py`: ثبت جلسهٔ تمرین پیوستهٔ ۱۸مرحله‌ای (HMD-01 تا HMD-18) با نتیجهٔ واردشده توسط انسان، شناسهٔ شاهد اجباری برای pass، تأیید جداگانهٔ فروشنده و مالک و گزارش فارسی/JSON؛ ابزار تمرین را اجرا نمی‌کند و هرگز حکم PASS صادر نمی‌کند (`verdict: not_issued`). ۱۱ تست unittest کنارش.
- نخستین نوع مأموریت تولیدی در رجیستری اجراکننده ثبت شد: `CLUB-FOLLOW-UP-YYYYMMDD-YYYYMMDD` (پسوند اجرای دوبارهٔ اختیاری). هندلر پیشنهاد قطعی موجود را روی شمارش تجمیعی باشگاه scoped همان مستأجر اجرا می‌کند؛ گاردها پیش از خواندن داده: تطابق مستأجر، A1، ریسک LOW و تأیید انسانی مستقل؛ مأموریت auto-approved/زمان‌بندی‌شده اجرا نمی‌شود. بدون فراخوانی AI، بدون ارسال پیام و بدون نوشتن روی دادهٔ مشتری؛ خروجی فقط checkpoint تجمیعی با `owner-action-required`. تست رگرسیون با دادهٔ مصنوعی و به‌روزرسانی تست exact-list رجیستری.
- محدودیت‌ها صریح می‌مانند: باشگاه scoped هنوز sandbox است، خروجی ساخت‌یافته ذخیره نمی‌شود، گزارش تجمیعی فعالیت تاریخی اعضای لغوکرده را می‌شمارد (تصمیم حریم خصوصی پیش از دادهٔ واقعی)، و L4 همچنان HOLD/NO-GO است؛ این گام جای پایلوت واقعی را نمی‌گیرد.

## ۲۱ دسامبر ۲۰۲۶، رابط scoped باشگاه مشتریان و به‌روزرسانی اسناد شواهد L4

- نقطهٔ پایانی تاریخچهٔ فعالیت scoped افزوده شد با همان مجوز خواندن موجود (`member.lookup`؛ فروشنده/خواننده مجاز، مالک مانند جست‌وجو ۴۰۳ — دسترسی مالک به تاریخچه تصمیم مالک ماند و grant تازه‌ای ساخته نشد)؛ پس از لغو رضایت تاریخچه ۴۰۴ پنهان می‌دهد (D02) و هر دو ممیزی مستأجر و اپراتور ثبت می‌شوند.
- صفحهٔ مرورگر scoped (`/tenant-club`) هم‌سبک رابط موجود: عضویت با رضایت، ثبت فعالیت، جست‌وجو، تاریخچهٔ ۲۵تایی، گزارش مالک، پیام روشن رد دسترسی و پنهان‌شدن پنل عضو پس از لغو. تمرین مرورگر scoped در CI موجود اجرا می‌شود.
- اسناد شواهد L4 (ماتریس ۵۴ردیفی، گزارش پذیرش، رأی GO/NO-GO، وضعیت نقشهٔ راه، بازبینی مستقل، تمرین) با شاهد ادغام‌های #179 تا #182 به‌روز شدند؛ وضعیت هیچ ردیفی تغییر نکرد و L4 همچنان HOLD/NO-GO است. موارد انسانی باز: بازبینی مستقل، پذیرش انسانی، تمرین پیوستهٔ ۱۸مرحله‌ای، سیاست نگهداری/حذف، آمار کم‌تعداد، RTO/RPO عددی و تمرین واقعی بازیابی.

## ۲۱ دسامبر ۲۰۲۶، سه خلأ L4: پیامد HTTP scoped، هم‌بستگی رزرو بودجه، پشتیبان و تمرین بازیابی

- پیامد نهایی HTTP مسیرهای scoped باشگاه مشتریان در ممیزی اپراتور ثبت می‌شود (ردیف API-4 ماتریس شواهد): تصمیم مجاز/ممنوع و کد پیامد واقعی روی همان شناسهٔ درخواست؛ شکست ثبت ممیزی بسته‌درخطا است و پیش از نوشتن مستأجری رخ می‌دهد. آزمون رگرسیون PostgreSQL با دادهٔ مصنوعی افزوده شد.
- شناسهٔ اجرای مشترک برای کل تیک اجراکنندهٔ مأموریت: رزرو بودجه، Claim، تکمیل/شکست و بازپرداخت همگی با یک شناسه ردیابی می‌شوند (ردیف DB-4) و گزارش تیک آن را برمی‌گرداند؛ ترتیب رزرو پیش از انتخاب نامزد حفظ شد.
- اسکریپت پشتیبان‌گیری و تمرین بازیابی برای محیط استقرار (`deploy/staging/backup.sh` و `restore_drill.sh`) با سند تمرین فارسی افزوده شد؛ بازیابی پیش‌فرض روی مقصد جداست و بازیابی روی پایگاه زنده بدون تأیید صریح رد می‌شود. هدف عددی RTO/RPO همچنان تصمیم مالک است و این تغییر آن را تعیین نمی‌کند؛ تمرین واقعی روی میزبان مورد تأیید هنوز انجام نشده است.
- هیچ‌کدام از این سه تغییر به‌تنهایی دروازهٔ L4 را نمی‌بندد؛ L4 همچنان HOLD است.

## ۲۱ دسامبر ۲۰۲۶، اجراکنندهٔ مأموریت: وضعیت صریح «بدون هندلر» به‌جای سکوت

- راستی‌آزمایی شد هیچ نوع مأموریت تولیدی (قرارداد کلید + payload + محدودهٔ مستأجر) تعریف نشده است؛ ثبت هندلر نمایشی که مأموریت را بدون انجام کار موفق علامت بزند انجام نشد.
- وقتی کار آماده ولی بدون هندلر منتظر است، گزارش تیک وضعیت `no_handler` با کد `no_handler_registered` و فهرست مأموریت‌های بدون هندلر برمی‌گرداند؛ مأموریت‌ها `APPROVED` می‌مانند و CLI با کد ۱ خارج می‌شود. `idle` دوباره یعنی واقعاً کاری نیست.
- درز واحد ثبت هندلر `build_mission_handlers()` در CLI ساخته شد که امروز آگاهانه خالی است و دلیلش در کد مستند است؛ کلیدها و callable بودن هندلر هنگام ساخت اعتبارسنجی می‌شوند.
- آزمون رگرسیون `tests/tests/test_mission_runner_no_handler.py` با دادهٔ مصنوعی افزوده شد. قدم بعدی محصولی: تعریف نخستین نوع مأموریت تولیدی و ثبت هندلر واقعی آن.

## ۲۱ دسامبر ۲۰۲۶، گارد انقضای Lease مأموریت (ادغام‌شده در PR #179)

- یافتهٔ ممیزی ۱۷ دسامبر در کد فعلی راستی‌آزمایی شد: دفتر بودجهٔ تراکنشی و سیم‌کشی CLI آن ساخته شده‌اند، اما `Mission.complete` و `Mission.fail_or_requeue` فقط مالک Lease را بررسی می‌کردند و انقضای آن را نه؛ هندلرهای CLI اجراکننده همچنان خالی‌اند و موضوع جداگانه‌ای است.
- گارد `_require_active_lease` افزوده شد: کارگر با Lease منقضی‌شده (از جمله دقیقاً در لحظهٔ انقضا، هماهنگ با `recover_stale_lease`) نمی‌تواند مأموریت را کامل، ناموفق یا دوباره در صف کند؛ مسیر بازیابی Lease کهنه و Claim دوباره دست‌نخورده ماند.
- هفت آزمون رگرسیون با شناسه‌های مصنوعی در `tests/tests/test_mission_lease_expiry_guard.py` افزوده شد. این تغییر به‌تنهایی دروازهٔ L4 را نمی‌بندد؛ بازبینی مستقل هم‌زمانی و پذیرش انسانی همچنان باز است و با تأیید مالک در PR #179 ادغام شد.

## ۱۸ دسامبر ۲۰۲۶ | دامنه، گزارش روزانه و API باشگاه

در آزمون پیش از اصلاح، عضو دارای دو فعالیت در یک روز اضافه شمرده می‌شد و جست‌وجو پس از لغو موفق بود. اکنون بازگشت به روز پیشین همان فروشگاه نیاز دارد. در API تک‌فروشگاهی و چندفروشگاهی، جست‌وجوی عضو لغوشده ۴۰۴ و تکرار مجوز منسوخ ۴۰۹ می‌دهد. ثبت مجدد به رضایت تازه نیاز دارد. آزمون حافظه ۴۰۸ موفق داشت. آزمون جداگانهٔ PostgreSQL مرز نیمه‌شب و جداسازی فروشگاه‌ها گذشت. CI روی سرشاخهٔ به‌روزشده با main دوباره اجرا می‌شود و نتیجه در Checks ثبت می‌شود.

## ۱۸ دسامبر ۲۰۲۶، نامزد L4 باشگاه مشتریان

- نتیجهٔ ثبت‌شدهٔ مأموریت از خطای تحویل Outbox جدا شد؛ رگرسیون حافظه و PostgreSQL افزوده شد.
- آمادگی scoped، ستون و نوع ضروری را بدون خواندن داده می‌سنجد؛ پیشنهاد مالک با tenant سروری و ورودی تجمیعی اضافه شد.
- Chromium ثبت تکراری، رد فروشنده و ثبات گزارش پس از restart API را بررسی می‌کند. نتایج و محدودیت‌ها: [گزارش L4](L4_ACCEPTANCE_REPORT_FA.md). پایلوت، ادغام و مدل واقعی انجام نشدند.

## ۷ دسامبر ۲۰۲۶، اجراکنندهٔ حاکمیتی، زمان‌بند و پیوند بودجهٔ AI (`AG-BAIOS-006`)

- پس از ادغام `PR #170` در `main` (`1f697a9699006d6ee6494adeebfba799e917f202`، [CI Run `47889619959`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47889619959))، شاخهٔ جدید `antigravity/mission-ag-baios-006` ایجاد شد.
- دامنهٔ زمان‌بندی و بودجه در `src/domains/missions/schedule.py` شامل `MissionExecutionBudget` (سقف اجرا در پنجره، سقف تماس AI در هر مأموریت، `lease_seconds` و کنترل `require_live_model_disabled_dry_run`) و `MissionSchedule` (شناسه‌های تکرارناپذیر با `uuid5`، جلوگیری از طوفان مأموریت پس از قطع اتصال و محدودیت تأیید خودکار صرفاً به `LOW` + `A0..A2` با opt-in صریح و رد `A4` طبق ADR-075) پیاده‌سازی شد.
- سرویس‌های `GovernedMissionRunner` (`run_once` و `run_ticks` همراه با بازیابی Lease منقضی‌شده پیش از Claim، اجرای تک‌مأموریت فعال، Retry محدود با کد خطای امن بدون نشت اسرار/PII، flush صف Outbox و ثبت تله‌متری AI Gateway) و `MissionSchedulerService` در `src/application/use_cases/mission_runner.py` افزوده شدند.
- مخازن `InMemoryMissionScheduleRepository` (`src/infrastructure/repositories/mission_repository.py`) و جدول opt-in `baios_tenant_mission_schedules` + `PostgresTenantMissionScheduleRepository` (`src/infrastructure/tenancy/mission_store.py`) و CLI `src/bootstrap/mission_runner_cli.py` همراه با تست‌های واحد، PostgreSQL و بازیابی منطقی `pg_dump`/`pg_restore` اضافه شدند.

## ۷ دسامبر ۲۰۲۶، هم‌ترازسازی و پذیرش پس از #171 برای Mission Engine (`AG-BAIOS-005` / `PR #170`)

- شاخهٔ `antigravity/mission-ag-baios-004` بدون force-push با `main` (`3628252d4a491a40debc9b2f9f8b038dd0d3ef86`، حاصل ادغام `PR #171`) هم‌تراز شد، تداخل `IMPLEMENTATION_LOG.md` حل گردید و بررسی Migrationها در `tests/tests/test_mission_engine.py` به بازهٔ رسمی `1..9` به‌روزرسانی شد.
- یکسان‌سازی معماری و حذف انتزاعات تکراری:
  - انتقال فهرست مجوزهای `mission.*` به `src/shared/role_policy.py` و تفویض `authorize_mission_action` در `src/domains/missions/policy.py` به `authorize_tenant_action` با کنترل fail-closed نوع `TenantContext` و `role`.
  - تکمیل سازگاری ADR-056 (`version`، `correlation_id`، `causation_id` و `from_payload()`) در هر شش رویداد دامنهٔ مأموریت (`src/domains/missions/events.py`)، ثبت آن‌ها در `OutboxProcessor._EVENT_TYPES` (`src/infrastructure/outbox/outbox_processor.py`) و انتقال `correlation_id=request_id` در `MissionEngineService`.
  - افزودن آداپتور `TenantMissionOutbox` و ارتقای امن و مشروط ستون‌های `baios_tenant_outbox` (`request_id`, `payload`, `created_at`) در `create_tenant_mission_schema` (`src/infrastructure/tenancy/mission_store.py`) بدون تغییر Migrationهای `1..9`.
- افزودن آزمون‌های یکپارچگی پس از #171 (`tests/tests/test_mission_engine_post171_integration.py`)، آزمون بازیابی منطقی `pg_dump`/`pg_restore` برای صف مأموریت‌ها و Outbox (`test_mission_engine_and_outbox_survive_logical_restore` در `tests/tests/test_postgres_restore.py`) و آپلود Artifactهای JUnit XML (`memory-junit`، `postgres-junit`، `browser-junit`) در `.github/workflows/tests.yml`.
- یادداشت صریح آمادگی عملیاتی: اجرای تک‌مأموریت فعال در هر سازمان (`enforce_single_running`)، صف پایدار، دروازهٔ تأیید انسانی و بازیابی Lease پس از Restart/Restore تأیید شدند؛ عملیات خودکار ۲۴/۷ و زمان‌بندی مستقل پس‌زمینه هنوز مستقر نیست و ادعا نمی‌شود.

## ۷ دسامبر ۲۰۲۶، موتور مأموریت‌های حاکمیتی Mission Engine (AG-BAIOS-004)

- دامنهٔ `src/domains/missions` شامل ماشین وضعیت `Mission` (`queued`/`awaiting_approval`/`approved`/`running`/`succeeded`/`failed`/`cancelled`)، سقف اختیار عامل (`A0..A3` و منع صریح `A4` طبق ADR-075)، الزام تأیید انسانی مستقل (`approver_id != requester_id`) برای مأموریت‌های `high`/`critical`، جداسازی Tenant و مهار اسرار/PII در عنوان و چک‌پوینت پیاده‌سازی شد.
- سرویس `MissionEngineService` در `src/application/use_cases/mission_engine.py` صف‌بندی تکرارناپذیر مأموریت، کنترل وابستگی‌ها، سیاست یک مأموریت فعال در هر سازمان (`enforce_single_running`)، Lease زمانی و بازیابی Lease منقضی‌شده، Retry محدود، ثبت Checkpointها و انتشار رویدادهای اتمیک Outbox (`MissionEnqueued`، `MissionApprovalRequested`، `MissionApproved`، `MissionStarted`، `MissionCompleted`، `MissionCancelled` با شناسه‌های مرجع فقط) را ارائه می‌کند.
- مخازن `InMemoryMissionRepository` و مخزن opt-in پسگرس `PostgresTenantMissionRepository` (`create_tenant_mission_schema` با جداول `baios_tenant_missions` و `baios_tenant_mission_checkpoints` بدون تداخل با Migration 1..9 در `main`) همراه با قفل صف سازمان و تست‌های واحد، هم‌زمانی و یکپارچگی افزوده شدند.

## ۷ دسامبر ۲۰۲۶، ممیزی پیش از ادغام نهایی PR #171 (`integration/m85-antigravity-core`)

- ممیزی مستقل فایل‌به‌فایل (۸۷ فایل تغییریافته در دو بخش M85/Staging/Presentation و AI Gateway/Business Memory/ADR-056/Docs) روی رأس `acce5948c932129b8963fc053446c8fd17c92b8b` انجام شد (۰ یافتهٔ Critical، ۰ یافتهٔ High در کد اجرایی).
- رفع تمام یافته‌های ممیزی پیش از تأیید نهایی:
  - اتمی‌سازی `SingleConsent._append` با `append_idempotent` (`ON CONFLICT (evidence_id) DO NOTHING`) در `src/infrastructure/repositories/consent_evidence_repository.py` و `src/application/use_cases/single_consent.py` برای جلوگیری از Race بین اعضای مختلف روی `operation_id` مشترک و بازگشت دقیق `409 consent_operation_conflict`؛ افزودن `latest` به `ConsentEvidenceRepository` Protocol؛ و افزودن پیام فارسی `consent_operation_conflict` در `src/presentation/customer_club_assets/club.js`.
  - تکمیل بررسی Readiness در `src/infrastructure/database/schemas/postgres_schema.py` برای `recorded_at` (`timestamptz`) و ایندکس یکتای فوری `baios_club_consent_evidence(evidence_id)`.
  - هم‌ترازسازی `PostgresTenantMemoryRepository.list_active_entries` در `src/infrastructure/tenancy/business_memory.py` با `AND granted_at <= %s` (`as_of`) و آزمون تطبیقی در `tests/tests/test_business_memory.py`.
  - افزودن `from_payload()` و پارامترهای ADR-056 به `BusinessMemoryRecorded` و `BusinessMemoryConsentRevoked` در `src/domains/memory/events.py` و ثبت آن‌ها در `OutboxProcessor._EVENT_TYPES` (`src/infrastructure/outbox/outbox_processor.py`).
  - به‌روزرسانی کامل `.agents/factory/*` (`ACCEPTANCE_MATRIX.md`، `MISSION_QUEUE.json`، `MISSION_STATE.json`، `DAILY_REPORT.md`، `RECOVERY_CHECKPOINT.md`، `AGENT_REGISTRY.json`، `SECURITY_REPORT.md`) و اصلاح متن `docs/ROADMAP_STATUS.md`.

## ۷ دسامبر ۲۰۲۶، اسپرینت یکپارچه‌سازی هسته (`integration/m85-antigravity-core`)

- ترکیب ترتیبی `PR #166` (شامل پیش‌نیازهای `#160`/`#163` و Migration 9 + چرخهٔ عمر رضایت B01/B02)، `PR #169` (`AG-BAIOS-003`: Event Envelope طبق ADR-056)، `PR #168` (`AG-BAIOS-002`: Business Memory) و `PR #167` (`AG-BAIOS-001`: Product AI Gateway) بدون حذف هیچ کنترل امنیتی یا تست.
- رفع تداخل‌های یکپارچه‌سازی در `src/shared/role_policy.py` (جمع مجوزهای `consent.withdraw` و `memory.*`)، `src/presentation/customer_club_api.py` (نگهداری `SingleConsent` در کنار `ai_gateway` و هدرهای `X-AI-Source`)، `src/presentation/http_api.py` (ثبت `WITHDRAW_PATH`، `ai_gateway_metrics` و مسیرهای A1) و به‌روزرسانی بررسی Migration 1..9 در `tests/tests/test_event_envelope.py`.
- تکمیل آزمون‌های باقیماندهٔ B01/B02 و یکپارچگی سراسری در `tests/tests/test_unified_core_integration.py` و `tests/tests/test_postgres_restore.py` (`test_single_consent_withdrawal_survives_restore`، هم‌زمانی لغو رضایت در `SingleConsent`، هم‌بستگی Outbox در `SingleConsent`/`BusinessMemoryService` و ایزوله‌سازی چندمستأجری).

## ۷ دسامبر ۲۰۲۶، سازگاری Event Envelope در DomainEvent و Outbox (AG-BAIOS-003)

- فرادادهٔ Envelope شامل `version` (پیش‌فرض `1`)، `correlation_id` و `causation_id` طبق ADR-056 در `DomainEvent`، پنج رویداد ثبت‌شدهٔ دامنه (`ContractCreated`، `ClubMemberEnrolled`، `ClubActivityRecorded`، `RenewalFollowUpRecorded` و `SyntheticImportRecorded`) و `OutboxMessage` با حفظ شکل پیشین `to_payload()` و سازگاری کامل با رویدادهای قدیمی افزوده شد.
- `OutboxProcessor` هنگام بازسازی و تحویل رویداد به `EventDispatcher`/`EventBus`، فرادادهٔ `version`، `correlation_id` و `causation_id` را هم برای کلاس‌های جدید و هم برای زیرکلاس‌های قدیمی (از طریق `apply_envelope`) حفظ می‌کند؛ مسیرهای `CreateContractUseCase`، `CustomerClub` و `InsuranceRenewals` شناسهٔ درخواست (`request_id`) را به‌عنوان `correlation_id` به رویداد و Outbox منتقل می‌کنند.
- مخزن `PostgresOutboxRepository` بدون تغییر Migrationهای هسته یا تداخل با M85 Migration 9، برای ردیف‌های قدیمی پیش‌فرض سازگار (`version=1` و استنتاج `correlation_id` از `request_id`) را بازمی‌گرداند و ذخیرهٔ کامل `version`/`correlation_id`/`causation_id` را از طریق جدول opt-in `baios_outbox_envelopes` (`create_outbox_envelope_schema` و `PostgresOutboxEnvelopeStore`) پشتیبانی می‌کند.

## ۷ دسامبر ۲۰۲۶، پایهٔ Business Memory با Consent و Tenant Isolation (AG-BAIOS-002)

- دامنهٔ `src/domains/memory` شامل `MemoryConsent` (هدف‌مند، دارای انقضا و ابطال تکرارناپذیر و غیرقابل‌برگشت)، `MemoryEntry` (اعتبارسنجی کلید، مهار بایت NUL و رد PII/اسرار خام) و رویدادهای `BusinessMemoryRecorded` و `BusinessMemoryConsentRevoked` (تنها شامل شناسه‌ها و فرادادهٔ غیرحساس) پیاده‌سازی شد.
- سرویس `BusinessMemoryService` در `src/application/use_cases/business_memory.py` کنترل دسترسی نقش/سازمان (`authorize_tenant_action`)، نگاشت مجوز `memory.read`/`memory.write`/`memory.revoke` در `src/shared/role_policy.py`، بررسی فعال‌بودن Consent در نوشتن و خواندن (fail-closed)، هم‌توانی و Rollback اتمیک با Outbox را اعمال می‌کند.
- مخازن `InMemoryBusinessMemoryRepository` و مخزن opt-in پسگرس `PostgresTenantMemoryRepository` (`create_tenant_memory_schema` با جدول مستقل `baios_tenant_business_memories` بدون تداخل با Migration 9 در M85) همراه با تست‌های واحد و یکپارچگی `tests/tests/test_business_memory.py` افزوده شدند و در بازبینی مستقل (`A07`) تأیید شدند.

## ۶ دسامبر ۲۰۲۶، پایهٔ Product AI Gateway و ارزیابی A1 (AG-BAIOS-001)

- پکیج `src/core/ai_gateway` شامل `AIGatewayPolicy`، `sanitize_ai_context`، `AIGateway` (همراه با Circuit Breaker تک‌پروب در وضعیت `half_open`، بودجهٔ پنجره‌ای و آمار `AIGatewayMetrics`)، `AIGatewayAuditEvent` و `evaluate_a1_gateway` برای یک AI Assistant ساده (A1) پیاده‌سازی شد. پیش‌فرض دروازه `live_model_enabled=False` است، هیچ فراخوانی بیرونی یا هزینهٔ جدیدی فعال نمی‌شود، داده‌های حساس در کلیدها و مقادیر پیش از آداپتور مدل پالوده می‌شوند و هر خطا، اتمام بودجه، Circuit باز یا خروجی ناامن به نتیجهٔ قطعی دامنه برمی‌گردد.
- `Container` به `ai_gateway` مجهز شد، سه مسیر خواندنی A1 (`/v1/customer-club/recommendation`، `/v1/contracts/recommendations` و `/v1/insurance/renewals`) بدون تغییر بدنهٔ JSON قبلی به دروازه متصل شدند، مسیر مالک-محور `GET /v1/ai-gateway/metrics` با ممیزی دسترسی و `Cache-Control: no-store` افزوده شد و CLI ارزیابی `python -m bootstrap.ai_gateway_cli evaluate` ساخته شد.
- در بازبینی مستقل امنیتی (`baios-independent-reviewer`) ۸ یافته (۱ High، ۴ Medium، ۳ Low) شناسایی و همه برطرف شدند. در اجرای محلی پس از آخرین ویرایش با پایتون ایزوله، آزمون‌های حافظه‌ای (`pytest -q -m "not postgres"`) شامل ۳۲۸ تست موفق (۳۰۹ تست مبنا + ۱۹ تست جدید `tests/tests/test_ai_gateway.py`)، ارزیابی `ai_gateway_cli evaluate` برابر ۴ از ۴ (۱۰۰٪) و ۲۱۷ تست PostgreSQL در وضعیت deselected (به‌دلیل نبود PostgreSQL محلی روی این میزبان ویندوزی) ثبت شد. اجرای CI کامل PostgreSQL و Chromium روی رأس شاخهٔ `antigravity/core-development` لازم است.

## باشگاه مشتریان، رضایت صریح در API و Outbox

- آزمون یکپارچهٔ ثبت عضو، نبود رضایت، مقدار نامعتبر و رضایت ردشده را بدون ایجاد عضو یا پیام Outbox بررسی می‌کند. پاسخ ۴۲۲ با شناسهٔ درخواست در Audit ردیابی می‌شود. ثبت معتبر همان شناسه را به پیام عضویت پیوند می‌دهد و درخواست تکراری بدون رضایت، پیام قبلی را تغییر نمی‌دهد. تغییر شماره یا کلید فروشنده، رضایت قبلی را در فرم پاک می‌کند؛ آزمون مرورگر فقط یک درخواست پس از رضایت تازه ثبت می‌کند.

## باشگاه مشتریان، تمرین بازیابی از API تا Outbox

- تمرین بازیابی از مسیر HTTP ثبت و Audit را آغاز می‌کند. مقصد خالی از ۵۰۳ به ۲۰۰ می‌رسد و عضو، تاریخچه، مجوز نقش مالک و چهار شمارنده از API مقصد بازبینی می‌شوند. همان شناسهٔ درخواست، Audit و پیام Outbox را قبل و بعد از Worker پیدا می‌کند. [روش تمرین و سناریوهای پذیرش](CUSTOMER_CLUB_PILOT_RUNBOOK_FA.md).

## باشگاه مشتریان، بررسی آمادگی نوشتن

- Readiness وجود کلید یکتای سراسری و فوری را برای ثبت تکرارناپذیر شمارهٔ عضو و شناسهٔ فعالیت از فرادادهٔ PostgreSQL بررسی می‌کند. آزمون‌های HTTP و CLI حذف کلید، یکتایی مشروط و یکتایی تعویقی را پوشش می‌دهند.

## باشگاه مشتریان، تمرین استقرار و بازیابی

- تمرین PostgreSQL با دادهٔ ساختگی، بازیابی عضو، فعالیت و پیام معلق و سه وضعیت فرمان پایش را بررسی می‌کند. آزمون مرورگر، سرویس HTTP آزمایشی و صفحهٔ فروشنده و گزارش مالک را به‌صورت سرتاسری اجرا می‌کند.

## باشگاه مشتریان، رابط فارسی

- فرم ثبت، جست‌وجو و فعالیت فروشنده و صفحهٔ گزارش مالک از همان API و قواعد مجوز استفاده می‌کنند.

## باشگاه مشتریان، پیشنهاد فقط‌خواندنی مالک

- پیشنهاد مالک آمار اعضای برگشتی را با بازهٔ قبل به طول برابر مقایسه می‌کند. در نبود فعالیت یکی از دو بازه، داده را ناکافی اعلام می‌کند. پاسخ شامل دلیل و بازه است. مسیر با نقش مالک و Audit کار می‌کند و پیام یا فعالیتی ثبت نمی‌کند. پذیرش معیار با مالک فروشگاه باز است.

## باشگاه مشتریان، گزارش بازه

- گزارش مالک با مرز روز تهران و شمارش یکتای اعضای برگشتی در حافظه و PostgreSQL آزموده شد. فعالیت قبلی در همان بازه نیز برای تشخیص بازگشت معتبر است.

## باشگاه مشتریان، جست‌وجو و ثبت فعالیت

- شماره در بدنهٔ درخواست جست‌وجو ارسال می‌شود. ثبت خرید و مراجعه با شناسهٔ فعالیت یکتا، تاریخچهٔ صفحه‌بندی‌شده و رویداد بدون شمارهٔ موبایل از API در دسترس است.

## باشگاه مشتریان، عضویت

- عضویت با شمارهٔ استاندارد و موافقت صریح مشتری ثبت می‌شود. آزمون‌های ثبت هم‌زمان و بازگشت تراکنش در خطای Outbox، هر دو مسیر حافظه و PostgreSQL را پوشش می‌دهند.

## ۲۷ نوامبر ۲۰۲۶، مهلت بررسی وضعیت Outbox

- فرمان پایش از همان نشست فقط‌خواندنی و مهلت پرس‌وجوی Readiness استفاده می‌کند. در آزمون CLI، قفل انحصاری جدول خطای بررسی با کد ۱ ساخت. پس از آزادشدن قفل، همان پیام در صف دیده شد و دادهٔ آن حفظ شد.
- تست تازه روی نسخهٔ قبلی پس از مهلت ۱۰ثانیه‌ای فرایند شکست خورد. پس از تغییر، روی PostgreSQL 16.2 هر ۲۶۱ تست موفق بود. اجرای حافظه‌ای ۱۴۵ تست موفق داشت.

## ۲۵ نوامبر ۲۰۲۶، پایش صف و تمرین مقایسهٔ خط مبنا

- آستانه‌های مستقل Dead Letter و پیام متوقف در PostgreSQL آزمایشی بررسی شدند. فعال‌سازی هم‌زمان با هشدار عمر پیام، پاسخ پایش را از یک مجموعه شمارنده تولید می‌کند.
- فرمان مقایسهٔ بیمه، شمارش‌ها و اختلاف نرخ را با نمونهٔ ساختگی بررسی می‌کند. وضعیت نامعلوم، بازهٔ بدون انقضا و شمارش ناسازگار در آزمون‌ها پوشش دارند.
- اجرای محلی با PostgreSQL 16.2 شامل ۲۶۰ تست موفق بود. اجرای حافظه‌ای شامل ۱۴۵ تست موفق بود.

## ۲۵ نوامبر ۲۰۲۶، تمرین هشدار و رفع هشدار Outbox

- آزمون PostgreSQL از طریق فرایندهای مستقل CLI، هشدار با کد ۳، تحویل پیام توسط Worker، رفع هشدار با کد ۰ و خطای بررسی دیتابیس با کد ۱ را تأیید می‌کند.
- اجرای محلی روی PostgreSQL 16.2 شامل ۲۴۴ تست موفق و اجرای حافظه‌ای شامل ۱۳۵ تست موفق بود.

## ۲۷ نوامبر ۲۰۲۶، هم‌سویی Worker با وضعیت متوقف Outbox

- آزمون PostgreSQL نشان داد که شمار تلاش منفی قبلاً یک جای دستهٔ محدود را می‌گرفت و پیام ناسازگار تحویل می‌شد. Worker اکنون در انتخاب دسته و بررسی پیش از تحویل، شمار منفی را کنار می‌گذارد و رکورد برای بررسی اپراتور حفظ می‌شود.
- در این شاخه، PostgreSQL 16.2 هر ۲۶۱ تست را با موفقیت اجرا کرد. اجرای حافظه‌ای ۱۴۵ تست موفق داشت.

## ۲۳ نوامبر ۲۰۲۶، بررسی آستانهٔ عمر پیام Outbox

- گزینهٔ `--warn-pending-age-seconds` عمر قدیمی‌ترین پیام منتظر یا نیازمند تلاش دوباره را بررسی می‌کند و با رسیدن به آستانه کد خروج ۳ می‌دهد. آزمون‌ها رفتار صف خالی، مرز آستانه و رد ورودی نامعتبر را پوشش دادند.

## ۲۲ نوامبر ۲۰۲۶، پایش قدیمی‌ترین پیام Outbox

- گزینهٔ `--include-oldest` زمان ایجاد قدیمی‌ترین پیام آماده یا نیازمند تلاش دوباره را از همان خواندن شمارنده‌ها برمی‌گرداند. آزمون PostgreSQL صف خالی و انتخاب پیام Retry قدیمی‌تر را در حضور پیام‌های تحویل‌شده، Dead Letter و متوقف پوشش داد.
- اجرای محلی روی PostgreSQL 16.2 شامل ۲۳۹ تست موفق بود.

## ۲۲ نوامبر ۲۰۲۶، بازگشت کامل بازیابی ناموفق PostgreSQL

- در دو دیتابیس موقت، تداخل نام ایندکس باعث شکست `pg_restore` در مرحلهٔ پس از بارگذاری داده شد. جدول‌ها و دفتر Migration به وضعیت پیش از بازیابی برگشتند و دادهٔ آزمایشی موجود حفظ شد. پس از رفع تداخل، همان آرشیو بازیابی شد و Worker رویداد معلق را یک‌بار پردازش کرد.
- حذف `--single-transaction` در نسخهٔ آزمایشی به باقی‌ماندن جدول‌ها انجامید و آزمون شکست خورد. اجرای محلی روی PostgreSQL 16.2 شامل ۲۳۷ تست موفق و اجرای حافظه‌ای شامل ۱۳۵ تست موفق بود.

## ۲۲ نوامبر ۲۰۲۶، تمرین آزمایشگاهی پایلوت بیمه

- مسیر صف کار، رد هویت سرویس، تأیید انسانی، بازپخش، Audit و تحویل یک رویداد در آزمون مشترک HTTP و CLI بررسی شد. گزارش روز بسته یک پیگیری به‌موقع از دو انقضای ساختگی نشان داد.
- اجرای محلی روی PostgreSQL 16.2 شامل ۲۳۶ تست موفق و اجرای حافظه‌ای شامل ۱۳۵ تست موفق بود. پذیرش میدانی به تأیید منبع خط مبنا و اجرای پایلوت وابسته است.

## ۲۱ نوامبر ۲۰۲۶، مشاهدهٔ خلاصهٔ Audit از CLI

- فرمان فقط‌خواندنی `audit-trace` با شناسهٔ پاسخ HTTP، عملیات، تصمیم دسترسی و وضعیت ذخیره‌شده را برمی‌گرداند. آزمون PostgreSQL درخواست ردشده، عملیات مجاز با نتیجهٔ ۴۰۴ و شناسهٔ ناشناخته را پوشش داد.
- اجرای محلی روی PostgreSQL 16.2 شامل ۲۳۵ تست موفق بود. اجرای حافظه‌ای ۱۳۵ تست موفق داشت.

## ۲۱ نوامبر ۲۰۲۶، بررسی نوع Payload در Readiness

- با Migration ۶، تغییر نوع `baios_outbox.payload` از `jsonb` به `text` در PostgreSQL آزمایشی قبلاً به پاسخ آماده می‌انجامید. اکنون Readiness در API پاسخ ۵۰۳ و در CLI کد خروج ۱ می‌دهد. Liveness پاسخ ۲۰۰ دارد. بررسی از فراداده استفاده می‌کند.
- اجرای محلی روی PostgreSQL 16.2 شامل ۲۳۲ تست موفق و اجرای حافظه‌ای شامل ۱۳۳ تست موفق بود.

## ۲۱ نوامبر ۲۰۲۶، حفظ Retry در خطای مصرف‌کننده با نویسهٔ NUL

- متن خطای Outbox اکنون NUL را به شکل قابل ذخیرهٔ `\0` ثبت می‌کند. آزمون PostgreSQL نشان داد شمار تلاش پیام شکست‌خورده ثبت می‌شود، پیام بعدی در همان دسته تحویل می‌شود و پیام شکست‌خورده در دور بعد با همان شناسه قابل تحویل است.
- اجرای محلی روی PostgreSQL 16.2 شامل ۲۳۱ تست موفق بود. اجرای مستقل حافظه‌ای ۱۳۳ تست موفق داشت.

## ۲۱ نوامبر ۲۰۲۶، ردیابی خطاهای PostgreSQL در API

- خطای عملیات دیتابیس با شناسهٔ سروری درخواست در لاگ ثبت می‌شود. همان شناسه در پاسخ ۵۰۳ و Audit قابل پیگیری است. آزمون‌های خواندن قرارداد، پیشنهاد A1 و گزارش تمدید بررسی می‌کنند که پیام خام PostgreSQL در پاسخ یا لاگ ثبت نشود.
- اجرای محلی روی PostgreSQL 16.2 شامل ۲۳۰ تست موفق بود. اجرای مستقل حافظه‌ای ۱۳۳ تست موفق داشت. تأیید پوشش دادهٔ تاریخی همچنان برای سنجش پایلوت باز است.

## ۲۱ نوامبر ۲۰۲۶، سیاست کش پاسخ‌های API کسب‌وکار

- پاسخ‌های `/v1/` شامل اطلاعات قرارداد و بیمه، خطای احراز هویت و خطای اعتبارسنجی، با سربرگ `Cache-Control: no-store` برمی‌گردند. آزمون HTTP رفتار درخواست‌های موفق و ناموفق و خارج‌بودن Liveness از این سیاست را بررسی می‌کند.
- در PostgreSQL 16.2، کل مجموعهٔ ۲۲۹ تست و اجرای مستقل ۱۳۳ تست حافظه‌ای موفق بودند.

## ۲۱ نوامبر ۲۰۲۶، بررسی سازگاری ستون‌های بیمه‌نامه در Readiness

- با Migration ۶، ناسازگاری نوع `policy_id` یا `followed_up_by` و اختیاری‌شدن هر یک از دو تاریخ بیمه‌نامه پیش از اصلاح به پاسخ ۲۰۰ می‌انجامید. اکنون API آمادگی ۵۰۳، CLI کد خروج ۱ و Liveness پاسخ ۲۰۰ می‌دهد. بررسی فقط فراداده را می‌خواند و Migration جدیدی ندارد.
- در PostgreSQL 16.2 هر چهار آزمون بازگشت خطا و کل مجموعهٔ ۲۲۸ تست موفق بودند. اجرای حافظه‌ای ۱۳۲ تست موفق داشت. مسیر میدانی همچنان به تأیید پوشش خط مبنا و تصمیم مالک دربارهٔ دادهٔ مجاز وابسته است.

## ۲۱ نوامبر ۲۰۲۶، راهنمای خط مبنا و گزارش پایلوت

- راهنمای API توضیح می‌دهد که ثبت عادی بیمه‌نامه سوابق پیگیری تاریخی را وارد نمی‌کند. برای مقایسه، مسئول پیگیری ابتدا پوشش انقضا و پیگیری را بررسی می‌کند و وضعیت نامعلوم را جدا از پیگیری انجام‌نشده ثبت می‌کند. تصویب منبع و روش محاسبه با مالک باقی است.

## ۲۱ نوامبر ۲۰۲۶، بازیابی تأیید تمدید پس از شکست commit

- در PostgreSQL 16.2 آزمایشی، یک کلید خارجی قابل‌تعویق باعث شد تراکنش تأیید تمدید هنگام commit رد شود. API پاسخ ۵۰۳ داد. پس از ساخت Container تازه، بیمه‌نامه پیگیری‌نشده باقی ماند و شناسهٔ درخواست ناموفق فقط به Audit نتیجهٔ ۵۰۳ رسید. پس از رفع خطای آزمایشی، درخواست مجدد موفق شد. بازپخش همان نتیجه را برگرداند و فقط یک پیام Outbox با شناسهٔ درخواست موفق ثبت شد.
- مسیر تأیید انسانی، Database، API و EventBus با دادهٔ ساختگی آزموده شدند. گام میدانی، تأیید منبع و پوشش سوابق خط مبنا با مسئول پیگیری است.

## ۲۱ نوامبر ۲۰۲۶، بررسی کلید بیمه‌نامه در Readiness

- ثبت تکرارپذیر بیمه‌نامه به کلید اصلی تک‌ستونی و غیربه‌تعویق روی `policy_id` متکی است. در PostgreSQL 16.2 آزمایشی، حذف کلید، جایگزینی آن با کلید مرکب و جایگزینی آن با کلید قابل‌تعویق پیش از اصلاح هر سه پاسخ Ready گرفتند. پس از اصلاح، API برای هر سه حالت ۵۰۳ و CLI کد خروج ۱ داد. Liveness پاسخ ۲۰۰ داد. بررسی از فرادادهٔ PostgreSQL استفاده می‌کند.
- روی مبنای `0af1724`، اجرای محلی با PostgreSQL 16.2 شامل ۲۲۳ تست موفق و اجرای حافظه‌ای شامل ۱۳۲ تست موفق بود. محیط محلی از FastAPI 0.141.1 استفاده کرد. سنجش میدانی همچنان به تأیید منبع و پوشش سوابق خط مبنا و تصمیم مالک وابسته است.
- اصلاح در کامیت `456cc12` ادغام شد. CI روی main شامل ۱۳۲ تست حافظه‌ای و ۹۱ تست PostgreSQL 16 موفق بود. [PR #77](https://github.com/rosaalibaba20-creator/baios-core/pull/77) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44870965276)

## ۲۱ نوامبر ۲۰۲۶، سازگاری ستون‌های بیمه و پوشش خط مبنا

- در PostgreSQL 16 آزمایشی، افزودن ستون اختیاری پس از ثبت بیمه‌نامه قبلاً نگاشت رکورد را با خطا متوقف می‌کرد. با انتخاب ستون‌های صریح، ثبت مجدد، فهرست روزانه، تأیید، بازپخش و ثبت یک رویداد Outbox موفق شدند. آزمون هدفمند پیش از اصلاح شکست خورد. پس از اصلاح، در اجرای محلی PostgreSQL 16.2 هر ۲۲۰ تست موفق بودند و مجموعهٔ حافظه‌ای ۱۳۲ تست موفق داشت. محیط محلی از نسخهٔ دیگر FastAPI و httpx استفاده کرد. CI روی main شامل ۱۳۲ تست حافظه‌ای و ۸۸ تست PostgreSQL 16 بدون skip موفق بود. [PR #75](https://github.com/rosaalibaba20-creator/baios-core/pull/75) · [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44844353298) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44844505369) · [`9636132`](https://github.com/rosaalibaba20-creator/baios-core/commit/96361326396269beddb2f15bb05aafc9cb2a8078)
- در بررسی محلی API با دادهٔ ساختگی، ارسال زمان پیگیری تاریخی در ثبت بیمه‌نامه با ۴۲۲ رد شد، تأیید بیمه‌نامهٔ منقضی پاسخ ۴۰۹ داد و گزارش برای ثبت عادی همان بیمه‌نامه یک انقضا و صفر پیگیری به‌موقع نشان داد. مسئول پیگیری پوشش تاریخ انقضا و زمان پیگیری را در منبع مجاز خط مبنا تأیید کند. تصمیم دربارهٔ منبع، روش محاسبهٔ خط مبنا و اجرای پایلوت با مالک است.

## ۲۱ نوامبر ۲۰۲۶، بازیابی آزمایشگاهی گزارش بیمه

- ادغام روی رأس `6daa634` پس از تأیید اصلاح Readiness و اجرای تازهٔ CI انجام شد. در CI شاخهٔ PR و main، ۱۳۲ تست حافظه‌ای و ۸۷ تست PostgreSQL 16 بدون skip موفق بودند. گام بعدی، تأیید پوشش تاریخ انقضا و سوابق پیگیری خط مبنا با مسئول پیگیری و تصمیم مالک دربارهٔ دادهٔ مجاز و اجرای پایلوت است. [PR #72](https://github.com/rosaalibaba20-creator/baios-core/pull/72) · [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44821090092) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44837784208) · [`acb4757`](https://github.com/rosaalibaba20-creator/baios-core/commit/acb475757b2570998efe55925fbd8cd09109c606)

- در اجرای محلی PostgreSQL 16.2، گزارش بازهٔ پایان‌یافته پس از بازیابی منطقی همان دو انقضا و یک پیگیری به‌موقع را نشان داد. Audit مبدأ و شناسهٔ درخواست رویداد بازیابی شدند. Worker رویداد معلق را برای مشترک ساختگی یک بار تحویل داد. اجرای اولیه ۲۱۶ تست موفق داشت. پس از اعمال اصلاح Readiness از main، کل مجموعهٔ ترکیبی ۲۱۹ تست موفق روی PostgreSQL 16.2 و ۱۳۲ تست موفق در اجرای حافظه‌ای داشت.

## ۲۱ نوامبر ۲۰۲۶، آزمون سرتاسری گزارش تمدید

- CI روی main شامل ۱۳۲ تست حافظه‌ای و ۸۳ تست PostgreSQL 16 موفق بود. [PR #71](https://github.com/rosaalibaba20-creator/baios-core/pull/71) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44819576209) · [`b886523`](https://github.com/rosaalibaba20-creator/baios-core/commit/b8865238478d8428b7cf07564d9afb36ac05cfe1)

- دو بیمه‌نامهٔ ساختگی از API ثبت می‌شوند و کاربر یکی را تأیید می‌کند. در نیمه‌شب بعدی تهران، فهرست روزانه خالی است و گزارش بازهٔ بسته یک پیگیری از دو انقضا را نشان می‌دهد. آزمون همچنین شناسهٔ درخواست پیام Outbox و Audit درخواست گزارش را بررسی می‌کند. اجرای محلی در PostgreSQL 16.2 شامل ۲۱۵ تست موفق و اجرای حافظه‌ای شامل ۱۳۲ تست موفق بود.

## ۲۱ نوامبر ۲۰۲۶، گزارش پیگیری به‌موقع تمدید

- CI روی main شامل ۱۳۱ تست حافظه‌ای و ۸۲ تست PostgreSQL 16 موفق بود. [PR #70](https://github.com/rosaalibaba20-creator/baios-core/pull/70) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44817178729) · [`1563ac5`](https://github.com/rosaalibaba20-creator/baios-core/commit/1563ac54bbc352f18b504355ccb7a10f8d6a949b)

- مسیر خواندنی گزارش، تعداد بیمه‌نامه‌های منقضی‌شده در یک بازهٔ پایان‌یافته، تأییدهای ثبت‌شده تا پایان روز انقضا به وقت تهران و درصد آن‌ها را برمی‌گرداند. احراز هویت و Audit موجود به‌کار می‌روند. Migration جدیدی لازم نیست.
- در هر دو backend، چهار بیمه‌نامهٔ ساختگی و دو تأیید به‌موقع نتیجهٔ ۵۰٪ دادند. تأیید یک ثانیه پیش از نیمه‌شب تهران شمرده شد و تأیید در نیمه‌شب روز بعد حساب نشد. بازهٔ وارونه، روز جاری و بازهٔ خالی نیز آزموده شدند. اجرای محلی PostgreSQL 16.2 شامل ۲۱۳ تست موفق و اجرای حافظه‌ای شامل ۱۳۱ تست موفق بود.
- گام بعدی، بررسی پوشش سوابق خط مبنا با مسئول پیگیری و مقایسهٔ بازه‌ها با دادهٔ مجاز است.

## ۲۰ نوامبر ۲۰۲۶، پایلوت پیگیری تمدید بیمه‌نامه

- CI روی main شامل ۱۳۰ تست حافظه‌ای و ۸۱ تست PostgreSQL 16 موفق بود. [PR #69](https://github.com/rosaalibaba20-creator/baios-core/pull/69) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44812139094) · [`48e9d45`](https://github.com/rosaalibaba20-creator/baios-core/commit/48e9d455345d40a747d81bc7d1b4758f43e06bbd)

- مالک فرایند پیگیری تمدید و سنجهٔ درصد پیگیری پیش از انقضا را تأیید کرد. API بیمه‌نامه‌های فعال با ۰ تا ۳۰ روز مانده به انقضا را با تاریخ تهران، دلیل پیشنهاد A1 و شمار پیگیری‌ها برمی‌گرداند. هویت انسانی نویسنده پیگیری را تأیید می‌کند. تغییر وضعیت و پیام Outbox با شناسهٔ ردیابی در یک تراکنش ثبت می‌شوند.
- با دادهٔ ساختگی، مرزهای زمانی، دسترسی، بازپخش، رقابت دو نویسنده، بازگشت تراکنش در خطای Outbox و ارتقا از Migration ۵ آزموده شدند. اجرای محلی PostgreSQL 16.2 شامل ۲۱۱ تست موفق بود. اجرای حافظه‌ای شامل ۱۳۰ تست موفق بود.
- گام بعدی، سنجش شاخص با مسئول پیگیری و دادهٔ مجاز است. آزمون مصرف رویداد در EventBus با مشترک ساختگی انجام شد.

## ۲۰ نوامبر ۲۰۲۶، Readiness زیر قفل جدول

- در PostgreSQL 16 آزمایشی، با قفل انحصاری جدول قرارداد، Liveness پاسخ `200` داد و Readiness با پایان مهلت پرس‌وجو پاسخ `503` داد. پس از آزادشدن قفل، Readiness به `200` برگشت. آزمون حافظه‌ای محلی ۱۲۸ موفق داشت. CI روی main شامل ۱۲۸ تست حافظه‌ای و ۷۶ تست PostgreSQL 16 موفق بود. [PR #67](https://github.com/rosaalibaba20-creator/baios-core/pull/67) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44805703990) · [`d2eed98`](https://github.com/rosaalibaba20-creator/baios-core/commit/d2eed98e338ee1e2fc961a3ecd1f71a5336a1b8d).

## ۲۰ نوامبر ۲۰۲۶، هم‌بستگی Outbox در رقابت و Rollback

- در رقابت دو تراکنش ایجاد قرارداد، پیام تراکنش اول قبل از commit فقط در همان نشست دیده شد. پس از Rollback، یک پیام با شناسهٔ درخواست تراکنش موفق باقی ماند. بازپخش با شناسهٔ تازه پیوند را عوض نکرد و برای دو شناسهٔ دیگر نتیجهٔ ردیابی خالی بود. آزمون حافظه‌ای محلی ۱۲۸ موفق داشت. CI روی main شامل ۱۲۸ تست حافظه‌ای و ۷۵ تست PostgreSQL 16 موفق بود. [PR #66](https://github.com/rosaalibaba20-creator/baios-core/pull/66) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44805198060) · [`6eb1d5b`](https://github.com/rosaalibaba20-creator/baios-core/commit/6eb1d5bb7bb40b38e59c83c90e45fdb66e2ed054).

## ۲۰ نوامبر ۲۰۲۶، سازگاری نوع شناسه در Readiness

- در PostgreSQL 16 با دفتر Migration کامل، تبدیل ستون شناسهٔ درخواست Outbox یا Audit به `text` در schema آزمایشی باعث `503` در Readiness HTTP و کد خروج ۱ در CLI شد. Liveness همچنان `200` بود. بررسی با پرس‌وجوی صفرردیفی و مقایسهٔ نوع‌دار انجام می‌شود. آزمون حافظه‌ای محلی ۱۲۸ موفق داشت. CI روی main شامل ۱۲۸ تست حافظه‌ای و ۷۵ تست PostgreSQL 16 موفق بود. [PR #65](https://github.com/rosaalibaba20-creator/baios-core/pull/65) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44804613857) · [`1edcf6b`](https://github.com/rosaalibaba20-creator/baios-core/commit/1edcf6b375d3ca20f64b39a5ad523a29494e283a).

## ۲۰ نوامبر ۲۰۲۶، قرارداد خطای پایگاه داده در خواندن و A1

- در دو مسیر خواندن قرارداد و پیشنهاد A1، نبود جدول قرارداد در schema ایزولهٔ PostgreSQL پاسخ `503` با `database_unavailable` داد. Audit به‌ترتیب عملیات `read` و `recommend` را با تصمیم مجاز و وضعیت `503` ثبت کرد. آزمون حافظه‌ای محلی ۱۲۸ موفق داشت. CI روی main شامل ۱۲۸ تست حافظه‌ای و ۷۳ تست PostgreSQL 16 موفق بود. [PR #64](https://github.com/rosaalibaba20-creator/baios-core/pull/64) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44804081796) · [`227bd4a`](https://github.com/rosaalibaba20-creator/baios-core/commit/227bd4a48bb9b3f1d378f9f186e8ec01ef478af0).

## ۲۰ نوامبر ۲۰۲۶، تکمیل Shared Kernel

- مدل مشترک `Result` در خواندن قرارداد از CLI و دو مسیر HTTP استفاده شد. پیدا شدن قرارداد با `Success` و نبود آن با `Failure` نمایش داده می‌شود. قرارداد سازگار `execute` همچنان قرارداد یا `None` برمی‌گرداند و خطاهای مخزن به رسیدگی موجود می‌رسند. آزمون حافظه‌ای محلی ۱۲۸ موفق داشت. PostgreSQL 16.2 محلی هنگام ساخت سوکت Unix با `Operation not permitted` متوقف شد. هر دو job روی main شامل ۱۲۸ تست حافظه‌ای و ۷۲ تست PostgreSQL 16 موفق بودند. [PR #63](https://github.com/rosaalibaba20-creator/baios-core/pull/63) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44803528516) · [`29e7442`](https://github.com/rosaalibaba20-creator/baios-core/commit/29e7442845db2b42b504ff49c455072440e224d6).

## ۲۰ نوامبر ۲۰۲۶، بازیابی پیشنهاد و Audit دستیار A1

- در بازیابی منطقی PostgreSQL 16، پیشنهاد خواندنی A1 با تاریخ ثابت UTC همان نتیجه، علت و فاصلهٔ ۳۰روزه را داد. Audit پیشنهاد مبدأ بازیابی شد و درخواست مقصد Audit جداگانه با شناسهٔ تازه گرفت. آزمون برابری قرارداد و وضعیت Outbox نیز موفق شد. CI روی main شامل ۱۲۸ تست حافظه‌ای و ۷۲ تست PostgreSQL 16 موفق بود. [PR #61](https://github.com/rosaalibaba20-creator/baios-core/pull/61) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44797864992) · [`a441b26`](https://github.com/rosaalibaba20-creator/baios-core/commit/a441b26a876bef328036095d307029d22664a3e5).

## ۲۰ نوامبر ۲۰۲۶، Readiness در ارتقا به Migration ۵

- در هر دو مسیر دیتابیس نسخهٔ ۴ و دیتابیس بدون دفتر نسخه، Readiness پیش از `init-db` پاسخ `503` و پس از Migration ۵ پاسخ `200` داد. قرارداد ساختگی و پیام معلق قبلی با همان فراداده بازیابی شدند. اجرای حافظه‌ای محلی ۱۲۸ تست موفق داشت و هر دو job روی main موفق شدند. [PR #60](https://github.com/rosaalibaba20-creator/baios-core/pull/60) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44797350790) · [`c361e84`](https://github.com/rosaalibaba20-creator/baios-core/commit/c361e84d30e3cd8fcab0677369de77c5539e260f).

## ۲۰ نوامبر ۲۰۲۶، Readiness ستون ردیابی Outbox

- در PostgreSQL 16 آزمایشی، پس از حذف ستون `request_id` فقط در schema ایزوله و با دفتر Migration در نسخهٔ ۵، `/health/ready` پاسخ `503` و `not_ready` داد و `/health/live` پاسخ `200` داد. CI روی main شامل ۱۲۸ تست حافظه‌ای و ۷۲ تست PostgreSQL 16 موفق بود. [PR #58](https://github.com/rosaalibaba20-creator/baios-core/pull/58) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44796357349) · [`fc34fcd`](https://github.com/rosaalibaba20-creator/baios-core/commit/fc34fcd9ceb214f0604a2567fcfce956e0f687c4).

## ۲۰ نوامبر ۲۰۲۶، خطای Schema در ردیابی Outbox

- در PostgreSQL 16 آزمایشی با schema خالی، `outbox-trace` با کد خروج ۱ و stdout خالی خاتمه یافت، خطای `database_operation_failed` را در stderr گزارش کرد و جدول نسخه‌های Migration ایجاد نشد. اجرای حافظه‌ای محلی ۱۲۸ تست موفق داشت. [PR #57](https://github.com/rosaalibaba20-creator/baios-core/pull/57) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44795842074) · [`69274b3`](https://github.com/rosaalibaba20-creator/baios-core/commit/69274b3dd513481629d23f79b4aeed20e6ac58a8).

## ۲۰ نوامبر ۲۰۲۶، خطای اتصال در ردیابی Outbox

- در آزمون قطع ساختگی اتصال PostgreSQL، فرمان `outbox-trace` با کد خروج ۱، stdout خالی و خطای `database_unavailable` در stderr خاتمه یافت. اجرای حافظه‌ای محلی ۱۲۸ تست موفق داشت. CI روی main شامل ۱۲۸ تست حافظه‌ای و ۷۰ تست PostgreSQL 16 موفق بود. [PR #56](https://github.com/rosaalibaba20-creator/baios-core/pull/56) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44795276711) · [`0d96064`](https://github.com/rosaalibaba20-creator/baios-core/commit/0d960642a7f82e55c169f315b510913cccb9fdb9).

## ۲۰ نوامبر ۲۰۲۶، ردیابی HTTP تا Outbox

- Migration ۵ شناسهٔ سروری درخواست را هم‌زمان با پیام Outbox ثبت می‌کند. بازپخش و Retry شناسهٔ آغازین را حفظ کردند و سوابق نسخهٔ ۴ و بدون دفتر Migration بعد از ارتقا خوانده شدند. آزمون محلی ۱۲۴ موفق و ۶۸ مورد PostgreSQL skip داشت. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44793045644) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44793268367) روی [`1707b44`](https://github.com/rosaalibaba20-creator/baios-core/commit/1707b442598589a5e4149f37ae02c2df685a2faf) موفق شدند. [PR #51](https://github.com/rosaalibaba20-creator/baios-core/pull/51).
- CLI خواندنی شناسهٔ رویداد، پرچم‌ها و شمار تلاش همان درخواست را در صف، Retry و تحویل برگرداند. محلی ۱۲۷ موفق و ۶۹ PostgreSQL skip بود. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44793347724) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44793576739) روی [`a2c5439`](https://github.com/rosaalibaba20-creator/baios-core/commit/a2c5439cd287047bafc2eae40cec4e4e71e5856d) موفق شدند. [PR #52](https://github.com/rosaalibaba20-creator/baios-core/pull/52).
- ردیابی همان شناسه در Dead Letter، بازصف و تحویل در Container تازه آزموده شد. محلی ۱۲۷ موفق و ۷۰ PostgreSQL skip بود. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44793643807) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44793831885) روی [`b3ce74c`](https://github.com/rosaalibaba20-creator/baios-core/commit/b3ce74cd56bee533e5a035d4e7965bafeac77a28) موفق شدند. [PR #53](https://github.com/rosaalibaba20-creator/baios-core/pull/53).
- بازیابی منطقی، پیوند درخواست اصلی و رویداد را برای پیام تحویل‌شده و معلق حفظ کرد. در مقصد، Worker فقط پیام معلق را تحویل داد و outbox-trace همان شناسه‌ها و شمار تلاش را نشان داد. محلی ۱۲۷ موفق و ۷۰ PostgreSQL skip بود. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44793890963) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44794085790) روی [`cdd3df8`](https://github.com/rosaalibaba20-creator/baios-core/commit/cdd3df8f7d5ced80aae915d92c6a3bdad6112575) موفق شدند. [PR #54](https://github.com/rosaalibaba20-creator/baios-core/pull/54).
- گام بعدی برای مرحلهٔ ۳ Domain و Application، قطعی‌شدن فرایند تجاری پایلوت و معیار قابل‌اندازه‌گیری ارزش روزانه از سوی مالک است. پس از آن، معیار پذیرش مسیر تجاری، مصرف‌کنندهٔ رویداد و دستیار A1 در همان جریان با دادهٔ ساختگی مشخص می‌شود. انتخاب دامنهٔ تجاری، معیار ارزش روزانه و اتصال واقعی مصرف‌کننده به تصمیم مالک وابسته‌اند.

## ۲۰ نوامبر ۲۰۲۶، شواهد خطای Audit PostgreSQL برای L4

- خطای واقعی ثبت تصمیم مجوز در schema آزمایشی، درخواست ایجاد را با ۵۰۳ متوقف کرد. قرارداد و Outbox نوشته نشدند. پس از رفع خطا و بازپخش، یک رویداد ثبت شد. اجرای محلی ۱۲۴ تست موفق و ۶۵ PostgreSQL skip بود. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44776419738) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44776695955) روی [`3ef97fb`](https://github.com/rosaalibaba20-creator/baios-core/commit/3ef97fb52f77cdd2574fe00d6ffb4952d978201b) هر دو job موفق شدند. [PR #47](https://github.com/rosaalibaba20-creator/baios-core/pull/47).
- خطای ثبت نتیجه پس از commit، پاسخ ۲۰۰، قرارداد، رویداد و Audit تصمیم را حفظ کرد. بازپخش پس از رفع خطا همان رویداد را باقی گذاشت و نتیجهٔ درخواست تازه ثبت شد. اجرای محلی ۱۲۴ تست موفق و ۶۶ PostgreSQL skip بود. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44776762014) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44776954226) روی [`b0190ff`](https://github.com/rosaalibaba20-creator/baios-core/commit/b0190ff6b5e598600a1bf4b784eb67023bd76b31) شامل ۱۲۴ تست حافظه‌ای و ۶۶ تست PostgreSQL 16 موفق شدند. [PR #48](https://github.com/rosaalibaba20-creator/baios-core/pull/48).
- خطای واقعی درج Outbox پس از Audit مجوز، قرارداد را Rollback کرد. Audit با ۵۰۳ ماند و پس از رفع قید، همان درخواست با یک پیام موفق شد. اجرای محلی ۱۲۴ موفق و ۶۷ PostgreSQL skip بود. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44777034553) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44777232751) روی [`402b62f`](https://github.com/rosaalibaba20-creator/baios-core/commit/402b62f8397bc82b788bc1a1375a015ecc8f34e5) هر دو job موفق شدند. [PR #49](https://github.com/rosaalibaba20-creator/baios-core/pull/49).
- گام فنی مستقل بعدی، طراحی هم‌بستگی کمینه بین شناسهٔ درخواست HTTP و شناسهٔ رویداد Outbox برای ردیابی همان کار در Retry است. معیار پذیرش، بازیابی پیوند در Container تازه و حفظ سازگاری رویدادها و رکوردهای قبلی با دادهٔ ساختگی است. مسیر تجاری به انتخاب دامنه و معیار ارزش روزانه از سوی مالک وابسته است.

## ۲۰ نوامبر ۲۰۲۶، آزمون هم‌زمانی و Retry دسته‌های محدود

- دو Worker محدود هم‌زمان، پیام قفل‌شده را نگه داشتند و بقیه را بدون تلاش تکراری تحویل دادند. اجرای محلی ۱۲۳ موفق و ۶۰ تست PostgreSQL skip داشت. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44773815792) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44773977978) روی [`a175304`](https://github.com/rosaalibaba20-creator/baios-core/commit/a175304eeca1c8c644b2aec34fa8028baa4067e4) هر دو job موفق شدند. [PR #41](https://github.com/rosaalibaba20-creator/baios-core/pull/41).
- قفل مستقیم ردیف PostgreSQL خارج از Worker، مسیر SKIP LOCKED را آزمود و دو پیام باقی‌مانده پس از آزادشدن قفل تحویل شدند. اجرای محلی ۱۲۳ موفق و ۶۱ تست PostgreSQL skip داشت. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44774058044) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44774283852) روی [`8f6ea3c`](https://github.com/rosaalibaba20-creator/baios-core/commit/8f6ea3c6fc91b18b5fcc4aed651a7e61382a0afc) هر دو job موفق شدند. [PR #42](https://github.com/rosaalibaba20-creator/baios-core/pull/42).
- شکست نخستین مصرف‌کننده در دسته، مانع تحویل دومین پیام نشد. کوشش دوباره با همان شناسه در دور بعد ثبت شد و پیام خارج از دسته تا دور بعد با شمار تلاش صفر ماند. اجرای محلی ۱۲۳ موفق و ۶۲ تست PostgreSQL skip داشت. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44774358939) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44774597754) روی [`cde0547`](https://github.com/rosaalibaba20-creator/baios-core/commit/cde05474a51f34240fa847315b6c34917b1d6037) هر دو job موفق شدند. [PR #43](https://github.com/rosaalibaba20-creator/baios-core/pull/43).
- خروجی اختیاری `--json` شمار منتخب، تحویل‌شده و تحویل‌نشده را نشان می‌دهد. PostgreSQL شمار را در حضور قفل و پس از آزادشدن آن تأیید کرد. محلی ۱۲۴ تست موفق و ۶۳ PostgreSQL skip بود. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44774680121) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44774877951) روی [`f2a6da6`](https://github.com/rosaalibaba20-creator/baios-core/commit/f2a6da6ebb42937796143cc001c05673b70e84e6) هر دو job موفق شدند. [PR #44](https://github.com/rosaalibaba20-creator/baios-core/pull/44).
- گزارش JSON صف خالی صفر برگرداند. شکست مصرف‌کننده یک تحویل‌نشده گزارش کرد و متن خام خطا در خروجی CLI ظاهر نشد و در ردیف Outbox حفظ شد. محلی ۱۲۴ تست موفق و ۶۴ PostgreSQL skip بود. [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44775119764) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44775343862) روی [`4530297`](https://github.com/rosaalibaba20-creator/baios-core/commit/4530297840e115485350c4ca5ba7167c329a498e) هر دو job موفق شدند. [PR #45](https://github.com/rosaalibaba20-creator/baios-core/pull/45).
- گام فنی مستقل بعدی، تطبیق شواهد موجود Core، EventBus و API با چهار محور L4 و شناسایی معیارهای مشخص باقی‌مانده است. مسیر تجاری همچنان به انتخاب دامنه و معیار ارزش روزانه از سوی مالک وابسته است.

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

## ۲۱ نوامبر ۲۰۲۶، سازگاری نوع‌های زمانی بیمه در Readiness

- با دفتر Migration در نسخهٔ ۶، تغییر ساختگی نوع ستون پیگیری به زمان بدون منطقهٔ زمانی قبلاً از Readiness عبور می‌کرد. تغییر فعلی در PostgreSQL 16.2 سه حالت ناسازگاری تاریخ شروع، تاریخ پایان و زمان پیگیری را با پاسخ ۵۰۳ HTTP و کد خروج ۱ CLI رد کرد. Liveness پاسخ ۲۰۰ داد.
- اجرای محلی ۲۱۸ تست موفق روی PostgreSQL 16.2 و ۱۳۲ تست موفق در مجموعهٔ حافظه‌ای داشت. ادغام آزمون بازیابی، با وجود ثبت موفق هر دو job شاخه، در بازبینی خودکار متوقف شد. اصلاح Readiness روی main با ۱۳۲ تست حافظه‌ای و ۸۶ تست PostgreSQL 16 موفق تأیید شد. [PR #73](https://github.com/rosaalibaba20-creator/baios-core/pull/73) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44820780809) · [`4fff920`](https://github.com/rosaalibaba20-creator/baios-core/commit/4fff9200e66f0f8c51119f797ff6fc1051ad8643) نتیجهٔ بازبینی و ادغام نهایی PR بازیابی در بالای همین دفتر ثبت شد. [PR #72](https://github.com/rosaalibaba20-creator/baios-core/pull/72) · [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44820065623) · [`8aa9f84`](https://github.com/rosaalibaba20-creator/baios-core/commit/8aa9f84c0dbdb29b97f51168aa1b9a26b6e2db70)

برای هر اقدام بعدی نتیجهٔ آزمون، شناسهٔ PR و کامیت، معیار پذیرش، وضعیت CI و اولین کار باقی‌مانده را ثبت کنید.

## 2026-12-18 — BAIOS-INFRA-STABILIZATION-001، مرحله ۱ (نامزد مستقل)

دو شکست PR175 در تست ساعت بیمه و فهرست migration اصلاح شدند؛ رفتار دامنه بدون تغییر. اجرای محلی روی PostgreSQL 16.2 ایزوله: 245 پاس، حافظه: 403 پاس، بدون شکست/skip. شواهد و محدودیت Chromium در [گزارش تثبیت](STABILIZATION_PR175_FA.md). **در main ادغام نشده**؛ گام بعد آزمون دفتر بودجه پایدار و CI دقیق head است.

## 2026-12-18 — BAIOS-INFRA-STABILIZATION-001، مرحله ۲ (نامزد مستقل)

دفتر بودجهٔ شمارش اجرای مأموریت و تلاش فراخوانی مدل در scope جداگانه تست و تقویت شد؛ clock DB، تراکنش مستقل fail-closed، بررسی readiness و سیم‌کشی CLI. مدل زنده خاموش و هیچ handler تازه یا استقرار تولید فعال نشد. [گزارش آزمون](STABILIZATION_PR175_FA.md) و [چک‌لیست دروازه MVP](MVP_GATE_STABILIZATION_FA.md). این نامزد هنوز main نیست؛ سیاست سقف سراسری و مدل/هزینه واقعی خارج این آزمون است.
