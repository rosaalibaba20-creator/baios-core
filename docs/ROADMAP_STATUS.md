# وضعیت اجرایی نقشهٔ راه BAIOS

## ۳۰ دسامبر ۲۰۲۶ | اقدام‌های اتاق وضعیت و کنترل زمان رزرو

در شاخهٔ `dev/l4-dashboard-lease-budget-20261230` بر پایهٔ `20bdc26` زمان اعتبار رزرو مأموریت پس از گرفتن قفل‌های لازم خوانده می‌شود. تمرین همدان کنترل پایدار بودجهٔ دستیار را از درخواست مالک تا بازیابی با ارائه‌دهندهٔ محلی ساختگی می‌سنجد. [جدول ۱۹ اقدام](L4_DASHBOARD_ACTIONS_FA.md) نتیجهٔ دو اقدام فنی، زمان‌های آزمایشگاهی و شرایط تکمیل ۱۷ اقدام باز را مشخص می‌کند.

اجرای محلی با ۵۸۵ آزمون بدون پایگاه، ۲۹۲ آزمون PostgreSQL و دو آزمون Chromium، در مجموع ۸۷۹ آزمون و ۱۶۳ زیرآزمون بدون شکست یا پرش موفق بود. هشدار سازگاری AnyIO با pytest 10 باقی است. گام بعد تعیین مقصد پایلوت، تمرین روی میزبان مجاز و بازبینی مستقل است. پذیرش L4 همچنان HOLD است.

## ۳۰ دسامبر ۲۰۲۶ | حفظ سابقهٔ اصلاح تأییدهای تمرین همدان

در شاخهٔ `dev/l4-hmd-resign-20261230` روی `93cf552`، ابزار [ثبت تمرین باشگاه](CUSTOMER_CLUB_REHEARSAL_RECORDER_FA.md) برای رصدپذیری دامنهٔ کسب‌وکار، بازنویسی ناخواستهٔ تأیید را رد می‌کند. اصلاح صریح متن، سابقهٔ همان نقش را حفظ می‌کند. تغییر شاهد یک مرحله همچنان نیازمند بررسی دوبارهٔ هر دو نقش است.

اجرای محلی با ۵۸۳ آزمون بدون پایگاه، ۲۹۰ آزمون PostgreSQL و دو آزمون Chromium، در مجموع ۸۷۵ آزمون و ۱۶۳ زیرآزمون بدون شکست یا پرش موفق بود. ۳۹ آزمون staging جداگانه نیز موفق شدند و دوباره شمرده نشده‌اند. هشدار سازگاری AnyIO با pytest 10 باقی است. گام بعدی تمرین روی میزبان مجاز و بازبینی مستقل است. پذیرش L4 همچنان HOLD است.

## ۳۰ دسامبر ۲۰۲۶ | حفظ تعداد تلاش‌های تحویل پس از بازیابی

در شاخهٔ `dev/l4-outbox-recovery-20261230` بر پایهٔ `8e41783`، آزمون `test_restore_preserves_outbox_retry_budget_and_dead_letters` در [آزمون‌های بازیابی](../tests/tests/test_postgres_restore.py) صف عمومی EventBus را در دو پایگاه مجزای PostgreSQL می‌سنجد. پس از بازیابی، یک پیام در آخرین فرصت تحویل شد، پیام دوم پس از آخرین شکست به صف پیام‌های ناموفق رفت و پیام سوم که پیش‌تر از چرخه خارج شده بود دوباره انتخاب نشد. پس از راه‌اندازی مجدد، تعداد پیام‌های انتخاب‌شده صفر بود.

اجرای محلی با ۵۸۱ آزمون بدون پایگاه، ۲۹۰ آزمون PostgreSQL و ۲ آزمون Chromium در مجموع ۸۷۳ آزمون و ۱۶۳ زیرآزمون موفق داشت. شکست و پرش صفر بود. هشدار سازگاری AnyIO با pytest 10 باقی است. شواهد به صف عمومی و مصرف‌کنندهٔ داخلی محدود است. تمرین همدان روی میزبان مجاز و بازبینی مستقل باقی است و پذیرش L4 در وضعیت HOLD است.

## ۳۰ دسامبر ۲۰۲۶ | تطبیق رویدادهای باشگاه پس از بازیابی

در شاخهٔ `dev/l4-hmd18-trace-20261230` بر پایهٔ `5ac28bc`، آزمون پیوستهٔ همدان از [پرس‌وجوی فقط‌خواندنی](../deploy/staging/hmd18_trace.sql) برای بررسی سه درخواست عضویت، خرید و مراجعه استفاده می‌کند. شناسهٔ پیام و زمان‌های رویداد و ممیزی در مبدأ، پس از بازگشایی و پس از بازیابی مقایسه می‌شوند. [راهنمای ثبت شاهد](CUSTOMER_CLUB_REHEARSAL_RECORDER_FA.md) روش اجرا روی فروشگاه ساختگی جدا را توضیح می‌دهد.

مجموعهٔ محلی با ۵۸۱ آزمون بدون پایگاه، ۲۸۹ آزمون PostgreSQL و ۲ آزمون Chromium، در مجموع ۸۷۲ آزمون و ۱۶۳ زیرآزمون بدون شکست یا پرش موفق بود. هشدار سازگاری AnyIO با pytest 10 باقی است. تحویل صف عمومی آزمون جداگانه دارد. گام بعد تطبیق روی میزبان مجاز و ثبت مشاهدهٔ انسان است. پذیرش L4 همچنان HOLD است.

## ۲۹ دسامبر ۲۰۲۶ | تطبیق خرید و گزارش بازیابی باشگاه مشتریان

در شاخهٔ `dev/l4-hmd-probe-20261229` بر پایهٔ `39f8ba3`، [تمرین HMD-16 و HMD-17](../deploy/staging/README_FA.md) تاریخچهٔ خرید ساختگی و چهار شاخص هر دو فروشگاه را در بازهٔ اصلی تهران بررسی می‌کند. اجرای `verify` به فایل مرجع محلی ساخته‌شده توسط `write` نیاز دارد. این تغییر بر API و ساختار پایگاه اثر ندارد.

در اجرای نهایی محلی، ۵۸۱ آزمون بدون پایگاه، ۲۸۹ آزمون PostgreSQL و دو آزمون Chromium بدون شکست یا پرش موفق شدند. جمع بدون تکرار ۸۷۲ آزمون اصلی و ۱۶۳ زیرآزمون است. هشدار سازگاری AnyIO با pytest 10 باقی است. گام بعد، تکرار روی میزبان مجاز و ثبت نظر فروشنده و مالک است. وضعیت L4 همچنان HOLD است.

## ۲۹ دسامبر ۲۰۲۶ | اعتبار تأییدهای تمرین باشگاه مشتریان

در شاخهٔ `dev/l4-hmd-evidence-20261229` بر پایهٔ `ea92b44`، اصلاح یا افزودن مرحلهٔ تمرین همدان پس از ثبت نظر انسانی، تأییدهای همان نسخه را با مراحلش در تاریخچه نگه می‌دارد. نظر پیشین به نسخهٔ تغییرکرده منتقل نمی‌شود. پیش از پذیرش، فروشنده و مالک باید نسخهٔ جاری را بررسی کنند. [راهنمای جلسه](CUSTOMER_CLUB_REHEARSAL_RECORDER_FA.md) به‌روز شد.

آزمون محلی با PostgreSQL 16.2 ایزوله شامل ۸۶۴ آزمون بود. اجرای جداگانهٔ بدون پایگاه ۵۷۵ آزمون را تأیید کرد و ۲۸۹ آزمون پایگاه را کنار گذاشت. با دو آزمون Chromium، در مجموع ۸۶۶ آزمون و ۱۶۱ زیرآزمون بدون شکست یا پرش گذشتند. هشدار سازگاری AnyIO با pytest 10 برقرار است. گام بعد، بازبینی فنی و تمرین مشاهده‌شده با فروشنده و مالک است. پذیرش L4 همچنان HOLD است.

## ۲۹ دسامبر ۲۰۲۶ | بازبینی و یکپارچه‌سازی [درخواست ۲۱۷](https://github.com/rosaalibaba20-creator/baios-core/pull/217)

اصلاحات بازیابی با [نسخهٔ شامل درخواست ۲۱۸](https://github.com/rosaalibaba20-creator/baios-core/commit/b0bd7f48e4add788aabe5ec1381853f8513bcb05) تطبیق یافتند. سوابق هر دو درخواست و آزمون پیوستهٔ همدان حفظ شدند. دو بازبینی فنی، کنترل مسیر فایل، جلوگیری از بازنویسی و بررسی ساختار لازم برای حذف مشخصات عضو را بهبود دادند.

در آزمون محلی نسخهٔ ترکیبی ۵۷۱ آزمون بدون پایگاه، ۲۸۹ آزمون PostgreSQL و ۲ آزمون Chromium موفق شدند. جمع بدون تکرار ۸۶۲ آزمون و ۱۶۱ زیرآزمون، بدون شکست یا پرش است. هشدار سازگاری AnyIO با pytest 10 در محیط محلی باقی است.

برای پذیرش L4 رأی مستقل انسانی، تأیید فروشگاه، بررسی حقوقی و تمرین روی میزبان مجاز همچنان لازم‌اند. ورود دادهٔ واقعی **NO-GO** است.

## ۲۹ دسامبر ۲۰۲۶ — BAIOS-MVP-L4-ACCEPTANCE-001

نامزد فنی `497a235f13560f18a456963277d82a058552bc47` از main روی `586ee2ca85553623d17db0be5e7b37e9fa21200b`. رفع باقی‌ماندن نام مشتری، تکرار اثر مصنوعی پس از شکست جزئی، اصلاح نوع‌ها و افزودن آزمون پیوستهٔ همدان. اجرای محلی pytest روی PostgreSQL 16.2 ایزوله ۸۴۲ موفق (۵۵۴ Memory و ۲۸۸ PostgreSQL)، ۱۴۵ زیرآزمون، صفر شکست و صفر ردشده داشت. دو آزمون Chromium موفق شدند. اجرای مجزای staging شامل ۱۹ unittest و ۸ pytest موفق است و به جمع یکتا افزوده نشده است. وضعیت پذیرش HOLD و تصمیم NO-GO است. گام بعدی بررسی CI و موارد باز در L4_GO_NO_GO_FA.md است.

## سوابق پیشین

## ۲۸ دسامبر ۲۰۲۶ | رفع دو ایراد بازیابی در [درخواست ۲۱۷](https://github.com/rosaalibaba20-creator/baios-core/pull/217)

در بازبینی Database، دو ایراد بازتولید و رفع شد. پاک‌سازی هم‌زمان دیگر بازیابی فایل تأییدشده را قطع نمی‌کند و تغییر ساعت سیستم باعث پذیرش اشتباه زمان بازیابی نمی‌شود. در [تمرین محلی](IMPLEMENTATION_LOG.md)، پشتیبان انتخابی ۱۰۰ فعالیت و نسخهٔ جدیدتر ۱۰۱ فعالیت را جداگانه بازیابی کردند. ۸۵۵ آزمون اصلی و ۱۵۱ زیرآزمون محلی بدون شکست یا پرش گذشتند.

[اجرای موفق قبلی](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/52309049929) مربوط به `f8c5368` است. برای DB-1 و DB-3، نتیجهٔ CI نسخهٔ اصلاح‌شده را با شناسهٔ همان کامیت ثبت کنید. بازبینی مستقل و [تمرین روی میزبان مجاز](BACKUP_RESTORE_DRILL_FA.md) باز است. وضعیت L4 همچنان **HOLD** و ورود دادهٔ واقعی **NO-GO** است.

## ۲۸ دسامبر ۲۰۲۶ | تمرین بازیابی پایگاه‌داده در شاخهٔ مستقل

در شاخهٔ `dev/l4-recovery-evidence-20261228` بر پایهٔ [`586ee2c`](https://github.com/rosaalibaba20-creator/baios-core/commit/586ee2ca85553623d17db0be5e7b37e9fa21200b) کنترل سن و صحت پشتیبان، حفظ نسخهٔ تازه هنگام پاک‌سازی و بررسی ستون‌های لازم برای حذف عضو تقویت شد. [تمرین محلی](IMPLEMENTATION_LOG.md) برابری ۱۸ جدول و جداسازی حذف تکمیل‌شده و معلق دو فروشگاه را نشان داد. ۸۵۱ آزمون اصلی به‌علاوهٔ ۲ آزمون مرورگر و ۱۵۱ زیرآزمون، بدون شکست یا پرش، محلی اجرا شدند.

گام بعد برای DB-1 و DB-3، اجرای CI روی همان نسخه پس از احراز سهمیه، بازبینی مستقل و تکرار [تمرین روی میزبان مجاز](BACKUP_RESTORE_DRILL_FA.md) است. نتیجهٔ محلی وضعیت پذیرش L4 را تغییر نمی‌دهد. استفاده از دادهٔ واقعی همچنان **HOLD / NO-GO** است.

## ۲۳ دسامبر ۲۰۲۶ (به‌روزرسانی پس از ادغام‌های #210 تا #214)؛ `main` روی `4f99016` (L4 همچنان HOLD / NO-GO)

درخواست‌های **#210 (`7d49508`)، #211 (`a5481de`)، #212 (`8d0c357`)، #213 (`dd3b42c`) و #214 (`4f99016`)** روی `main` ادغام شدند: هم‌سان‌سازی محافظ پاسخ قدیمی `ownerViewVersion` در `tenant_club_assets/club.js` (#210)، هم‌ترازسازی اسناد تا `fe18acf` (#211)، ارتقای پین‌شدهٔ `actions/upload-artifact` به `v7.0.2` / `node24` و حذف کامل هشدار deprecation (#212، [CI روی `main`: `51397987313`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51397987313))، افزودن `allow_abbrev=False` و رد UUID صفر در CLIهای نگهداری/حذف (#213، [CI روی `main`: `51398473262`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51398473262)) و افزودن همان سخت‌سازی‌ها در `mission_runner_cli.py` و `postgres_cli.py` (#214، [CI سرشاخه: `51398267546`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51398267546): `553` Memory + `145` subtest + `19` staging `unittest` + `8` staging `pytest` + `287` PostgreSQL 16 + `2` Chromium = **869 آزمون موفق + 145 subtest، صفر شکست، صفر skip، صفر annotation**). هیچ کار فنی مستقل مسدودنشده‌ای در محدودهٔ ۸ جزء MVP L4 باز نیست؛ فقط دو پیش‌نویس خارج از MVP فعلی (`#155` و `#157`) و گام‌های انسانی/حقوقی/میزبان هدف بازند. وضعیت رسمی L4 برای دادهٔ واقعی همچنان **HOLD / NO-GO** است (`۰/۳۲` محور اصلی `PASS`). درصد تازه اعلام نمی‌شود.

## ۲۳ دسامبر ۲۰۲۶ (به‌روزرسانی پس از ادغام‌های #208، #209 و #103 تا #126)؛ `main` روی `fe18acf` (L4 همچنان HOLD / NO-GO)

درخواست‌های **#208 (`ba49213`)، #209 (`1af56e5`)، #103 (`3c03539`)، #104 (`68b70ba`)، #105 (`386520a`)، #126 (`8291e3d`) و #106 (`fe18acf`)** روی `main` ادغام شدند. اجرای سبز CI روی دقیقاً `fe18acf`: [`51344366299`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51344366299) (`BAIOS tests`: `548` Memory + `145` subtest + `19` staging `unittest` + `8` staging `pytest` + `287` PostgreSQL 16 + `2` Chromium = **864 آزمون موفق + 145 subtest، صفر شکست، صفر skip**) و [`51365674424`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51365674424) (`BAIOS agent candidate staging`: `66` موفق). هم‌سان‌سازی محافظ پاسخ قدیمی `ownerViewVersion` در `tenant_club_assets/club.js` در PR `#210` باز است. وضعیت رسمی L4 برای دادهٔ واقعی همچنان **HOLD / NO-GO** است؛ از ۳۲ محور اصلی ۸ جزء، ۰ محور `PASS` است (۱۴ ردیف مصنوعی `HMD` و ۱ ردیف تاریخی `CI-BASE` در CSV فقط با نقش مصنوعی/تاریخی `PASS` دارند). گام‌های مسدودکنندهٔ دادهٔ واقعی همچنان انسانی‌اند: رأی کتبی بازبین انسان مستقل، تمرین ۱۸مرحله‌ای با فروشنده و مالک واقعی مغازه، بازبینی حقوقی متن رضایت/سیاست و تمرین بازیابی واقعی روی میزبان هدف. درصد تازه اعلام نمی‌شود.

## ۲۳ دسامبر ۲۰۲۶ (پایان چرخهٔ فنی L4)؛ تمام وظایف فنی مستقل ادغام شدند (L4 همچنان HOLD / NO-GO)

درخواست‌های **#205 تا #207** روی `main` ‏(`bc6068e`) ادغام شدند: رد UUID صفر `tenant_id` و `actor` در `OutcomeStore.__init__` (PR #205، `8a6a4ed`، [CI روی main: `51283391481`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51283391481))، هم‌ترازسازی اسناد تا #204 (PR #206، `347317d`، [CI روی main: `51284881583`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51284881583)) و رد UUID صفر `tenant_id` در `OutcomeProjection.__init__` (PR #207، `bc6068e`، CI سرشاخه [`51283668325`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51283668325): `535` Memory + `19` staging `unittest` + `8` staging `pytest` + `285` PostgreSQL 16 + `2` Chromium = **849 آزمون موفق، 0 ناموفق، 0 skip**). هیچ کار فنی مستقل و مسدودنشده‌ای در محدودهٔ ۸ جزء MVP L4 باقی نمانده است؛ تمام گام‌های باقی‌ماندهٔ ورود دادهٔ واقعی انسانی یا تصمیم مالک‌اند: رأی کتبی بازبین انسان مستقل، تمرین ۱۸مرحله‌ای با فروشنده و مالک واقعی مغازه، بازبینی حقوقی متن رضایت و سیاست نگهداری/حذف، تمرین بازیابی واقعی روی میزبان هدف و تصمیم دربارهٔ Draft PRهای قدیمی (`#128` تا `#174`). درصد تازه اعلام نمی‌شود.

## ۲۳ دسامبر ۲۰۲۶ (ادامه)؛ سخت‌سازی قرارداد، ممیزی، EventBus و آمادگی پایگاه‌داده (L4 همچنان HOLD / NO-GO)

درخواست‌های **#199 تا #204** روی `main` ‏(`abeca12`) ادغام شدند: اتصال پاک‌سازی ۱۲ماههٔ `baios_tenant_audit` به CLI واحد `audit_retention_cli.py` با `--scope {access,tenant,all}` و rollback اتمیک (PR #199، `e1b1540`)، هم‌ترازسازی اسناد L4 و `BACKUP_RESTORE_DRILL_FA.md` با ادغام‌های #192 تا #198 (PR #200، `1fe0c86`)، رد شناسهٔ `customer` خالی یا غیررشته‌ای در `Contract.__init__` با حفظ سازگاری `from_storage` (PR #201، `4a77e35`، [CI روی main: `51281224978`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51281224978))، محدودسازی `PostgresOutboxRepository.trace_request` و اعتبارسنجی `limit` در `get_pending_ids` (PR #202، `ea69e81`، [CI روی main: `51280223302`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51280223302))، بررسی `baios_tenant_audit.recorded_at` در آمادگی باشگاه scoped (PR #203، `2b38a44`، [CI روی main: `51280312488`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51280312488)) و محدودسازی `_ScopedJourneyOutbox.trace_request` (PR #204، `abeca12`، CI سرشاخه [`51280581327`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51280581327): `526` Memory + `19` staging `unittest` + `8` staging `pytest` + `285` PostgreSQL 16 + `2` Chromium، صفر skip). سخت‌سازی UUID غیرصفر در `OutcomeStore` (PR #205) در حال اجرای دوبارهٔ گام Chromium در CI است. تمام گام‌های مسدودکنندهٔ ورود دادهٔ واقعی همچنان انسانی/بیرونی‌اند: رأی کتبی بازبین انسان مستقل، تمرین ۱۸مرحله‌ای با فروشنده و مالک واقعی مغازه، بازبینی حقوقی و تمرین بازیابی روی میزبان هدف. درصد تازه اعلام نمی‌شود.

## ۲۳ دسامبر ۲۰۲۶؛ تکمیل ابزارهای سیاست نگهداری، حذف و بازیابی (L4 همچنان HOLD / NO-GO)

درخواست‌های **#192 تا #198** روی `main` ‏(`05a2925`) ادغام شدند: هم‌ترازسازی اسناد و کامنت آستانهٔ ۵ با مصوبات مالک (PR #192، `a5f0f03`)، اجرای ناشناس‌سازی درخواست حذف عضو با پیش‌فرض فقط‌نمایش و CLI ‏(PR #193، `5b69809`)، پاک‌سازی ۳۰روزهٔ پشتیبان‌ها در `backup.sh` ‏(PR #194، `c113228`)، پاک‌سازی ۱۲ماههٔ `baios_access_audit` و CLI ‏(PR #195، `f0996b3`)، بررسی ۷ جدول scoped، گزینهٔ `--require-checksum` و گزارش RTO/RPO در `restore_drill.sh` ‏(PR #196، `1977855`)، افزودن ستون `recorded_at`، ارتقای `upgrade_tenant_schema` و پاک‌سازی ۱۲ماههٔ `baios_tenant_audit` ‏(PR #197، `cf89c2a`) و ناشناس‌سازی پس از ۱۲ ماه بی‌فعالیتی و فرمان `anonymize-inactive` ‏(PR #198، `05a2925`). شاهد سبز ادغام #197: [CI `51276529157`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51276529157)؛ شاهد سرشاخهٔ #198: [CI `51206257655`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51206257655) (`485` Memory + `14` staging `unittest` + `6` staging `pytest` + `282` PostgreSQL 16 + `2` Chromium موفق، صفر skip). اتصال `baios_tenant_audit` به CLI واحد `audit_retention_cli.py` در PR #199 در جریان است. تمام گام‌های مسدودکنندهٔ ورود دادهٔ واقعی همچنان انسانی/بیرونی‌اند: رأی کتبی بازبین انسان مستقل روی ۸ جزء و ۳۲ محور، تمرین ۱۸مرحله‌ای با فروشنده و مالک واقعی مغازه، بازبینی حقوقی متن رضایت و سیاست نگهداری/حذف و تمرین بازیابی واقعی روی میزبان هدف. درصد تازه اعلام نمی‌شود.

## ۲۲ دسامبر ۲۰۲۶ (ادامهٔ چهارم)؛ هم‌ترازسازی با مصوبات مالک (L4 همچنان HOLD / NO-GO)

مصوبات رسمی مالک در [L4_HUMAN_ACTIONS_FA.md](L4_HUMAN_ACTIONS_FA.md) (PR #190، کامیت `4059f38`) و اجرای خودکار آزمون‌های `deploy/staging/` در CI (PR #191، کامیت `2e28c78`، [CI روی main: `51201910109`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51201910109): `472` Memory + `20` staging + `280` PostgreSQL 16 + `2` Chromium موفق، صفر skip) روی `main` ادغام شدند. در PR جاری کامنت کد `recommend_club_follow_up.py` (آستانهٔ رسمی تأییدشدهٔ **۵**)، `BACKUP_RESTORE_DRILL_FA.md` (اهداف **RTO ≤ ۴ ساعت** و **RPO ≤ ۲۴ ساعت**)، `L4_INDEPENDENT_REVIEW_FA.md`، `L4_ACCEPTANCE_REPORT_FA.md`، `L4_GO_NO_GO_FA.md`، `L4_ACCEPTANCE_EVIDENCE_MATRIX.csv` و `.agents/factory/RECOVERY_CHECKPOINT.md` با مصوبات رسمی هم‌تراز می‌شوند. موارد باقی‌ماندهٔ واقعی پیش از دادهٔ واقعی: رأی بازبین انسان مستقل، تمرین با فروشنده و مالک واقعی مغازه، بازبینی حقوقی متن رضایت/سیاست، تمرین بازیابی روی میزبان هدف و پیاده‌سازی اجرای حذف مطابق سیاست مصوب. درصد تازه اعلام نمی‌شود.

## ۲۲ دسامبر ۲۰۲۶ (ادامهٔ سوم)؛ L4 همچنان HOLD / NO-GO

تکمیل بررسی راه‌اندازی و پروب staging (جدول هفتم `baios_tenant_club_deletion_requests` در `start.py`، بررسی منشأ A1 و رد ۴۰۳ فروشنده در `probe.py` و تست محافظ `test_staging_schema_check.py`؛ PR #189، کامیت `73af43b`، [CI روی main: `51200457232`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51200457232) شامل `472` Memory، `280` PostgreSQL 16 و `2` Chromium موفق، صفر skip) روی `main` ادغام شد. در PR جاری آزمون‌های موجود `deploy/staging/` (`14` تست `unittest` و `6` تست `pytest` برای `backup.sh`/`restore_drill.sh`) به جاب Memory در `.github/workflows/tests.yml` متصل می‌شوند و نقطهٔ بازیابی `.agents/factory/RECOVERY_CHECKPOINT.md` و اسناد شواهد L4 با `73af43b` هم‌تراز می‌شوند. تمام گام‌های مسدودکنندهٔ L4 اکنون انسانی یا تصمیم مالک‌اند؛ درصد تازه اعلام نمی‌شود.

## ۲۲ دسامبر ۲۰۲۶ (ادامهٔ دوم)؛ L4 همچنان HOLD / NO-GO

سخت‌سازی دفاعی P2 (پالایش URI پایگاه‌داده در `sanitizer.py` و محافظت `Object.hasOwn` در هر دو رابط باشگاه؛ PR #188، کامیت `4d0546f`، [CI روی main: `51198607676`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51198607676) شامل `470` Memory، `280` PostgreSQL 16 و `2` Chromium موفق، صفر skip) روی `main` ادغام شد. در PR جاری دو اصلاح هم‌راستا در `deploy/staging/` اضافه می‌شوند: (۱) بررسی صریح جدول هفتم `baios_tenant_club_deletion_requests` در `deploy/staging/start.py` پس از ارتقا با `upgrade_tenant_club_schema`، و (۲) بررسی فقط‌خواندنی پیشنهاد A1 مالک (`X-AI-Source: rule_based` و `X-AI-Fallback-Reason: live_model_disabled`) و رد ۴۰۳ فروشنده روی پیشنهاد در `deploy/staging/probe.py` همراه با تست رگرسیون `tests/tests/test_staging_schema_check.py`. گام‌های بعدی L4 همچنان انسانی یا وابسته به تصمیم مالک‌اند؛ درصد تازه اعلام نمی‌شود.

## ۲۲ دسامبر ۲۰۲۶ (ادامه)؛ L4 همچنان HOLD / NO-GO

رابط scoped با دکمهٔ غیرمخرب ثبت درخواست حذف و تمرین مرورگر سرتاسری D01/D02/A1/HMD-16 (PR #187، کامیت `a75b811`، [CI روی main: `51197091897`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51197091897) شامل `469` Memory، `280` PostgreSQL 16 و `2` Chromium موفق، صفر skip) روی `main` ادغام شد. در PR جاری دو سخت‌سازی دفاعی P2 از ممیزی امنیتی اضافه می‌شوند: (۱) پالایش URI پایگاه‌داده (`postgres://` و `postgresql://`) در `src/core/ai_gateway/sanitizer.py` همراه با تست رگرسیون در `tests/tests/test_ai_gateway.py`، و (۲) محافظت `Object.hasOwn` پیش از خواندن `recommendations[result.reason]` در هر دو رابط باشگاه (`tenant_club_assets/club.js` و `customer_club_assets/club.js`). هیچ تغییری در رفتار مجاز، اسکیما یا مجوزها رخ نمی‌دهد؛ تمام گام‌های باقی‌ماندهٔ L4 انسانی یا وابسته به تصمیم مالک‌اند. درصد تازه اعلام نمی‌شود.

## ۲۲ دسامبر ۲۰۲۶؛ L4 همچنان HOLD / NO-GO

ثبت درخواست حذف عضو باشگاه scoped (PR #186، کامیت `dffb46e`، [CI روی main: `51028142131`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51028142131) سبز روی Memory و PostgreSQL 16) روی `main` ادغام شد. در این PR دو شکاف فنی بدون مانع بسته می‌شوند: (۱) دکمهٔ غیرمخرب «ثبت درخواست حذف» در رابط scoped (`/tenant-club`) با همان مجوز موجود `consent.withdraw` و شناسهٔ تکرارناپذیر `operation_id` اضافه می‌شود تا درخواست حذف با وضعیت `pending_owner_policy` بدون حذف داده یا تغییر رضایت قابل ثبت باشد؛ و (۲) تمرین مرورگر scoped (`tests/browser/tenant_club.cjs` و `tests/browser/customer_club_browser.py`) برای پوشش سرتاسری D01 (عضو تازهٔ هم‌روز `1/1/1/0` و عضو دارای فعالیت روز پیشین تهران `returning_members=1`)، پیشنهاد فقط‌خواندنی مالک با بررسی هدرهای `X-AI-Source: rule_based` و `X-AI-Fallback-Reason: live_model_disabled`، رد ۴۰۳ فروشنده روی پیشنهاد، ثبت درخواست حذف بدون حذف داده/تاریخچه، رد ۴۰۴ مستقیم تاریخچه پس از لغو رضایت (D02)، جداسازی دو مستأجر، راه‌اندازی دوبارهٔ فرایند API ‏(HMD-16) و دست‌نخورده‌ماندن `baios_budget_ledger` گسترش می‌یابد. گام‌های بعدی همچنان انسانی یا وابسته به تصمیم مالک‌اند: بازبینی مستقل، پذیرش انسانی فروشنده و مالک، اجرای پیوستهٔ ۱۸مرحله‌ای با نقش‌های واقعی، سیاست نگهداری/حذف سخت یا ناشناس‌سازی، تأیید آستانهٔ آمار کم‌تعداد، RTO/RPO عددی و تمرین واقعی بازیابی روی میزبان. درصد تازه اعلام نمی‌شود.

## ۲۱ دسامبر ۲۰۲۶ (ادامهٔ سوم)؛ L4 همچنان HOLD / NO-GO

سرکوب آمار کم‌تعداد در مرز خارجی دروازهٔ مدل روی `main` ادغام شد (PR #185، کامیت `38fcea9`). در این PR ثبت درخواست حذف عضو باشگاه scoped اضافه می‌شود: درخواست به‌صورت مستأجر-محدود و تکرارناپذیر با وضعیت `pending_owner_policy` ثبت و در ممیزی مستأجر و اپراتور دیده می‌شود، پیش یا پس از لغو رضایت؛ هیچ داده‌ای حذف یا ناشناس نمی‌شود و رضایت با این ثبت تغییر نمی‌کند. سیاست نگهداری، حذف سخت یا ناشناس‌سازی و اجرای درخواست همچنان تصمیم مالک‌اند و پیش از دادهٔ واقعی پایلوت باید تعیین شوند. گام‌های بعدی همچنان انسانی‌اند: بازبینی مستقل، پذیرش انسانی، تمرین پیوسته با نقش‌های واقعی، تأیید آستانهٔ آمار کم‌تعداد، RTO/RPO عددی و تمرین واقعی بازیابی روی میزبان. درصد تازه اعلام نمی‌شود.

## ۲۱ دسامبر ۲۰۲۶ (ادامهٔ دوم)؛ L4 همچنان HOLD / NO-GO

ثبت‌کنندهٔ شواهد تمرین پیوستهٔ ۱۸مرحله‌ای HMD و نخستین نوع مأموریت تولیدی فقط‌خواندنی `CLUB-FOLLOW-UP` (PR #184، ادغام `e93c4f5`) روی `main` فرود آمدند. در این PR سرکوب آمار کم‌تعداد در مرز خارجی دروازهٔ مدل اضافه می‌شود: شمارش دقیق ۱ تا ۴ عضو برگشتی وارد زمینهٔ دروازه (سطح قابل‌رسیدن به ارائه‌دهندهٔ بیرونی) نمی‌شود و با نشانگر سرکوب جایگزین می‌شود؛ صفر و شمارش ۵ به بالا دقیق می‌مانند و سطوح مالک (گزارش باشگاه، API/رابط پیشنهاد و checkpoint مأموریت) شمارش دقیق خود مالک را نگه می‌دارند. آستانهٔ ۵ پیش‌فرض مهندسی موقت است و پیش از دادهٔ واقعی پایلوت به تأیید مالک نیاز دارد. گام‌های بعدی همچنان انسانی‌اند: بازبینی مستقل، پذیرش انسانی، تمرین پیوسته با نقش‌های واقعی، سیاست نگهداری/حذف و رسیدگی به درخواست حذف، تأیید آستانهٔ آمار کم‌تعداد، RTO/RPO عددی و تمرین واقعی بازیابی روی میزبان. درصد تازه اعلام نمی‌شود.

## ۲۱ دسامبر ۲۰۲۶ (ادامه)؛ L4 همچنان HOLD / NO-GO

رابط scoped باشگاه و تاریخچهٔ فعالیت (PR #183) روی `main` ‏(`760ee07`) ادغام شد. در این PR دو گام آماده فرود می‌آیند: ابزار ثبت شواهد تمرین پیوستهٔ ۱۸مرحله‌ای HMD (ثبت انسانی، بدون صدور حکم PASS) و نخستین نوع مأموریت تولیدی فقط‌خواندنی `CLUB-FOLLOW-UP` (پیشنهاد پیگیری باشگاه scoped، بدون مدل زنده، بدون ارسال و بدون نوشتن روی دادهٔ مشتری، فقط با تأیید انسانی مستقل). گام‌های بعدی همچنان انسانی‌اند: بازبینی مستقل، پذیرش انسانی، تمرین پیوسته با نقش‌های واقعی، سیاست نگهداری/حذف، آمار کم‌تعداد، RTO/RPO عددی و تمرین واقعی بازیابی روی میزبان. درصد تازه اعلام نمی‌شود.

## ادغام‌های ۲۱ دسامبر ۲۰۲۶؛ L4 همچنان HOLD / NO-GO

روی `main` ‏(`8ac2dfc`) ادغام شد: گارد انقضای Lease ‏(PR #179، `1f9dcc5`)، D01/D02 ‏(PR #180، `cd008c7`؛ #178 بسته شد)، وضعیت صریح `no_handler` اجراکننده (PR #181، `1a86d9e`؛ هندلر تولیدی هنوز ثبت نشده) و پیامد HTTP scoped ‏(API-4)، هم‌بستگی رزرو بودجه (DB-4) و ابزار پشتیبان/تمرین بازیابی (PR #182، `8ac2dfc`). گام‌های بعدی انسانی‌اند: بازبینی مستقل، پذیرش انسانی، تمرین پیوستهٔ ۱۸مرحله‌ای، سیاست نگهداری/حذف، آمار کم‌تعداد و RTO/RPO عددی؛ تمرین واقعی بازیابی روی میزبان نیز انجام نشده است. درصد تازه اعلام نمی‌شود. سوابق پایین مربوط به نسخه‌های قبلی‌اند.

## نامزد L4، ۱۸ دسامبر ۲۰۲۶ (HOLD)

اصلاح بازیابی Core/Outbox، آمادگی API چندکسب‌وکاری و پیشنهاد A1 مالک با مرورگر و PostgreSQL آزمایشگاهی بررسی شد. جزئیات اجرا و محدودیت در [گزارش L4](L4_ACCEPTANCE_REPORT_FA.md) است. مرحلهٔ بعد: تکمیل رابط scoped، رصدپذیری درخواست و بررسی انسانی و مستقل. ۴۱٫۱٪ و ۵۳٫۶٪ امتیازهای تاریخی باقی می‌مانند؛ درصد تازه اعلام نشد.

[اهداف محصول و نقشهٔ اجرای بازنگری‌شده](PRODUCT_ROADMAP_FA.md) مرجع ترتیب و معیار تحویل است. این دفتر، شواهد اجرا و تغییر امتیاز تاریخی را ثبت می‌کند.

نسخهٔ آزمایشی باشگاه مشتریان با عضویت، ثبت فعالیت، گزارش و آزمون Chromium در `main` ادغام شد. [PR #98](https://github.com/rosaalibaba20-creator/baios-core/pull/98) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/45979128136)

## یکپارچه‌سازی هسته (`PR #171`)، موتور مأموریت‌ها (`PR #170` ادغام‌شده در `main`) و اجراکننده/زمان‌بند (`AG-BAIOS-006`)

- **ادغام هسته و موتور مأموریت‌ها در `main`:** بستهٔ یکپارچهٔ `PR #171` (`3628252`) و پایهٔ موتور مأموریت‌های حاکمیتی `PR #170` (`1f697a9699006d6ee6494adeebfba799e917f202`، [CI روی main: `47889619959`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47889619959)) در `main` ادغام شدند.
- **اجراکنندهٔ محدود، زمان‌بند و پیوند بودجه (`AG-BAIOS-006` روی `antigravity/mission-ag-baios-006`):** `MissionSchedule`، `MissionExecutionBudget`، `GovernedMissionRunner`، `MissionSchedulerService`، جدول opt-in `baios_tenant_mission_schedules`، پیوند بودجه/تله‌متری با `AIGateway` (`live_model_enabled=False`)، CLI `bootstrap.mission_runner_cli` و آزمون بازیابی منطقی زمان‌بند اضافه شدند. پایش و عملیات ۲۴/۷ پیوسته مستلزم استقرار میزبان و پایش عملیاتی است و در محیط توسعه ادعا نمی‌شود. امتیاز رسمی `main` همچنان مطابق ممیزی رسمی پیشین باقی می‌ماند تا شواهد L4/پایلوت با تصمیم مالک ثبت شوند.

## MVP رسمی

در EventBus، پیام با شمار تلاش منفی در گروه `stalled` می‌ماند و Worker آن را از انتخاب دسته‌ای و پردازش مستقیم کنار می‌گذارد. آزمون PostgreSQL تأیید کرد ظرفیت دستهٔ محدود به پیام سالم می‌رسد.

| جزء | شواهد فعلی | شرط بعدی |
| --- | --- | --- |
| Core | `src/bootstrap`، Unit of Work، مسیر ثبت قرارداد، تست خطا و CI | قراردادهای مشترک، اجرای مسیر اصلی و پوشش خطاها و رصدپذیری در دروازهٔ MVP |
| EventBus | `src/core/event_bus`، Dispatcher، Outbox، Retry و Dead Letter، شناسهٔ مشترک رویداد | دستهٔ محدود در حضور قفل Worker، قفل ردیف و شکست مصرف‌کننده آزموده شد. [PR #41](https://github.com/rosaalibaba20-creator/baios-core/pull/41) · [PR #42](https://github.com/rosaalibaba20-creator/baios-core/pull/42) · [PR #43](https://github.com/rosaalibaba20-creator/baios-core/pull/43) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44774597754). قرارداد Retry با اثر ساختگی تأیید شد. اعتبارسنجی اتصال ارائه‌دهندهٔ واقعی منوط به تصمیم پایلوت است. فرمان‌های CLI، وضعیت، فهرست محدود و بازگرداندن یک پیام واجد شرایط به صف را ارائه می‌کنند. |
| Contract Sandbox | `src/domains/contracts` و `src/application`، CLI ایجاد و خواندن، خطاهای کاربردی، جلوگیری از ثبت تکراری، Rollback و Outbox | بررسی چهار محور دروازهٔ MVP و مسیر HTTP در مرحلهٔ API |
| یک دامنهٔ تجاری | باشگاه مشتریان یک فروشگاه به‌عنوان اولویت انتخاب شد. عضویت با رضایت، جست‌وجو، ثبت تراکنشی فعالیت و گزارش مختص مالک پیاده شد. | رابط فارسی فروشنده و گزارش مالک برای تمرین آزمایشی آماده‌اند. پذیرش میدانی با تصمیم مالک باز است. |
| API | FastAPI ایجاد و خواندن Sandbox، هویت مستقل کاربر و سرویس، مجوز نقش و Audit پایدار تصمیم و نتیجهٔ HTTP | شواهد مسیر یکپارچه در CI و ارزیابی همهٔ معیارهای دروازهٔ MVP |
| Database | PostgreSQL واقعی، مخزن داده و Migrationهای نسخهٔ ۱ تا ۸ از دستور `init-db` | بازیابی منطقی آزمایشگاهی از دیتابیس خالی تأیید شد. معیارهای بازیابی عملیاتی در ADR-072 پیگیری می‌شوند. ناسازگاری نوع سه ستون زمانی در Readiness روی main آزموده شد. [PR #73](https://github.com/rosaalibaba20-creator/baios-core/pull/73) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44820780809) · [`4fff920`](https://github.com/rosaalibaba20-creator/baios-core/commit/4fff9200e66f0f8c51119f797ff6fc1051ad8643) |
| یک AI Assistant ساده | پیشنهاد قاعده‌محور مالک باشگاه، شمار اعضای برگشتی را با بازهٔ قبلی هم‌اندازه مقایسه می‌کند و دلیل یا کمبود داده را در API و رابط نشان می‌دهد. مسیر دارای Audit مستقل است. پیشنهاد پیگیری قرارداد و بیمه نیز برقرار است. در شاخهٔ یکپارچهٔ `integration/m85-antigravity-core` (PR #171)، لایهٔ `src/core/ai_gateway` (سیاست fail-closed، پالایش PII/اسرار، بودجهٔ پنجره‌ای، fallback قطعی، Audit بدون دادهٔ خام و ارزیابی نمونه‌های ساختگی) به `Container` و هر سه مسیر A1 (`/v1/customer-club/recommendation`، `/v1/contracts/recommendations` و `/v1/insurance/renewals`) متصل شد. | سنجش پیشنهاد باشگاه با مالک و بازبینی نهایی پیش از ادغام PR #171 در `main` |
| یک Daily Value Feature | گزارش اعضای جدید، خرید، مراجعه و اعضای برگشتی باشگاه در بازهٔ روز تهران. | پذیرش گزارش توسط صاحب فروشگاه در پایلوت |

دروازهٔ تکمیل MVP، شواهد هم‌زمان L4 برای هر هشت جزء است. وضعیت ردیف‌ها به پوشش موجود اشاره دارد. صحت، رویدادمحوری، امنیت و رصدپذیری باید هنگام بررسی دروازه تأیید شوند.

پوشش آزمایشگاهی مرز رضایت باشگاه شامل ثبت Audit برای پاسخ ۴۲۲ و عدم ایجاد عضو یا پیام Outbox برای ثبت ردشده است. ثبت شواهد رضایت و پذیرش میدانیِ فروشنده و مالک جداگانه پیگیری می‌شوند. آزمون مرورگر پاک شدن رضایتِ فرم هنگام تغییر شماره یا کلید فروشنده و عدم ارسال ثبت بدون رضایت تازه را پوشش می‌دهد.

## اولین اقدام باز

[راهنمای تمرین باشگاه](CUSTOMER_CLUB_PILOT_RUNBOOK_FA.md) بازیابی را از ثبت HTTP تا Readiness، Audit و تحویل Outbox قابل تکرار می‌کند. پذیرش فروشنده و مالک، آستانه‌ها و اتصال هشدار به محیط هدف بازند.

اولویت پایلوت، باشگاه مشتریان یک فروشگاه است. پذیرش میدانی به معرفی فروشگاه، تعیین مسئول و اجازهٔ کار با دادهٔ واقعی نیاز دارد. بازیابی عضویت، سابقه و پیام معلق و چرخهٔ هشدار، خطای بررسی و رفع هشدار در PostgreSQL آزمایشی بررسی شده‌اند. اتصال پایش به محیط عملیاتی و تعیین آستانه‌های آن باز است.

پایش Outbox هنگام قفل انحصاری جدول با کد ۱ خاتمه می‌یابد و پس از آزادشدن قفل، وضعیت صف را دوباره گزارش می‌کند. اتصال فرمان پایش به محیط استقرار و تعیین آستانه‌های عملیاتی همچنان باقی است.

پایش Outbox آستانه‌های جداگانه برای عمر پیام، شمار Dead Letter و شمار پیام متوقف دارد. ابزار مقایسهٔ بیمه از شمارش‌های تجمیعی استفاده می‌کند و اگر وضعیت پیگیری تاریخی نامعلوم باشد، اختلاف را گزارش نمی‌کند. انتخاب آستانه و اتصال پایش در محیط استقرار و تأیید پوشش خط مبنای واقعی باقی است.

هشدار Outbox، رفع هشدار پس از اجرای Worker و خطای بررسی دیتابیس از طریق فرایندهای مستقل CLI در PostgreSQL آزمایشی بررسی شدند. اتصال به پایش محیط استقرار و انتخاب آستانهٔ عملیاتی باقی است.

بررسی آستانهٔ عمر پیام Outbox به CLI اضافه شد و در صف خالی، زیر آستانه و روی مرز آستانه در PostgreSQL آزمایش شد. انتخاب آستانهٔ عملیاتی و اتصال آن به سامانهٔ پایش محیط استقرار باقی است.

در پایش Worker، فرمان `outbox-status --include-oldest` زمان ایجاد قدیمی‌ترین پیام آماده یا نیازمند تلاش دوباره را همراه شمارنده‌های صف نشان می‌دهد. تعریف آستانه و بررسی هشدار در محیط استقرار باقی است.

در مسیر عملیات و بازیابی (ADR-072)، شکست مرحلهٔ ساخت ایندکس در یک بازیابی آزمایشی به بازگشت کل تراکنش انجامید. بازیابی مجدد با همان آرشیو و پردازش پیام معلق نیز آزموده شد. ارزیابی بازیابی در محیط استقرار و تعیین اهداف زمان بازیابی و از‌دست‌رفتن داده باقی است.

تمرین آزمایشگاهی پایلوت بیمه، صف روز انقضا، کنترل هویت، تأیید و بازپخش، Audit، Outbox و گزارش روز بسته را در یک مسیر HTTP و CLI می‌آزماید. گام میدانی تأیید پوشش منبع خط مبنا و تصمیم مالک دربارهٔ اجرای پایلوت است. [روش اجرا](../README.md)

برای رصدپذیری MVP، خلاصهٔ Audit از طریق CLI و همان شناسهٔ پاسخ قابل دریافت است. گام باز پایلوت همچنان تأیید پوشش منبع خط مبناست.

Readiness برای EventBus نوع `jsonb` ستون Payload را در فرادادهٔ PostgreSQL بررسی می‌کند. ناهماهنگی با دفتر Migration کامل در HTTP و CLI آزمایش شد.

ثبت Retry در EventBus با خطای مصرف‌کنندهٔ حاوی NUL در PostgreSQL آزمایشی تأیید شد. Worker پیام بعدی دسته را تحویل داد و پیام ناموفق در دور بعد بازیابی شد. آزمون اثر ارائه‌دهندهٔ واقعی همچنان به تصمیم پایلوت وابسته است.

برای محور رصدپذیری MVP، خطاهای PostgreSQL در خواندن قرارداد، پیشنهاد A1 و گزارش تمدید با شناسهٔ مشترک پاسخ، Audit و لاگ در PostgreSQL آزمایشی بررسی شدند. اقدام میدانی بعدی تأیید پوشش منبع خط مبناست.

API کسب‌وکار سیاست `Cache-Control: no-store` را برای پاسخ‌های مسیر `/v1/` اعمال می‌کند. آزمون HTTP آن روی ثبت و خواندن قرارداد، فهرست تمدید و پاسخ‌های خطا موفق بود. گام میدانی به تأیید پوشش خط مبنا وابسته است.

Readiness در API و CLI نوع متنی شناسهٔ بیمه‌نامه و تأییدکننده و الزامی‌بودن هر دو تاریخ بیمه‌نامه را بررسی می‌کند. چهار آزمون با Migration ۶ در PostgreSQL 16.2 تأیید شدند. امتیاز اجرایی ۱۴ مرحله ۵۳٫۶٪ باقی است. اقدام میدانی باز، تأیید پوشش منبع خط مبنا با مسئول پیگیری است.

در `main`، سه حالت ناسازگاری کلید `policy_id` در Readiness API و CLI رد می‌شوند. [PR #77](https://github.com/rosaalibaba20-creator/baios-core/pull/77) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44870965276)

آزمون شکست commit هنگام تأیید تمدید، حفظ Audit، بازگشت تغییر بیمه‌نامه، پیگیری موفق پس از رفع خطا و ثبت یک پیام Outbox را روی PostgreSQL 16.2 آزمایشی بررسی کرد. گام میدانی همچنان تأیید منبع و پوشش خط مبنا با مسئول پیگیری است.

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

مالک فرایند پیگیری تمدید بیمه‌نامه و شاخص درصد پیگیری پیش از انقضا را تأیید کرد. گزارش بازه‌ای با دادهٔ ساختگی آزموده شد. گام بعدی، تأیید پوشش سوابق خط مبنا و سنجش ارزش با مسئول پیگیری است. استقرار، دادهٔ واقعی و اتصال ارائه‌دهندهٔ بیرونی به تأیید جداگانه نیاز دارند.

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
| ۳. Domain و Application | ۱۰۰ | ایجاد، خواندن، بازپخش و خطاهای Sandbox از CLI و HTTP آزموده شدند. فرایند تجاری منتخب با ثبت بیمه‌نامه، فهرست بازهٔ تمدید و تأیید انسانی از API اجرا شد. هر دو job شاخهٔ main با ۱۳۰ تست حافظه‌ای و ۸۱ تست PostgreSQL 16 موفق شدند. [PR #69](https://github.com/rosaalibaba20-creator/baios-core/pull/69) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44812139094) · [`48e9d45`](https://github.com/rosaalibaba20-creator/baios-core/commit/48e9d455345d40a747d81bc7d1b4758f43e06bbd) |
| ۴. PostgreSQL و Migration | ۱۰۰ | نصب خالی، ارتقای رکوردهای موجود، Rollback و رقابت اجراکنندگان آزموده شدند. بازیابی منطقی قرارداد، Audit، Migration و وضعیت تحویل در مقصد خالی تأیید شد. [PR #18](https://github.com/rosaalibaba20-creator/baios-core/pull/18) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44708329790) · [PR #6](https://github.com/rosaalibaba20-creator/baios-core/pull/6) · [PR #13](https://github.com/rosaalibaba20-creator/baios-core/pull/13). |
| ۵. Event System | ۷۵ | مسیر قرارداد تا Outbox، Retry، Idempotency و Dead Letter در CI آزموده شد. `outbox-status` شمارش وضعیت دارد. بازیابی وضعیت تحویل تأیید شد. اثر ساختگیِ ثبت‌شده مستقل، در Retry با همان شناسه تکرار نشد. بازصف‌کردن با شناسهٔ ثابت، فهرست بدون محتوا و خطا و حفظ یک اثر ساختگی بعد از Dead Letter تأیید شدند. [PR #26](https://github.com/rosaalibaba20-creator/baios-core/pull/26) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44746010038). اتصال واقعی باز است. [PR #24](https://github.com/rosaalibaba20-creator/baios-core/pull/24) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44745418924) · [PR #25](https://github.com/rosaalibaba20-creator/baios-core/pull/25) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44745717658). [PR #20](https://github.com/rosaalibaba20-creator/baios-core/pull/20) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44743347114). [PR #18](https://github.com/rosaalibaba20-creator/baios-core/pull/18). [PR #1](https://github.com/rosaalibaba20-creator/baios-core/pull/1) · [PR #7](https://github.com/rosaalibaba20-creator/baios-core/pull/7). |
| ۶. API و کنترل دسترسی | ۷۵ | ایجاد و خواندن، ۴۰۱/۴۰۳، هویت و لغو، ثبت تصمیم و خطای Audit آزموده شدند. نتیجهٔ HTTP به همان شناسهٔ ردیابی پیوند می‌خورد. مسیر یکپارچهٔ چهار محور در [PR #16](https://github.com/rosaalibaba20-creator/baios-core/pull/16) آزموده شد. معیارهای باز در جدول MVP و دروازه آمده‌اند. [PR #11](https://github.com/rosaalibaba20-creator/baios-core/pull/11) · [PR #13](https://github.com/rosaalibaba20-creator/baios-core/pull/13) · [PR #15](https://github.com/rosaalibaba20-creator/baios-core/pull/15). |
| ۷. Workflow و تأیید انسانی | ۵۰ | مسیر اصلی تأیید انسانی برای تمدید بیمه‌نامه با رد نقش خواننده و هویت سرویس، بازپخش، رقابت و بازگشت تراکنش آزموده شد. گردش‌کار عمومی بعد از دروازهٔ MVP ارزیابی می‌شود. [PR #69](https://github.com/rosaalibaba20-creator/baios-core/pull/69) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44812139094) · [`48e9d45`](https://github.com/rosaalibaba20-creator/baios-core/commit/48e9d455345d40a747d81bc7d1b4758f43e06bbd) |
| ۸. AI | ۵۰ | پیشنهاد خواندنی A1 برای Sandbox و بیمه‌نامه با علت و فاصلهٔ روزانه در کد ادغام شده است. در پایلوت ساختگی، پیشنهاد در مرزهای زمانی آزموده شد و پس از تأیید انسانی از فهرست حذف شد. ارزیابی پیشنهاد با مسئول پیگیری باز است. [PR #69](https://github.com/rosaalibaba20-creator/baios-core/pull/69) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44812139094) · [`48e9d45`](https://github.com/rosaalibaba20-creator/baios-core/commit/48e9d455345d40a747d81bc7d1b4758f43e06bbd) · [بازیابی A1](https://github.com/rosaalibaba20-creator/baios-core/pull/61) |
| ۹. Agent | ۰ | اجرای Agent در درخت مبنا یافت نشد. |
| ۱۰. Domain Pack | ۷۵ | فرایند سرتاسری دامنهٔ بیمه، کنترل دسترسی، خطای Outbox، رقابت و ارتقا از Migration ۵ در CI سبز آزموده شدند. گزارش بازهٔ پایان‌یافته با مرز نیمه‌شب تهران تأیید شد. ارزیابی فرایند با مسئول پیگیری باز است. [PR #69](https://github.com/rosaalibaba20-creator/baios-core/pull/69) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44812139094) · [`48e9d45`](https://github.com/rosaalibaba20-creator/baios-core/commit/48e9d455345d40a747d81bc7d1b4758f43e06bbd) · [PR #70](https://github.com/rosaalibaba20-creator/baios-core/pull/70) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44817178729) · [`1563ac5`](https://github.com/rosaalibaba20-creator/baios-core/commit/1563ac54bbc352f18b504355ccb7a10f8d6a949b) |
| ۱۱. Automation | ۰ | فهرست روزانه و گزارش بیمه با درخواست HTTP تولید می‌شوند. اجرای خودکار قابلیت ارزش روزانه هنوز ادغام نشده است. |
| ۱۲. داشبورد | ۰ | فرم فارسی و گزارش چهار شمارندهٔ باشگاه پیاده شده‌اند. داشبورد عمومی نقشهٔ راه هنوز ارزیابی نشده است. |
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

پس از انتخاب و اجرای جریان تجاری در [PR #69](https://github.com/rosaalibaba20-creator/baios-core/pull/69) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44812139094) · [`48e9d45`](https://github.com/rosaalibaba20-creator/baios-core/commit/48e9d455345d40a747d81bc7d1b4758f43e06bbd)، مرحلهٔ ۳ به ۱۰۰ رسید. مرحلهٔ ۷ به ۵۰، مرحلهٔ ۸ به ۵۰ و مرحلهٔ ۱۰ به ۷۵ رسیدند. با شواهد [PR #70](https://github.com/rosaalibaba20-creator/baios-core/pull/70) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44817178729) · [`1563ac5`](https://github.com/rosaalibaba20-creator/baios-core/commit/1563ac54bbc352f18b504355ccb7a10f8d6a949b)، برآورد ۱۴ مرحله با وزن برابر **۵۳٫۶٪** (۷۵۰ از ۱۴۰۰) و تغییر نسبت به گزارش قبلی **۱۲٫۵ واحد درصد** است. مراحل ۹، ۱۱ و ۱۲ هرکدام ۰ هستند. سنجش میدانی و دروازهٔ L4 هشت‌جزئی بازند.

مسیر ثبت و تأیید بیمه‌نامه از API تا گزارش پس از نیمه‌شب تهران با دادهٔ ساختگی در main آزموده شد. گزارش یک تأیید از دو انقضا را نشان داد و Audit گزارش و شناسهٔ درخواست Outbox بررسی شدند. CI شامل ۱۳۲ تست حافظه‌ای و ۸۳ تست PostgreSQL 16 موفق بود. [PR #71](https://github.com/rosaalibaba20-creator/baios-core/pull/71) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44819576209) · [`b886523`](https://github.com/rosaalibaba20-creator/baios-core/commit/b8865238478d8428b7cf07564d9afb36ac05cfe1)

پس از بازیابی PostgreSQL در دیتابیس آزمایشی خالی، گزارش یک پیگیری به‌موقع از دو انقضا را نشان داد. Audit تاریخی و شناسهٔ رویداد حفظ شد و Worker پیام را یک بار تحویل داد. امتیاز اجرایی **۵۳٫۶٪** (۷۵۰ از ۱۴۰۰) باقی ماند. دروازهٔ L4 هشت‌جزئی باز است. گام بعدی، تأیید پوشش تاریخ انقضا و سوابق پیگیری خط مبنا با مسئول پیگیری و تصمیم مالک دربارهٔ دادهٔ مجاز و اجرای پایلوت است. [PR #72](https://github.com/rosaalibaba20-creator/baios-core/pull/72) · [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44821090092) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44837784208) · [`acb4757`](https://github.com/rosaalibaba20-creator/baios-core/commit/acb475757b2570998efe55925fbd8cd09109c606)

در PostgreSQL 16 آزمایشی، افزودن ستون اختیاری پس از ثبت بیمه‌نامه قبلاً نگاشت رکورد را با خطا متوقف می‌کرد. با انتخاب ستون‌های صریح، ثبت مجدد، فهرست روزانه، تأیید، بازپخش و ثبت یک رویداد Outbox موفق شدند. امتیاز اجرایی ۱۴ مرحله **۵۳٫۶٪** (۷۵۰ از ۱۴۰۰) و تغییر نسبت به گزارش قبلی **۰ واحد درصد** است. دروازهٔ L4 هشت‌جزئی باز است. مسئول پیگیری پوشش تاریخ انقضا و زمان پیگیری را در منبع مجاز خط مبنا تأیید کند. تصمیم دربارهٔ منبع، روش محاسبهٔ خط مبنا و اجرای پایلوت با مالک است. [PR #75](https://github.com/rosaalibaba20-creator/baios-core/pull/75) · [CI شاخهٔ PR](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44844353298) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44844505369) · [`9636132`](https://github.com/rosaalibaba20-creator/baios-core/commit/96361326396269beddb2f15bb05aafc9cb2a8078)

## تثبیت زیرساخت — 2026-12-18 (نامزد، نه وضعیت main)

[مرحله ۱](STABILIZATION_PR175_FA.md): رفع دو شکست PR175 با 403 تست حافظه و 245 تست PostgreSQL محلی موفق، صفر شکست/skip. هنوز دروازهٔ L4 و استقرار واقعی باز است؛ امتیاز رسمی جدید محاسبه نشده. مرحله ۲ آزمون رزرو بودجهٔ پایدار و بررسی سیم‌کشی کنترل‌شده است.

[مرحله ۲](STABILIZATION_PR175_FA.md): دفتر پایدار شمارش tenant/scope، fail-closed و readiness در نامزد مستقل؛ مدل زنده خاموش. [گیت MVP](MVP_GATE_STABILIZATION_FA.md) در وضعیت HOLD. تطبیق امتیاز تاریخی: 575/1400 پس از PR63 = 41.1% و 750/1400 پس از PR69/70 = 53.6%؛ مجموع ۱۴ ردیف جدول فعلی 750 است؛ امتیاز جدید اعلام نشده است.
