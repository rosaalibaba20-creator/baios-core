# اتاق فرمان BAIOS MISSION 50

این دفتر ثبت افزایشی است. ردیف‌های قدیمی حذف یا بازنویسی نمی‌شوند؛ نتیجهٔ تازه با زمان و SHA جدید اضافه می‌شود.

## ۲۰۲۶-۱۲-۰۳، شروع M50-B01

مبنای آزمون استقلال: Core `82e17e0881ef7a1d8114281f4f8babe7a77a6574` و AI Team `27243e84d9f00fb7395a8eec103f3150a97fd94e`. هیچ‌یک تغییر نکردند. اجرای محصول و شواهد Watchdog جای اجرای `schedule` را نمی‌گیرند.

امتیاز رسمی: ۴۱٫۱٪ (۵۷۵÷۱۴=۴۱٫۰۷٪)، هدف ۵۰٪. دادهٔ آزمایشی، CI یا Draft امتیاز رسمی را خودکار تغییر نمی‌دهند. خرید اعتبار و مصرف SOL جدید در این نوبت: صفر؛ هزینهٔ واقعی صورتحساب GitHub مشاهده نشده است.

| مأموریت | وضعیت | وابستگی و معیار پذیرش |
| --- | --- | --- |
| M50-B01 | CI_RUNNING | CI روی رأس هر بسته و آماده‌بودن پوشش پایدار هدف‌های آزمایشگاهی. شاهد زنده روی هدف آزمایشگاهی بعد از انتشار لازم است، نه برای آمادگی Draft. |
| M50-B02 | PLANNED | B01؛ هویت سمت سرور، Tenant Context و RBAC با Deny by Default در لایهٔ Application. |
| M50-B03 | PLANNED | B02؛ PostgreSQL ایزوله برای دو Tenant، Repository/Outbox/Audit و Migration بازگشت‌پذیر. |
| M50-B04 | PLANNED | B03؛ باشگاه مشتریان آزمایشی با رضایت، اختیار نقش، گزارش و Audit. |
| M50-B05 | PLANNED | B04؛ گردش امن ورودی ساختگی تا Ledger/Outcome Contract با Rollback/Replay. |
| M50-B06 | PLANNED | B05؛ بازیابی Outbox بدون حذف پیام یا اثر تکراری در سناریوهای آزموده‌شده. |
| M50-B07 | PLANNED | B06؛ گردش کار پایدار از درخواست تا تأیید، اجرا و Audit، قابل بازیابی بعد از Restart. |
| M50-B08 | PLANNED | B07؛ سناریوی سرتاسری ساختگی و آزمون جداسازی و مجوزها. |
| M50-B09 | PLANNED | B08؛ ممیزی، محاسبهٔ مدل ۱۴ مرحله‌ای و گزارش هدف ۵۰٪. |

### شواهد بازبینی‌شدهٔ CI پیش از تغییر جدید PR #145

| PR | شاخهٔ فرزند | SHA فرزند | GitHub Actions | حافظه | PostgreSQL | Chromium | ناموفق |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| [#120](https://github.com/rosaalibaba20-creator/baios-core/pull/120) | `lab/in05-outcome-integration` | `60c68d61dc4250dee0be268b2912071c4e76d61d` | [46993885073](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/46993885073) | 169 | 192 | 1 | ۰ |
| [#121](https://github.com/rosaalibaba20-creator/baios-core/pull/121) | `lab/in08-data-translator` | `12fe6d9c1a7b20824fb3d8fdd421d87ad7e39c91` | [46738904623](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/46738904623) | 173 | 135 | 1 | ۰ |
| [#136](https://github.com/rosaalibaba20-creator/baios-core/pull/136) | `mission50/01-tenant-context` | `bd424b539070ac4d13e26d8889b39c0e13c59f1f` | [47069212543](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47069212543) | 177 | 130 | 1 | ۰ |
| [#137](https://github.com/rosaalibaba20-creator/baios-core/pull/137) | `mission50/02-role-policy` | `a8ddeb80e0a28a6e9c8b89062208be96e0aa0391` | [47069377482](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47069377482) | 183 | 130 | 1 | ۰ |
| [#138](https://github.com/rosaalibaba20-creator/baios-core/pull/138) | `mission50/03-tenant-isolation` | `2279dcf4b2c52a7654cfa6e0c69e98150c02cbc8` | [47069503353](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47069503353) | 176 | 130 | 1 | ۰ |
| [#139](https://github.com/rosaalibaba20-creator/baios-core/pull/139) | `mission50/04-shared-kernel` | `7720fdbdedd807cd49856376d0f87b1416bcd2be` | [47069645084](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47069645084) | 176 | 130 | 1 | ۰ |
| [#140](https://github.com/rosaalibaba20-creator/baios-core/pull/140) | `mission50/05-in05-security` | `c99acd7ca8bf8b0c4c00c233089cd4539d26a3de` | [47070965778](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47070965778) | 172 | 192 | 1 | ۰ |
| [#141](https://github.com/rosaalibaba20-creator/baios-core/pull/141) | `mission50/06-in08-security` | `b5e795bd8bc40a03354ce1788b181619314ec35b` | [47070980066](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47070980066) | 179 | 135 | 1 | ۰ |
| [#142](https://github.com/rosaalibaba20-creator/baios-core/pull/142) | `mission50/07-outbox-guard` | `4b8795b2a821d464dbec0d2517f9794d3bf35b69` | [47070110187](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47070110187) | 180 | 130 | 1 | ۰ |
| [#143](https://github.com/rosaalibaba20-creator/baios-core/pull/143) | `mission50/08-workflow-state` | `db8aacab902944b43cba4a809a30564b233a73c4` | [47070243875](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47070243875) | 219 | 130 | 1 | ۰ |
| [#144](https://github.com/rosaalibaba20-creator/baios-core/pull/144) | `mission50/09-club-history` | `280aac5cdc90f3890f319bd4ecb7046ebe4dbb70` | [47070425764](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47070425764) | 178 | 130 | 1 | ۰ |
| [#145](https://github.com/rosaalibaba20-creator/baios-core/pull/145) | `mission50/b01-stacked-ci` | `d7afe466a8165d2f6f1cc174b843f1689d171c0a` | [47070571752](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47070571752) | 168 | 130 | 1 | ۰ |

هر سه مسیر CI در GitHub موفق بودند. #140 و #141 اکنون به `main` هدف گرفته‌اند و ردیف‌های بالا برای همان اجراهاست، نه شاهد روی شاخهٔ آزمایشگاهی.

### checkpoint پوشش پایدار

- Draft [PR #145](https://github.com/rosaalibaba20-creator/baios-core/pull/145) روی `36ae987e5008170536e202dc5d42ad076aa3be45` پوشش رویداد ویرایش و تغییر هدف را اضافه کرد. تست ساختاری YAML، سه هدف مجاز، نبود `pull_request_target`، ثابت‌ماندن jobها، مجوز فقط خواندن و `persist-credentials: false` را بررسی کرد.
- مانع عملیاتی: پوشش جدید هنوز در `main` و شاخه‌های آزمایشگاهی مستقر نیست؛ این قفل آگاهانه حفظ شد. معیار پذیرش طراحی از فعال‌سازی عملیاتی جداست.
- اقدام بعد: نتیجهٔ CI رأس جدید #145 را ثبت کنید، بازبینی طرح و محدودیت انتشار را مستند کنید و پس از احراز آمادگی B01 بدون تغییر main مأموریت B02 را در Draft آغاز کنید.

## ۲۰۲۶-۱۲-۰۳، پذیرش B01 و شروع B02

- **B01: ACCEPTED در محدودهٔ آمادگی CI.** [ران 47072328027](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47072328027) روی `36ae987e5008170536e202dc5d42ad076aa3be45`: حافظه ۱۶۸، PostgreSQL بدون Skip ۱۳۰، Chromium یک، جمع ۲۹۹ موفق و صفر ناموفق. شاهد تمام بسته‌های دیگر طبق جدول بدون تغییر است.
- بازبینی امنیتی: هیچ job یا مجوز اجرایی جدیدی اضافه نشده، `pull_request_target` استفاده نشده، checkout اعتبار را حفظ نمی‌کند. تغییر فقط بازهٔ شاخه‌های هدف و رخدادهای PR است.
- انتشار عملیاتی پوشش در شاخه‌های هدف **BLOCKED با قفل main**؛ استقرار، تغییر هدف واقعی #140/#141 و اثبات trigger زنده بعد از قفل. این مانع، پیاده‌سازی Draft B02 را متوقف نمی‌کند.
- **B02: IN_PROGRESS.** اجزای #136، #137 و #138 را در شاخهٔ یکپارچه‌سازی مستقل به احراز هویت Sandbox و لایهٔ Application متصل کنید. منبع Tenant فقط پیکربندی سمت سرور؛ هویت Tenantدار به داده‌های مسیر قدیمی و بدون Scope دسترسی ندارد. جداکردن PostgreSQL محصول، مأموریت B03 است.
- پیشرفت رسمی ۴۱٫۱٪ بدون تغییر. صرف بازبینی CI به‌معنای قابلیت عملیاتی محصول نیست.

### B02: Draft و شروع CI

- [PR #146](https://github.com/rosaalibaba20-creator/baios-core/pull/146)، شاخهٔ `mission50/b02-auth-wiring`، رأس `71359d44e09d25fe0b3a67e23b351db12651ee05` و [CI 47073119265](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47073119265). وضعیت: CI_RUNNING.
- آزمون محلی حافظه: ۱۹۸ موفق، صفر ناموفق، ۱۳۱ مورد PostgreSQL برای CI. در اجرای نخست آزمون باشگاه به اشتباه GET فرستاد و ۴۰۵ گرفت؛ روش تست با POST مطابق قرارداد اصلاح شد و کل حافظه سبز شد. هیچ سناریو حذف یا Skip نشد.
- بازبینی: شناخت نقش و Tenant فقط از هویت معتبر سمت سرور، رأس تصمیم در Application، پاسخ ۴۰۳ یکسان برای درخواست خارج از Tenant یا نقش، ثبت Audit و ممنوعیت دسترسی هویت Tenantدار به مسیرهای دادهٔ بدون Scope. بدون تغییر main، Migration یا دادهٔ واقعی. این PR هنوز جداسازی ردیف‌های محصولِ B03 را تأمین نمی‌کند.

## ۲۰۲۶-۱۲-۰۳، پذیرش B02 در Sandbox و شروع B03

- **B02: ACCEPTED در مرز هویت و مجوز Sandbox.** [CI 47073119265](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47073119265) روی `71359d44e09d25fe0b3a67e23b351db12651ee05`: ۱۹۸ حافظه، ۱۳۱ PostgreSQL بدون Skip، یک Chromium؛ ۳۳۰ موفق، صفر ناموفق. Draft #146 با Core main قفل‌شده سازگار است. پذیرش شواهد به معنای ادغام، عرضه یا جداسازی فیزیکی ردیف‌ها نیست.
- **B03: IN_PROGRESS.** مبنا B02 و کلید مرکب پیشنهادی در [#138](https://github.com/rosaalibaba20-creator/baios-core/pull/138). پیش از اتصال باشگاه، یک فضای PostgreSQL آزمایشی افزایشی، با کلید مرکب Tenant/منبع و بازیابی و rollback آزموده‌شده، بسازید. Repo فقط از TenantContext معتبر تغذیه شود؛ دو Tenant با شناسهٔ منبع یکسان باید داده‌های مستقل داشته باشند. جداسازی Outbox و Audit در همین مأموریت الزامی است؛ B04 قبل از احراز B03 شروع نشود. آزمون بدون دادهٔ واقعی و بدون تغییر main؛ شاخهٔ بعد `mission50/b03-postgres-isolation`.
- امتیاز رسمی: ۴۱٫۱٪. انتشار، پایلوت، یا قابلیت عملیاتی روی main ادعا نشده است.

### B03: Draft و CI جداسازی PostgreSQL

- [PR #147](https://github.com/rosaalibaba20-creator/baios-core/pull/147)، `mission50/b03-postgres-isolation`، رأس `7daccc022b110733e05294e79af03b01668dc1bd` و [CI 47074082136](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47074082136). وضعیت: CI_RUNNING.
- ۲۰۶ تست حافظه و سه آزمون متمرکز PostgreSQL 16.2 روی تغییرِ نهاییِ محلی موفق بودند. پیش از افزودن سناریوی آخر Rollback، مجموعهٔ کامل ۳۳۹ قبولی داشت. CI نتیجهٔ مجموعه روی SHA دقیق را ثبت می‌کند.
- دو Tenant یک شناسهٔ منبع، رویداد و درخواست داشته‌اند؛ داده‌ها جدا خوانده شدند. دسترسی و تغییر خارج از Scope رد شد، FK ترکیبی Outbox به منبع خارجی اجازه نداد، بازگردانی schema خالی موفق و بازگردانی schema دارای داده رد شد. شکست ساختگی هر سه نوشتن منبع/Outbox/Audit را اتمیک Rollback کرد.
- scope هنوز opt-in آزمایشگاهی است؛ Worker، مهاجرت دادهٔ موجود، و دسترسی مستقیم کاربران PostgreSQL با RLS در این Draft پوشش داده نشده‌اند. هیچ داده یا محیط واقعی تغییر نکرد. مرحلهٔ بعد پس از CI و بازبینی: B04 سناریوی واقعی باشگاه در Sandbox.

## ۲۰۲۶-۱۲-۰۳، پذیرش B03 در PostgreSQL آزمایشی و آغاز B04

- **B03: ACCEPTED برای سناریوهای آزموده‌شده.** [CI 47074082136](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47074082136) روی `7daccc022b110733e05294e79af03b01668dc1bd`: حافظه ۲۰۶، PostgreSQL بدون Skip ۱۳۴، Chromium یک؛ ۳۴۱ موفق و صفر ناموفق. اجرای محلی کامل PostgreSQL 16.2 نیز ۳۴۰ موفق بود.
- مرز پذیرش: Repository و رابطهٔ مرکب PostgreSQL از خواندن/نوشتن متقاطع در آزمون محافظت کردند؛ rollback آزمایشی کنترل شد. کنترل دسترسی مستقیم DB/RLS، مهاجرت دادهٔ موجود، کارکرد Worker و استقرار تولیدی در این شاهد نیستند.
- **B04: IN_PROGRESS.** نقطهٔ شروع `mission50/b04-tenant-club` بر پایهٔ رأس #147. قواعد موجود رضایت/شماره/فعالیت/گزارش را بازاستفاده کنید. مسیرهای scoped باید TenantContext سمت سرور و policy را پیش از لایهٔ داده اعمال کنند. آزمون پذیرش مصنوعی: فروشندهٔ A ثبت با رضایت، خرید و مراجعه؛ مالک A گزارش؛ دسترسی فروشنده به گزارش/مالک به ثبت خارج از سیاست رد؛ Tenant B بی‌خبر؛ Audit و Outbox تفکیک‌شده. B05 وابسته به تکمیل آن است.
- Core `82e17e0881ef7a1d8114281f4f8babe7a77a6574` و Team `27243e84d9f00fb7395a8eec103f3150a97fd94e`؛ ۴۱٫۱٪ رسمی بدون تغییر. این پذیرش Draft است و گواهی استقرار یا استقلال ۲۴ساعته نیست.

### B04: باشگاه چندمستأجری در Draft و CI

- [PR #148](https://github.com/rosaalibaba20-creator/baios-core/pull/148) شاخهٔ `mission50/b04-tenant-club` رأس `f4eb5abcef1e590ad70f070a100f12b362e9c76c` و [CI 47077498483](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47077498483). وضعیت: CI_RUNNING.
- ۳۴۲ تست محلی با PostgreSQL 16.2 موفق؛ در آزمون HTTP دو Tenant با شماره و شناسهٔ فعالیت مشترک مستقل ماندند. رضایتِ ناموجود/نادرست رد شد؛ خرید و مراجعه، تکرار بدون اثر افزوده، گزارش مالک، منع نقش و ثبت Audit/Outbox با شناسهٔ مشترک درخواست آزموده شد.
- اتصال از هویت معتبر است؛ هیچ شماره در payload پیام Outbox ثبت نشد. مسیرها opt-in و جدا از مسیرهای قدیمی‌اند. فعال‌سازی تولیدی، Worker و دادهٔ واقعی در محدوده نیستند. main بدون تغییر.
- بررسی مقدماتی B05 (بدون تغییر): PR #120 روی `932cbbbc6f61a240417a11af32f8f00ee84d844f` در [CI 47072315858](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47072315858) به دلیل نام تعریف‌نشدهٔ `now` در تست Restore شکست خورده؛ پس از احراز B04 این خطا در همان PR بررسی و رفع می‌شود. شواهد تاریخی سبز جدا از رأس تازه‌اند.

## ۲۰۲۶-۱۲-۰۳، پذیرش B04 در Sandbox و شروع B05

- **B04: ACCEPTED در محیط PostgreSQL آزمایشی.** [CI 47077498483](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47077498483) بر رأس `f4eb5abcef1e590ad70f070a100f12b362e9c76c`: حافظه ۲۰۷، PostgreSQL بدون Skip ۱۳۵، Chromium یک؛ ۳۴۳ موفق و صفر ناموفق. مسیر HTTP واقعیِ آزمایشگاهی روی دو Tenant، رضایت، ثبت، نقش، گزارش و Audit را پوشش داد. Chromium شاهد عدم پسرفت مسیر قدیمی است، نه عرضهٔ رابط Tenant جدید.
- **B05: CI_RUNNING برای نخستین اصلاح.** [PR #120](https://github.com/rosaalibaba20-creator/baios-core/pull/120) روی `563f798560d3ae8973314e8fcc914f5291196aa2`، [CI 47077896729](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47077896729). متد `Clock.now` با نام متغیر بیرونی `now` تداخل داشت؛ مبنای زمانی جدا شد. تست واقعی `pg_dump/pg_restore` در PostgreSQL 16.2 گذشت: ۲۳ جدول مطابق و تطبیق نهایی ۳ رکورد در Core/Outbox/Projection با صفر اختلاف؛ پیام معلق فقط یک‌بار تحویل شد. هیچ آزمون حذف یا Skip نشد.
- مدارک #121، #140 و #141 در رأس‌های بررسی‌شده سبزند. بعد از CI #120، مسیر Import/Ledger/Outcome Contract و کنترل‌های Identity/Consent/Lock/Evidence، CSV/XLSX، Rollback و Replay یکپارچه و آزمون شوند. B05 هنوز پذیرفته نیست. هزینهٔ GitHub مشاهده‌پذیر نبود، SOL جدید/خرید اعتبار صفر، امتیاز رسمی ۴۱٫۱٪ و main دست‌نخورده.

### B05: ترمیم CI IN-05 تأیید شد؛ یکپارچه‌سازی هنوز باز است

- [CI 47077896729](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47077896729) روی رأس تازهٔ #120 `563f798560d3ae8973314e8fcc914f5291196aa2` سبز: Memory ۱۶۹، PostgreSQL ۱۹۳ بدون Skip، Chromium یک، مجموع ۳۶۳. شواهد `IN05_RESTORE_EVIDENCE` در لاگ PostgreSQL ثبت شد.
- در شاخهٔ محلی مستقل، تغییرات #141 بر رأس اصلاح‌شدهٔ #120 بدون تعارض کد اعمال شدند؛ #141 از قبل #121 را شامل می‌شود. این صرفاً پیش‌تمرین است و Draft یکپارچه‌سازی هنوز ساخته نشده. قطعهٔ اختصاصی #140 باید حفظ شود.
- قدم بعد: به‌جای dataclass بدل در تمرین IN-08، خروجی فایل تحویل‌شده را با نوع واقعی `ReconciledPurchase` و مسیر واقعی `GovernedOutcomeStore` در تراکنش مشترک وصل کنید. tenant/session باید یکی باشند، نگاشت fixture باید قابل بررسی باشد و نبود رضایت، قفل/شواهد یا هزینه نباید از کنترل‌های IN-05 عبور کند. اعتبارسنجی دو بار اجرا و Rollback؛ هیچ attestation مصنوعی را به‌عنوان مدرک تولیدی قبول نکنید. B05: IN_PROGRESS؛ B06 وابسته و هنوز آغاز نشده.

### B05: یکپارچه‌سازی واقعی CSV/XLSX در Draft

- [PR #149](https://github.com/rosaalibaba20-creator/baios-core/pull/149)، شاخهٔ `mission50/b05-import-outcome`، رأس `a488e6a50d8fe8f754549b2bfe3948dfc4454dff`، [CI 47082275509](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47082275509). وضعیت: CI_RUNNING.
- رأس ترمیم‌شدهٔ #120، هر دو کامیت #140، و #141 شامل #121 در Draft ترکیب شدند. ۳۸۳ تست محلی روی PostgreSQL 16.2 موفق (صفر ناموفق/Skip در اجرای کامل). خطای آزمایشی نوع ساعت با ساختن timestamp از همان زیرکلاس fixture حل شد؛ هیچ تست شکستی حذف یا Skip نشد.
- فایل CSV و XLSX واقعیِ ساختگی تا Ledger تحویل‌شده و نوع `ReconciledPurchase` و مصرف‌کنندهٔ واقعی IN-05 اجرا شد. هویت، نشست/Tenant، Digest، آزمایش قفل‌شده، رضایت جاری، همسانی Audit/Outbox، بازپرداخت و Rollback پس از درج نخست آزموده شدند. بازاجرای یکسان اثر افزوده ندارد؛ تغییر نگاشت رد می‌شود. ارزیابی تا تأیید شواهد کامل توسط بازبین مستقل INCONCLUSIVE بود، سپس فقط SYNTHETIC_ONLY.
- فعال‌سازی پیش‌فرض، داده واقعی و ادغام انجام نشد. پیشرفت ۴۱٫۱٪؛ خرید اعتبار و مصرف SOL جدید صفر. هزینهٔ صورتحساب GitHub مشاهده‌پذیر نیست. B06 فقط بعد از پذیرش این رأس شروع می‌شود.

## ۲۰۲۶-۱۲-۰۳، پذیرش B05 در Sandbox و شروع B06

- **B05: ACCEPTED در Sandbox.** [CI 47082275509](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47082275509) روی `a488e6a50d8fe8f754549b2bfe3948dfc4454dff`: حافظه ۱۸۳، PostgreSQL بدون Skip ۲۰۰، Chromium یک، مجموع ۳۸۴ موفق و صفر ناموفق. ارزیابی و ثبت فقط ساختگی‌اند و پوشش تولیدی یا مهاجرت واقعی اثبات نشده‌اند.
- **B06: IN_PROGRESS.** رأس‌های سبز #132، #134 و #142 (quarantine، مهلت خواندن، ورودی دسته) بدون تعارض کد روی مبنای B05 ترکیب شدند. در تمرین جدید، مصرف‌کنندهٔ واقعی Ledger پس از درج Projection عمداً شکست خورد؛ rollback، ورود به Dead Letter، هشدار، بازصف یک‌باره و بازیابی بدون Projection/اثر تکراری آزمایش می‌شوند. Cloudflare Watchdog برای تداوم موتور است و به صف PostgreSQL محصول متصل نیست؛ تغییر آن در این کار ممنوع و انجام نشده است.
- پیشرفت رسمی ۴۱٫۱٪؛ هر دو main بدون تغییر.

### B06: Draft بازیابی و CI

- [PR #150](https://github.com/rosaalibaba20-creator/baios-core/pull/150)، شاخهٔ `mission50/b06-outbox-recovery`، رأس `b6f4630c2ab410863916ac8811406a44e30b47ac`، [CI 47083117843](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47083117843). وضعیت: CI_RUNNING.
- ۴۰۷ تست محلی با PostgreSQL 16.2 موفق. خطای نخست در ساخت دادهٔ تست بود: save زمان ساخت و سقف موجود را عمداً بازنویسی نمی‌کند. فقط رکورد ساختگی در schema مجزا برای آستانهٔ ۶۰ ثانیه و سقف ۲ آماده شد؛ رفتار محصول دور زده نشد و تست حذف/Skip نشد.
- قطع ساختگی مصرف‌کننده هیچ ثبت نیمه‌کاره نگذاشت. Dead Letter، گزارش CLI، بازصف فقط یک تلاش، ثبت یک Projection و یک نشان پردازش و خاموش شدن هشدار پس از بازیابی تأیید شدند. آستانهٔ ۶۰ ثانیه/یک پیام صرفاً برای آزمایشگاه است. Watchdog موتور تغییری نکرده و پایش محصول محسوب نمی‌شود.
- B07 وابسته به پذیرش B06 است؛ طرح اولیه از policy #143 و یک عمل داخلی ثابتِ آزمایشی استفاده می‌کند، نه اجرای فرمان/ابزار دلخواه. امتیاز رسمی ۴۱٫۱٪.

## ۲۰۲۶-۱۲-۰۳، پذیرش B06 و آغاز B07

- **B06: ACCEPTED در Sandbox.** [CI 47083117843](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47083117843) روی `b6f4630c2ab410863916ac8811406a44e30b47ac`: حافظه ۲۰۱، PostgreSQL بدون Skip ۲۰۶، Chromium یک، جمع ۴۰۸ موفق، صفر ناموفق. Rollback اثر دورهٔ قطع، Dead Letter، بازصف و تحویل نهایی تک‌اثر تأیید شدند. آستانه‌ها آزمایشی‌اند و هیچ مانیتور یا سرویس واقعی تغییر نکرده است.
- **B07: IN_PROGRESS.** شاخهٔ مستقل `mission50/b07-workflow` بر مبنای #150 آغاز و policy #143 بازیابی شد. موتور بعدی باید PostgreSQL و Audit را با هویت سمت سرور و نقش مالک تأییدکنندهٔ متفاوت از درخواست‌کننده وصل کند. شروع و تکمیل جداگانه، قفل ردیف، نتیجهٔ یک‌باره در تراکنش و بازگشت پس از Restart. فقط عمل داخلی ثابتِ آزمایشی مجاز؛ بدون shell، شبکه یا ابزار دلخواه. B08 وابسته به قبول B07 است.
- امتیاز رسمی ۴۱٫۱٪؛ هزینه/تغییر main/Watchdog انجام نشده و شواهد مربوط به Draft آزمایشی است.

### B07: موتور پایدار در Draft و CI

- [PR #151](https://github.com/rosaalibaba20-creator/baios-core/pull/151)، شاخهٔ `mission50/b07-workflow`، رأس `821017a7dfa9797ffb694d1d52016553243b3a67`، [CI 47083942146](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47083942146). وضعیت: CI_RUNNING.
- ۴۶۰ تست محلی با PostgreSQL 16.2 موفق. هویت نامعتبر و Tenant خارجی رد شد؛ تأیید خود ممنوع، مالک دوم برای تأیید لازم است. وقفه بعد از درج آزمایشی، اثر را rollback کرد؛ بازراه‌اندازی و رقابت دو Worker فقط یک رسید و یک نتیجهٔ موفق به جا گذاشتند. مسیر توقف/شکست هم رسید نمی‌سازد.
- عمل مجاز ثابت، داخلی و ساختگی است؛ شبکه، shell، ابزار آزاد، اعتبار SOL یا محیط واقعی استفاده نشد. B08 پس از CI همین رأس و بازبینی استفاده از ترکیب #148 و #151 آغاز می‌شود.

## ۲۰۲۶-۱۲-۰۳، پذیرش B07 و شروع B08

- **B07: ACCEPTED در Sandbox.** [CI 47083942146](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47083942146) روی `821017a7dfa9797ffb694d1d52016553243b3a67`، حافظه ۲۵۲، PostgreSQL بدون Skip ۲۰۸، Chromium یک، مجموع ۴۶۱ موفق و صفر ناموفق. گردش ثابت داخلی با تأیید معتبر اجرا شد و با restart و کارگر هم‌زمان رسید تکراری نساخت.
- **B08: IN_PROGRESS.** ترکیب #148 با #151 انجام و تعارض HTTP در دو گزینهٔ جدا رفع شد؛ هویت Tenantدار با Gate قدیمی رد می‌شود. تست متمرکز PostgreSQL این مرز را تأیید کرد. مرحلهٔ بعد پیوند واقعی Member همان Tenant از Club به IN-05 با port و Gateway scoped؛ هیچ کپی از عضو در جدول Legacy و هیچ مجوز شبیه‌سازی‌شدهٔ بی‌اعتبار مجاز نیست. بعد، همان تراکنش مصنوعی را به Ledger/Outbox، Workflow و گزارش/Audit برسانید.
- امتیاز رسمی ۴۱٫۱٪، main تغییر نکرد و عرضه یا استقرار نشده است.

### B08: checkpoint ادغام مسیرها

- [Draft #152](https://github.com/rosaalibaba20-creator/baios-core/pull/152)، شاخهٔ `mission50/b08-end-to-end`، رأس `1fe9197d20898de142d58e2ba55fdc5e00f3e10d`. ۵۰۵ تست محلی با PostgreSQL 16.2 موفق؛ انتظار برای CI رأس دقیق. این مرحله همچنان IN_PROGRESS است، نه ACCEPTED.
- رفع تعارض در `create_app`: هر دو گزینهٔ opt-in برای Outcome و Club حفظ شدند؛ هیچ مسیر به‌صورت پیش‌فرض فعال نشد. Scopeدار از Outcome تک‌سازمانی و مسیرهای قدیمی منع می‌شود؛ تست HTTP واقعی ۴۰۳ را ثبت کرد.
- قدم نخست برای نوبت بعد: Draft #152 را ادامه بدهید. Gateway scoped باید عضو و فعالیت را با همان Tenant معتبر از Club بردارد؛ نگاشت را از body یا header قبول نکند و legacy را برای هویت Scoped باز نکند. پورت Scopeدار، فعالیت/رسید را در همان نشست PostgreSQL و Outbox مناسب ثبت کند. واردکردن Ledger، پردازش Outbox، Outcome و Workflow روی همان شناسهٔ کسب‌وکار در یک تست اجرا شوند. #148 و #151 نباید تغییر کنند و هیچ کپی عضو Legacy نسازید. B09 وابسته است.

### B08: مسیر واقعی، در انتظار CI رأس جدید

- CI checkpoint قبلی [47084754598](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47084754598): حافظه ۲۹۱، PostgreSQL ۲۱۴، Chromium ۱ موفق؛ این شاهد فقط برای ترکیب اولیه است.
- [Draft #152](https://github.com/rosaalibaba20-creator/baios-core/pull/152) اکنون روی `1b8a8220e6065f0ed39b386b9b87f7426bda73de` است. در PostgreSQL 16.2 مجموعهٔ محلی ۵۰۶ آزمون موفق داشت؛ پس از پارامتری‌کردن، هر دو تکرار متمرکز مسیر CSV و XLSX نیز موفق بودند. [CI رأس فعلی 47087658622](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47087658622) در جریان است.
- مسیر در همان Tenant: ثبت عضو از HTTP، رضایت مجزای ارزیابی، تحویل دفتر مالی، خرید معتبر با IN-05، تأیید Outbox اتمیک، Workflow با مالک مستقل و بازیابی پس از Restart، گزارش و Audit. قطع پس از نوشتن Projection rollback شد و تحویل مجدد بدون تکرار موفق بود. هویت کسب‌وکار دوم گزارش/خرید اول را نمی‌بیند؛ حالت legacy نمی‌تواند دادهٔ scoped را باز کند. هیچ عضو یا پیام Legacy ساخته نشد. استقرار و پوشش بیشتر از یک سازمان برای IN-05 ادعا نمی‌شود.
- وضعیت **CI_RUNNING**؛ پس از بررسی نتیجهٔ هر شاخهٔ آزمون روی همین SHA، پذیرش B08 و سپس B09. درصد رسمی ۴۱٫۱٪؛ هیچ ادغام، هزینهٔ SOL یا تغییر main.

## ۲۰۲۶-۱۲-۰۳، پذیرش B08 و ممیزی B09

- **B08: ACCEPTED در Sandbox.** [CI 47087658622](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47087658622)، رأس `1b8a8220e6065f0ed39b386b9b87f7426bda73de`، حافظه ۲۹۱ + PostgreSQL ۲۱۶ + Chromium یک = ۵۰۸ موفق، صفر ناموفق. CSV و XLSX در یک جریان آزمایشگاهی با کنترل Tenant دوم، مجوز، ثبت دفتر، رسید Outbox، بازیابی Workflow و Audit. IN-05 همچنان محیط تک‌سازمانی opt-in است، نه قابلیت تولیدی برای همه Tenantها.
- **B09: CI_RUNNING.** [Draft #153](https://github.com/rosaalibaba20-creator/baios-core/pull/153)، شاخهٔ `mission50/b09-release-candidate`، رأس `f2f2f8d1e77f75c9011c40f8a664d9b3ee4cd17d`. [گزارش شواهد، مراجع، مدل ۱۴گانه و بدهی فنی](https://github.com/rosaalibaba20-creator/baios-core/blob/f2f2f8d1e77f75c9011c40f8a664d9b3ee4cd17d/docs/MISSION50_B09_RELEASE_AUDIT_FA.md) با تطبیق Architecture Bible v1.4، Blueprint 2.1، Value Engine RC.2 و نقشه ثبت شد. ممیزی سه شکافِ نامزد B08 را اصلاح کرد: #139، #144 و #145 در یک نامزد کنار هم آمدند؛ رگرسیون PostgreSQL برای legacy پیش از ستون mode نیز افزوده شد. تمام ۵۲۶ آزمون محلی روی PostgreSQL 16.2 و حافظه موفق؛ [CI 47088523083](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47088523083) منتظر احراز رأس دقیق.
- درصد رسمی ۵۷۵÷۱۴ = **۴۱٫۱٪**؛ برای ۵۰٪، ۱۲۵ امتیاز مرحله‌ایِ تأییدشده لازم است. شاخص صف Draft فعلاً ۸ از ۹ است و جانشین امتیاز محصول نیست. شاهد Native Schedule روی SHA پذیرش در آخرین بررسی وجود نداشت؛ پنجره شروع نشده. هیچ ادغام یا تغییر main، auto-merge، اعتبار تازه یا مصرف SOL انجام نشد. گام بعد: نتایج هر سه مسیر CI را روی f2f2f8d بررسی و وضعیت B09 و مانع باقی‌ماندهٔ انتشار را ثبت کنید.

## ۲۰۲۶-۱۲-۰۳، ۱۴:۱۳ تهران: نتیجهٔ ممیزی و مانع انتشار

- **B09: ACCEPTED در حد ممیزی و نامزد Sandbox، نه انتشار.** [Draft #153](https://github.com/rosaalibaba20-creator/baios-core/pull/153)، رأس `f2f2f8d1e77f75c9011c40f8a664d9b3ee4cd17d`؛ [CI 47088523083](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47088523083) با ۳۰۹ حافظه + ۲۱۷ PostgreSQL بدون Skip + یک Chromium = **۵۲۷ موفق**، صفر ناموفق. همهٔ ۹ بسته در حد محدودهٔ فنی مأموریت شواهد دارند؛ شاخص بسته‌های Draft برابر ۹/۹ است، نه درصد بلوغ محصول. B01 برای پوشش فعالِ دو شاخهٔ مقصد همچنان منتظر تغییر مجاز است.
- **هدف ۵۰٪ رسمی: BLOCKED.** چهارچوبِ مصوب هنوز ۴۱٫۱٪؛ محاسبه و موارد باز در [گزارش نهایی](https://github.com/rosaalibaba20-creator/baios-core/blob/f2f2f8d1e77f75c9011c40f8a664d9b3ee4cd17d/docs/MISSION50_B09_RELEASE_AUDIT_FA.md). نه بستهٔ Draft قابل مرورند اما فعال‌سازی روی main، آزمون استقرار آزمایشی و بازبینی شواهد پایلوت صورت نگرفته. شروط قبلی عوض نشده‌اند و آزمون تازه‌ای به معیار استقلال اضافه نشد.
- نسخه‌های پذیرش Team `27243e84d9f00fb7395a8eec103f3150a97fd94e` و Core `82e17e0881ef7a1d8114281f4f8babe7a77a6574` دست نخورده‌اند. Workflow زمان‌بندی فعال است ولی هیچ اجرای `schedule` روی SHA جاری دیده نشد. [آخرین اجرای Native دیده‌شده](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/46792271649) مربوط به SHA پیشین است. [اجرای Watchdog 47081668826](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47081668826) موفق است، ولی `workflow_dispatch` به حساب Native نمی‌آید. پنجرهٔ واقعی ۲۴ساعته شروع نشده است.
- **گام آزادکننده:** پایش رویداد Native در زمان‌بند موجود، نه بازاجرای SOL و نه اجرای دستی به‌جای Native. پس از تکمیل پنجره یا تغییر صریح شرط مالک، و با مجوز معتبر ادغام، مرور نهایی #153، ادغام کنترل‌شده، CI روی main و تمرین استقرار آزمایشی؛ سپس مدل ۱۴مرحله‌ای را فقط با شواهد جدید محاسبه کنید. تا آن زمان شاخهٔ حفاظت‌شده یا تنظیم Watchdog را تغییر ندهید. هیچ اعتبار تازه، auto-merge دائمی یا مصرف SOL.

## ۲۰۲۶-۱۲-۰۳، ۱۵:۳۲ تهران: تمرین استقرار نامزد بدون تغییر main

- [نامزد دقیق](https://github.com/rosaalibaba20-creator/baios-core/tree/mission50/staging-candidate) در محیط ابری ایزوله از wheel نصب و با PostgreSQL 16.2 واقعاً اجرا شد. Readiness پس از Migration و Restore از ۵۰۳ به ۲۰۰ رسید. جداسازی نقش و Tenant، گزارش پس از Restore، Audit و رکوردهای Outbox تأیید شدند؛ Worker در دو دور به‌ترتیب ۱ و ۰ پیام تحویل داد.
- [نتیجه و رادار ۱۴ مرحله‌ای](MISSION50_STAGING_AND_RADAR_FA.md). رسمی ۴۱٫۱٪، نه ۵۰٪؛ GitHub Environment/Deployment موجود قابل مشاهده نبود و Native روی نسخهٔ مبنا هنوز مشاهده نشد. Main دو مخزن و آزمون استقلال تغییر نکردند.

## ۲۰۲۶-۱۲-۰۳، ۱۶:۰۹:۳۰ تهران: ادغام یک‌باره با مجوز صریح مالک

- مالک فقط برای ادغام [#153](https://github.com/rosaalibaba20-creator/baios-core/pull/153) در Core main پیش از شروع استقلال ۲۴ساعته موافقت کرد؛ این استثنا به ادغام بعدی، استقرار عملیاتی، تغییر Watchdog یا برنامهٔ بومی سرایت نمی‌کند.
- GitHub ادغام را در ۱۲:۳۹:۳۰ UTC تأیید کرد. main اکنون `426268280d1406170c85a923c178be3befbde3fb` است؛ Git tree `e9b7a504900faa912ba046c86f216cb5bfdc74a5` دقیقاً با رأس دارای ۵۲۷ تست و [نامزد بازیابی‌شده](https://github.com/rosaalibaba20-creator/baios-core/tree/mission50/staging-candidate) برابر است. [CI رویداد push روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47107786137) در جریان است. ادغام از نوع یک‌باره است، نه فعال‌کردن auto-merge.
- Team main همچنان `27243e84d9f00fb7395a8eec103f3150a97fd94e` است. SHA قبلی Core `82e17e0881ef7a1d8114281f4f8babe7a77a6574` فقط سابقهٔ آزمون است؛ پنجرهٔ قدیمی شروع/تأیید نشد. هیچ استقرار یا امتیاز تازه فقط بر پایهٔ Merge اعلام نمی‌شود. بعد: احراز CI جدید، سپس بازبینی شواهد جدول ۱۴ مرحله‌ای و تعیین مقصد پایدار استقرار.

- **CI پس از Merge موفق:** [Run 47107786137](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47107786137) روی `426268280d1406170c85a923c178be3befbde3fb` رویداد push؛ ۳۰۹ حافظه، ۲۱۷ PostgreSQL و ۱ Chromium = ۵۲۷ موفق، صفر ناموفق. محصول در main است؛ محیط هدف پایدار و امتیاز ۵۰٪ هنوز تأیید نشده‌اند. کاربر برای معرفی مقصد آماده، در صورت وجود، مطلع شد. پایش در همان تسک ادامه دارد.

## ۲۰۲۶-۱۲-۰۳: ساخت محیط GitHub staging

- پیش از تغییر هیچ Environment موجود نبود. بنا بر درخواست مالک، [Environment پایدار staging](https://github.com/rosaalibaba20-creator/baios-core/deployments/activity_log?environments_filter=staging) ایجاد شد. اجرای [47109566551](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47109566551) از شاخهٔ مستقل `mission50/github-staging` (کامیت ورک‌فلو `e7fb436731f878953ad8bbae79d77a2ef9b78990`) فقط به تغییر همان فایل وابسته است، نه cron. ثبت Deployment شمارهٔ `8256404818` در GitHub وضعیت `success` دارد.
- Checkout روی Core main دقیق `426268280d1406170c85a923c178be3befbde3fb` پین بود. بسته ساخته و نصب شد. HTTP روی loopback، Readiness پیش از Migration ۵۰۳ و بعد ۲۰۰؛ سه مورد هدفمند بازیابی PostgreSQL و مسیر CSV/XLSX با Tenant مصنوعی موفق، صفر Skip. هیچ Secret محیطی، اطلاعات مشتری، تغییر main/Watchdog، فراخوانی SOL یا اعتبار جدید اضافه نشد.
- **تفاوت:** Environment و تاریخچهٔ اجرا پایدارند؛ runner و PostgreSQL این اجرا موقت بودند. برای Staging همیشه‌روشن با URL عملیاتی، به میزبان FastAPI و PostgreSQL پایدار نیاز است. این اجرا نه استقرار پایلوت بود و نه شواهد Native Schedule ۲۴ساعته، بنابراین به‌تنهایی تحقق ۵۰٪ رسمی اعلام نمی‌شود.

## ۲۰۲۶-۱۲-۰۳، ۱۷:۰۵ تهران: بستهٔ میزبان آزمایشی

- [راهنمای بستهٔ FastAPI/PostgreSQL با Docker Compose](https://github.com/rosaalibaba20-creator/baios-core/blob/aff690db3f83ce23b03bcf9078beea3f3158d868/deploy/staging/README_FA.md) و [اجرای GitHub Staging 47117035877](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47117035877) روی `aff690db3f83ce23b03bcf9078beea3f3158d868`. نصب روی Runner موقت، ثبت/بازپخش یک خرید و خواندن گزارش جداگانهٔ دو کسب‌وکار، توقف و حذف کانتینرها بدون حذف volume و آغاز دوباره روی همان داده موفق بودند. گزارش پس از راه‌اندازی دوباره همان یک خرید را نشان داد.
- DB پورت میزبان ندارد و API فقط روی loopback میزبان در دسترس است. رمزهای آزمایشی جداگانه تولید و خارج از تصویر و Git نگهداری شدند. main و Watchdog تغییر نکردند. از دادهٔ واقعی و اعتبار تازه استفاده نشد.
- ردیف‌های ۴ (PostgreSQL)، ۶ (API/Auth/Multi-Tenancy) و ۱۴ (آمادگی Pilot) شواهد تازهٔ بسته و راه‌اندازی دوباره دارند. این هنوز اجرای آزمایشی در Runner است، نه میزبانی مداوم یا پذیرش میدانی؛ امتیاز رسمی تغییر نکرد. قدم بعدی استقرار همین نسخه روی میزبان خصوصی پیوسته و مورد تأیید، سپس احراز شواهد پذیرش. تا آن زمان هزینه یا میزبان جدید خریداری نشود.

## ۲۰۲۶-۱۲-۰۳: رفع توقف صف و نامزد زمان‌بندی بومی

- [Watchdog 47113760525](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47113760525) روی SHA Team قدیم وارد cycle شد اما خروج یک و `club-returning-delta-v1: head_changed` داد. دو رکورد محصول روی Core قبلی قبلاً passed بودند؛ با تغییر Core، هیچ مدل یا انتشار مجدد برای رفع این مورد لازم نیست.
- [Team Draft #31](https://github.com/rosaalibaba20-creator/baios-ai-team/pull/31) رأس `c52bda603e618335e06208b70b32cf51a2333278`، [CI 47137539615](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47137539615): verify (۱۸۲ تست موتور به‌علاوهٔ ۳ تست Watchdog و Docker) و migration acceptance سبز؛ cycle برای رویداد PR اجرا نشد. صف پایان‌یافته روی مبنای تاریخی را بدون تغییر دفتر و مصرف SOL به‌صورت `historical_passed` می‌شناسد و کار ناتمام را روی مبنای تأییدنشده متوقف نگه می‌دارد. cron یگانه با همان فاصلهٔ ۱۵ دقیقه آمادهٔ ثبت دوباره است؛ push فقط verify.
- نبود اجرای Native روی نسخهٔ Team مبنای سابق جدا از خطای موتور است؛ لاگِ اجرا برای رویدادی که تحویل نشده وجود ندارد. پنجره آغاز نشده، main یا Watchdog تغییر نکردند. فعال‌سازی نامزد و تطبیق پین‌ها برای همین آزمون جدید، منتظر تأیید صریح مالک است. اولین `schedule` باید از اجرای پشتیبان و CI PR جدا ثبت شود.

## ۲۰۲۶-۱۲-۰۳، ۲۳:۱۳ تهران: فعال‌سازی نامزد استقلال پس از تأیید مالک

- [Team PR #31](https://github.com/rosaalibaba20-creator/baios-ai-team/pull/31) با همان رأس دارای CI معتبر `c52bda603e618335e06208b70b32cf51a2333278` یک‌بار ادغام شد. Team main `04e8a3301caf13548131b7ca91d7e7221eb5c20e`؛ Core main `10c3fd4cd48d58db9e4912be95ba988df88d36af` بدون تغییر. [CI push تیم](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47188091516) موفق و cycle عمداً اجرا نشد؛ [CI Core](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47118723421) موفق است.
- Watchdog در ۲۳:۱۴:۲۷ تهران با همین دو پین فعال شد؛ Deployment `2c2dcdf7-08ce-42de-ae4e-3a2c15481236` و Worker Version `cda0d6e6-f442-4d56-bf75-fd9adc5a5d16`. فاصلهٔ پنج دقیقه و اتصال‌های قبلی حفظ شدند. هیچ اجرای دستی، هزینهٔ جدید یا ادغام خودکار دائمی فعال نشد.
- رادار ساعتی موجود روی این مبنا تنظیم شد. در زمان راستی‌آزمایی هیچ اجرای بومی معتبر ثبت نشده بود؛ زمان آغاز و پایان پنجره هنوز تعیین نشده است. اجرای پوشش پشتیبان Watchdog شواهد بازیابی است، نه اجرای بومی.

## ۲۰۲۶-۱۲-۰۳، ۲۳:۵۰ تهران: CI اصلاح تشخیص Watchdog و وضعیت GitHub

- [Team Draft #32](https://github.com/rosaalibaba20-creator/baios-ai-team/pull/32)، رأس `4a7b5e02fa3cb456c04f7576ebf8e6ea10477084`: [CI 47192141815](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47192141815)، تلاش اول، verify و پذیرش PostgreSQL سبز؛ cycle مطابق انتظار در PR اجرا نشد. آزمون هدفمند تضمین می‌کند اجرای بومی موفق روی نسخهٔ تاریخی، بازیابی روی نسخهٔ فعلی را به راه نیندازد.
- جزئیات برای پیگیری تحویل GitHub: Workflow Team `434641782` و Workflow Core `434646080` هر دو active روی main هستند. cron تیم `07,22,37,52 * * * *` و Core `12,27,42,57 * * * *` به وقت UTC است. هیچ Run با `event=schedule` روی Team `04e8a3301caf13548131b7ca91d7e7221eb5c20e` یا Core `10c3fd4cd48d58db9e4912be95ba988df88d36af` در این بازبینی مشاهده نشد. [رخداد قبلی GitHub Actions](https://www.githubstatus.com/incidents/121bhnw0ptrb) روز قبل رفع شده و علت رفتار فعلی را تأیید نمی‌کند.
- نه اجرای دستی مجازشده‌ای لازم بود، نه اعتبار یا replay. ساعت شروع/پایان پنجره هنوز تأیید نشده است. پایش روی همان دو SHA ادامه دارد؛ گزارش عدم تحویل با لینک‌های بالا در صورت تداوم آمادهٔ ارجاع است. این مدرک، تغییر main یا استقرار Worker نیست.

## ۲۰۲۶-۱۲-۰۴، ۰۵:۱۷:۳۹ تهران: نخستین اجرای بومی Core روی مبنای جاری

- [Core Run 47246474350](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47246474350)، ساعت ۰۱:۴۷:۳۹ UTC، رویداد `schedule`، تلاش اول، روی main دقیق `10c3fd4cd48d58db9e4912be95ba988df88d36af`. `verify` و [`stage`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47246474350/job/144750965428) موفق بودند. Stage گزارش کرد نامزد منتظر استقرار وجود نداشت؛ این شاهد تحویل رویداد بومی است، نه پردازش نامزد یا انتشار محصول.
- تا ۰۵:۳۰ تهران، روی Team main `04e8a3301caf13548131b7ca91d7e7221eb5c20e` هنوز هیچ `schedule` مشاهده نشد. بنابراین پنجرهٔ مشترک ۲۴ساعته شروع نشده و زمان پایان ندارد. پایش ادامه دارد؛ Core main، Team main، cron، Watchdog و مصرف SOL در این بازبینی تغییر نکردند.

## ۲۰۲۶-۱۲-۰۴، ۰۹:۰۰ تهران: راه‌اندازی تکرارپذیر بستهٔ Staging

- [Draft PR #158](https://github.com/rosaalibaba20-creator/baios-core/pull/158)، رأس `123929e49293a33b34b023f1048c990c8300446d`: اجرای دوبارهٔ آماده‌سازی، فایل محلیِ خصوصیِ قبلی را بدون تغییر استفاده می‌کند. فایل قابل خواندن برای دیگران، لینک و فایل خالی رد شدند. سه آزمون واقعی فایل روی Linux و اجرای دوبارهٔ دستور در پوشهٔ موقت موفق بود؛ از رمز یا دادهٔ واقعی استفاده نشد و مقداری در لاگ چاپ نشد.
- [CI بسته روی همین کامیت](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47274304100) در حال اجراست؛ نتیجه باید روی همان SHA تأیید شود. این تغییر بستهٔ مستقل Staging است، نه استقرار روی میزبان مداوم. پیشرفت رسمی ۴۱٫۱٪ باقی است؛ هاست پایدار مجاز هنوز احراز نشده.
- Core هنوز فقط [اجرای بومی پیشین](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47246474350) را روی پین جدید دارد. [Run 47270626612](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47270626612) از نوع `workflow_dispatch` است و جزو پنجره نیست. برای Team روی پین جاری بومی ثبت نشده است؛ پنجرهٔ مشترک آغاز نشده. main، Watchdog و cron تغییر نکردند.

## ۲۰۲۶-۱۲-۰۴، ۰۹:۳۰ تهران: تأیید CI راه‌اندازی تکرارپذیر

- [CI 47274304100](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47274304100) روی رأس دقیق Draft #158، `123929e49293a33b34b023f1048c990c8300446d`، تلاش اول و موفق. سه آزمون اعتبار فایل محرمانه، اجرای دوم بدون بازنویسی، آماده‌بودن API، ثبت غیرتکراری خرید و جداسازی دو Tenant قبل و بعد از بازآفرینی کانتینرها با همان volume تأیید شدند. فقط دادهٔ ساختگی و Runner موقت.
- قدم اجرایی بعد: نصب همین نسخه روی یک میزبان خصوصی مداوم که دسترسی آن مجاز و احراز شده باشد و راستی‌آزمایی readiness و بازیابی در آن‌جا. هنوز میزبان احراز نشده؛ ۴۱٫۱٪ رسمی. پایش بومی بی‌تغییر: یک رویداد Core، صفر Team روی پین‌های جاری، پنجرهٔ مشترک آغاز نشده است.

## ۲۰۲۶-۱۲-۰۴، ۱۳:۳۳ تهران: بازیابی پشتیبان در محیط جدا

- [پیش‌نویس #۱۵۸](https://github.com/rosaalibaba20-creator/baios-core/pull/158) در `dee32f2ccb654bdf95b7b2c413fced4cae963985` و [اجرای CI 47312051788](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47312051788) در تلاش اول موفق شد. سه تست راه‌اندازی، صحت خرید پس از راه‌اندازی دوباره، و بازیابی فایل PostgreSQL در volume خالی جداگانه تأیید شدند. روی مقصد بازیابی‌شده، کسب‌وکار اول دقیقاً یک خرید و کسب‌وکار دوم صفر خرید داشت و دسترسی فروشنده به گزارش مالک رد شد.
- فایل موقت فقط دادهٔ ساختگی داشت، منتشر نشد و مقصد آزمایشی پاک شد. این شواهد آمادگی Sandbox است، نه میزبان دائمی، پایلوت واقعی یا اجرای بومی. امتیاز رسمی ۴۱٫۱٪ باقی ماند. قدم بعد: اجرای بسته روی مقصد پیوستهٔ مجاز و تأیید بازیابی در همان محیط.

## ۲۰۲۶-۱۲-۰۴، ۱۴:۰۰ تهران: ثبت شروع پنجرهٔ پایش بومی ۲۴ ساعته

- [Core run 47246474350](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47246474350) در ۰۵:۱۷:۳۹ تهران روی `10c3fd4cd48d58db9e4912be95ba988df88d36af`، رویداد schedule، تلاش اول، verify و stage موفق؛ نامزد تازهٔ staging در صف نبود.
- [Team run 47311919905](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47311919905) در ۱۳:۳۱:۰۴ تهران روی `04e8a3301caf13548131b7ca91d7e7221eb5c20e`، رویداد schedule، تلاش اول، verify و cycle موفق؛ لاگ صف idle و roadmap executable=False است و اجرای نقش یا PR تازه را ثابت نمی‌کند.
- هر دو مبنا اکنون نخستین شاهد بومی موفق دارند. طبق معیار موجود، نقطهٔ شروع با شاهد دوم: ۴ دسامبر ۱۳:۳۱:۰۴؛ پایان هدف: ۵ دسامبر ۱۳:۳۱:۰۴ تهران. این ثبت شروع پایش است، نه پذیرش. فاصلهٔ دو شاهد پیش از شروع ۸:۱۳:۲۵ بود؛ در خود پنجره باید تکرار بومی هر موتور، فاصلهٔ آن، صف و شواهد بازیابی جداگانه بررسی شوند. [Core fallback 47311031572](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47311031572) از نوع workflow_dispatch و خارج از شمارش بومی است.
- فقط پایش موجود ادامه دارد؛ مبناها، cron، Watchdog، اعتبار و امتیاز رسمی مأموریت ۵۰ (۴۱٫۱٪) تغییر نکردند.

## ۲۰۲۶-۱۲-۰۴، ۱۴:۳۰ تهران: عبور از آستانهٔ فاصلهٔ بومی

- پنجرهٔ ثبت‌شدهٔ ۱۳:۳۱:۰۴ تهران به معیار تداوم نمی‌رسد. در اولین ۵۸ دقیقه و ۵۶ ثانیه پس از شروع، Team دوباره اجرای schedule نداشت و Core هیچ schedule در خود پنجره ثبت نکرد. آخرین اجرای بومی Core همان ۰۵:۱۷:۳۹ تهران است. هیچ‌یک از دو SHA تغییر نکرد.
- [Core run 47318116190](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47318116190) ساعت ۱۴:۱۰:۲۵ تهران، تلاش اول و verify/stage موفق بود، اما رویداد workflow_dispatch است؛ فقط شاهد مسیر پشتیبان، نه Native.
- گواهی استقلال صادر نمی‌شود. بررسی خواندنی رسیدن اجراهای بعدی، فاصله و هر شاهد علت یا بازیابی ادامه دارد؛ اجرای دستی، تعویض مبنا، تغییر زمان‌بندی و مصرف اضافی از این پایش انجام نشد. پیشرفت محصول مستقل از نتیجهٔ پنجره است و ۴۱٫۱٪ باقی ماند.

## ۲۰۲۶-۱۲-۰۴، ۱۷:۳۰ تهران: ثبت یک اجرای بومی جدید Core

- [Core run 47345892504](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47345892504)، ۱۷:۰۹:۲۱ تهران، روی مبنای ثابت Core، رویداد schedule و تلاش اول. verify و stage موفق و نامزد تازه‌ای در صف staging نبود. فاصله از اجرای بومی قبلی Core: ۱۱ ساعت و ۵۱ دقیقه و ۴۲ ثانیه.
- Team هنوز پس از اجرای ۱۳:۳۱:۰۴ رویداد بومی تازه ندارد. این شاهد بازگشت یک اجراست، نه تأیید تداوم یا بازگشایی پنجرهٔ ردشده. هیچ تنظیمی تغییر نکرد و مبلغ یا پیشرفت محصول تازه‌ای ثبت نشد.

## ۲۰۲۶-۱۲-۰۴، ۲۱:۰۳ تهران: قطع و بازگشت PostgreSQL در Staging ساختگی

- [Draft #158](https://github.com/rosaalibaba20-creator/baios-core/pull/158) روی `ff0e00e085155755e0c853e19de460aa0e6d06bd`، در [CI محیط آزمایشی 47388012207](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47388012207) موفق شد. هنگام قطع PostgreSQL، liveness برابر ۲۰۰ و readiness برابر ۵۰۳ بود. بعد از شروع پایگاه داده همان پردازهٔ API بدون راه‌اندازی دوباره آماده شد؛ خرید تکراری نشد، جداسازی دو کسب‌وکار حفظ شد و فروشنده گزارش مالک را نخواند. بازآفرینی کانتینرها و Restore در volume جدا نیز دوباره موفق بودند.
- اجرای اولیهٔ این تغییر روی `4e532413` در [CI محصول](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47387738594) با ۲۲ خطای Memory متوقف شد. لاگ نصب، OpenTelemetry API 1.46.0 را به جای نسخهٔ 1.45.3 نصب کرده بود و FastAPI 0.165.1 هنگام فراخوانی `get_logger` خطای نوع می‌داد. جفت نسخهٔ سازگار در پیش‌نویس تثبیت شد. در [CI محصول روی نسخهٔ اصلاحی](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47388025079) Memory با ۳۱۲ آزمون موفق تأیید شد؛ وضعیت نهایی آزمون مرورگر از همان Run خوانده شود.
- هیچ اجرای Native جدید در بررسی ۲۱:۰۰ مشاهده نشد. این آزمایش نه اجرای بومی است و نه استقرار واقعی. میزبان پایدار مجاز هنوز احراز نشده و امتیاز رسمی ۴۱٫۱٪ ماند. هیچ هزینهٔ جدید یا SOL مصرف نشد.

## ۲۰۲۶-۱۲-۰۴، ۲۱:۳۰ تهران: نهایی‌سازی شواهد CI پیش‌نویس Staging

- [CI محصول 47388025079](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47388025079)، رویداد `pull_request`، روی رأس دقیق `ff0e00e085155755e0c853e19de460aa0e6d06bd`، در تلاش اول موفق شد: ۳۱۲ حافظه، ۲۱۷ PostgreSQL بدون Skip، ۱ Chromium؛ مجموع ۵۳۰ آزمون موفق. [CI جداگانهٔ بسته](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47388012207) نیز روی همین نسخه، قطع و بازگشت PostgreSQL بدون راه‌اندازی دوبارهٔ API و بازیابی پشتیبان در volume جدا را تأیید کرد.
- قدم بعدی اجرای همین بسته روی میزبان پایدار مجاز است. شواهد آزمایشگاهی جانشین میزبان یا تأیید میدانی نیستند؛ پیشرفت رسمی ۴۱٫۱٪ و شرط تداوم بومی همچنان محقق نشده است. هیچ تغییری در main، GitHub Schedule یا Watchdog انجام نشد.

## ۲۰۲۶-۱۲-۰۴، ۲۳:۰۰ تهران: تأیید تلاش اول اجرای بومی دوم Team

- [Team run 47403552789](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47403552789)، ایجاد و شروع ثبت‌شدهٔ Run در ۱۸:۵۹:۳۷ UTC (۲۲:۲۹:۳۷ تهران)، روی پین `04e8a3301caf13548131b7ca91d7e7221eb5c20e`، رویداد `schedule` و تلاش اول. verify و [cycle](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47403552789/job/145288386306) موفق شدند. آزمون migration مخصوص PR در این رویداد اجرا نمی‌شود.
- فاصلهٔ ثبت Run از بومی قبلی Team، ۸:۵۸:۳۳ بود. [بومی Core](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47345892504) همان اجرای ۱۷:۰۹:۲۱ تهران است؛ [پشتیبان 47405471393](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47405471393) از نوع `workflow_dispatch` است و مستقل از شمارش بومی گزارش می‌شود. هیچ‌یک از اجراهای جدید پنجرهٔ ردشده را باز نمی‌کنند.
- لاگ cycle صف را `idle`، اجرای چهار نقش را سابقهٔ موفق، و Roadmap را به‌شکل ۱ تکمیل، ۷ غیرفعال و ۱۰ وابسته به گیت خارجی نشان داد. نه اجرای نقش تازه و نه انتشار تازه تأیید نشد. مانع میزبان پایدار و امتیاز رسمی ۴۱٫۱٪ تغییر نکردند.


## ۲۰۲۶-۱۲-۰۵، ۰۱:۳۰ تهران: اجرای بومی سوم Core

- [Core run 47430928577](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47430928577)، ۲۱:۴۰:۴۰ UTC روز ۴ دسامبر (۰۱:۱۰:۴۰ تهران روز ۵ دسامبر)، روی مبنای ثابت `10c3fd4cd48d58db9e4912be95ba988df88d36af`، رویداد `schedule` و تلاش اول. verify و [stage](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47430928577/job/145383810567) موفق شدند؛ لاگ stage نشان داد نامزد تازه‌ای در صف آماده‌سازی نبود.
- فاصله از بومی قبلی Core برابر ۸:۰۱:۱۹ است. [پشتیبان 47430058991](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47430058991) در ۰۱:۰۵:۱۴ تهران از نوع `workflow_dispatch` بود و در شمارش Native نیست. آخرین بومی Team همان [47403552789](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47403552789) است؛ مبنای آن تغییر نکرد.
- این اجرا نشان می‌دهد زمان‌بند بومی Core دوباره اجرا شده، اما فاصله از آستانهٔ ۴۵ دقیقه فراتر است و پنجرهٔ ردشده باز نشده. هیچ اجرای SOL یا انتشار تازهٔ Draft از این اجرا اثبات نشد. هر دو CI پیش‌نویس Staging #158 همچنان روی رأس ثبت‌شده موفق‌اند؛ میزبان پایدار و پیشرفت ۴۱٫۱٪ بدون تغییرند.

## ۲۰۲۶-۱۲-۰۵، ۰۵:۳۰ تهران: اجرای بومی سوم Team

- [Team run 47463327949](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47463327949)، ساعت ۰۵:۱۵:۰۳ تهران (۰۱:۴۵:۰۳ UTC)، روی پین `04e8a3301caf13548131b7ca91d7e7221eb5c20e` با رویداد `schedule` و تلاش اول موفق. فاصله از اجرای بومی قبلی: ۶:۴۵:۲۶، بیش از آستانهٔ ۴۵ دقیقه. verify و [cycle](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47463327949/job/145494114459) موفق؛ آزمون migration مخصوص PR اجرا نشد. صف `idle` بود، چهار نقش فقط سابقهٔ موفق داشتند و نقشهٔ راه ۱ تکمیل، ۷ غیرفعال و ۱۰ وابسته به گیت خارجی داشت. محصول یا Draft جدید تولید نشد.
- [Core run 47463359499](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47463359499)، ۰۵:۱۵:۱۹ تهران روی پین `10c3fd4cd48d58db9e4912be95ba988df88d36af` موفق اما از نوع `workflow_dispatch`، بدون نامزد staging. آخرین بومی Core همان [47430928577](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47430928577) در ۰۱:۱۰:۴۰ تهران است.
- پنجرهٔ ردشده به قوت خود باقی است. این شاهد بازگشت اجرای بومی Team است، نه رفع وقفه‌ها یا پذیرش ۲۴ ساعته. پیش‌نویس Staging #158 هنوز میزبان پایدار مجاز ندارد و امتیاز رسمی ۴۱٫۱٪ تغییر نکرد. هیچ تغییر main، زمان‌بندی، Watchdog یا فراخوانی SOL برای این بررسی انجام نشد.

## ۲۰۲۶-۱۲-۰۵، ۰۷:۰۰ تهران: اجرای بومی چهارم Core

- [Core run 47471545551](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47471545551)، ۰۶:۳۸:۲۱ تهران (۰۳:۰۸:۲۱ UTC)، روی پین `10c3fd4cd48d58db9e4912be95ba988df88d36af` با رویداد `schedule` و تلاش اول موفق. verify و [stage](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47471545551/job/145521120174) موفق بودند؛ نامزدی در صف staging نبود. فاصله از بومی قبلی Core ۵:۲۷:۴۱ بود، بیش از آستانهٔ ۴۵ دقیقه.
- [اجرای Core در ۰۶:۰۵:۱۸ تهران](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47468424758) پشتیبان از نوع `workflow_dispatch` بود و بومی به حساب نمی‌آید. آخرین بومی Team همان [47463327949](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47463327949) است.
- اجرای تازه شواهد بازگشت بومی است و پنجرهٔ ردشده را باز نمی‌کند. پیش‌نویس Staging #158 و شواهد CI ثابت‌اند؛ میزبان پایدار احراز نشده و امتیاز رسمی ۴۱٫۱٪ ماند. هیچ‌یک از دو main، زمان‌بندی یا Watchdog تغییر نکرد و SOL فراخوانی نشد.

## ۲۰۲۶-۱۲-۰۵، ۰۷:۳۵ تهران: پایدارسازی آزمون بازیابی Staging در عبور از نیمه‌شب

- [Draft #158](https://github.com/rosaalibaba20-creator/baios-core/pull/158)، رأس `4c03dc8747785252232adaaf02b5e2e7e9adbe26`. آزمون قبلاً در هر مرحله تاریخ جاری تهران را دوباره می‌گرفت؛ اگر بازیابی از نیمه‌شب عبور می‌کرد، گزارش روز دیگری را می‌سنجید. حالا تاریخ از زمان ثبت همان خرید ساختگی در پاسخ API استخراج و در آزمون قطع PostgreSQL، راه‌اندازی مجدد و بازیابی پشتیبان ثابت می‌ماند. API محصول تغییر نکرد.
- [CI بستهٔ Staging 47476506898](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47476506898) در تلاش اول موفق: پنج آزمون واحد ابزار بسته (دو رگرسیون تازه)، قطع و بازگشت PostgreSQL با همان پردازهٔ API، راه‌اندازی دوباره و بازیابی در volume جدا. [CI محصول 47476511027](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47476511027) در تلاش اول موفق: ۳۱۴ آزمون Memory، ۲۱۷ PostgreSQL و ۱ Chromium؛ مجموع ۵۳۲ آزمون محصول.
- میزبان پایدار مجاز هنوز احراز نشده و امتیاز رسمی ۴۱٫۱٪ ماند. هیچ‌یک از دو main، زمان‌بندی یا Watchdog تغییر نکرد؛ SOL استفاده نشد.

## ۲۰۲۶-۱۲-۰۵، ۱۲:۰۰ تهران: محدودکردن مقصد درخواست‌های آزمون Staging

- [Draft #158](https://github.com/rosaalibaba20-creator/baios-core/pull/158)، رأس `fde6434a1998b8ed789308cad8e2680cd980d4b7`. ابزار بررسی Staging فقط درخواست مستقیم به loopback می‌فرستد؛ تنظیمات پراکسی محیط و تغییر مسیر HTTP نمی‌توانند مقصد درخواست حامل اعتبار مصنوعی را عوض کنند. اصلاح فقط در ابزار تست است؛ هیچ توکن یا مجوز فعالی تغییر نکرد.
- [CI بستهٔ Staging 47499415970](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47499415970)، تلاش اول: ۶ آزمون ابزار، قطع و بازگشت PostgreSQL با همان پردازهٔ API، و بازیابی در volume جدا موفق. [CI محصول 47499421625](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47499421625)، تلاش اول: ۳۱۵ حافظه + ۲۱۷ PostgreSQL + ۱ Chromium، ۵۳۳ موفق.
- اجرای بومی جدیدی دیده نشد؛ [پشتیبان Core 47497289049](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47497289049) موفق اما `workflow_dispatch` بود. پذیرش استقلال، میزبان پایدار مجاز و پیشرفت رسمی ۴۱٫۱٪ تغییر نکردند. اقدام بعدی: تأیید میزبان مجاز برای اجرای بسته با دادهٔ ساختگی؛ main، Watchdog و زمان‌بندی تغییر نکردند، SOL فراخوانی نشد.

## ۲۰۲۶-۱۲-۰۵، ۱۲:۳۰ تهران: بازیابی مستقل از سرویس مبدأ

- [Draft #158](https://github.com/rosaalibaba20-creator/baios-core/pull/158)، رأس `1db9ba142127a34406e1618301e4740ddb4f4258`. [CI Staging 47502046958](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47502046958)، تلاش اول: ۶ آزمون ابزار موفق. پیش از Restore، مقصد Volume متفاوت و صفر جدول کاربردی داشت. پس از Restore، API و PostgreSQL مبدأ متوقف شدند و مقصد با همان دادهٔ ساختگی گزارش درست هر دو کسب‌وکار و رد دسترسی فروشنده را نشان داد. بازیابی از قطع آزمایشی PostgreSQL در همان پردازهٔ API نیز مجدداً تأیید شد.
- [CI محصول 47502052675](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47502052675)، تلاش اول: ۳۱۵ حافظه + ۲۱۷ PostgreSQL + ۱ Chromium، ۵۳۳ موفق. تغییر محدود به CI بسته و راهنما بود و کد محصول تغییر نکرد.
- اجرای بومی جدیدی دیده نشد؛ [پشتیبان Core 47501531101](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47501531101) موفق اما `workflow_dispatch` بود. هنوز میزبان مجاز پایدار احراز نشده و ۴۱٫۱٪ رسمی تغییر نکرد. main، Watchdog و زمان‌بندی تغییر نکردند و SOL فراخوانی نشد.

## ۲۰۲۶-۱۲-۰۵، ۱۳:۳۱:۰۴ تهران: پایان بازهٔ مشاهدهٔ استقلال ۲۴ساعته

- پنجره: ۴ دسامبر ۱۳:۳۱:۰۴ تا ۵ دسامبر ۱۳:۳۱:۰۴ تهران (هر دو ۱۰:۰۱:۰۴ UTC). هر دو مبنا ثابت ماندند: Core `10c3fd4cd48d58db9e4912be95ba988df88d36af` و Team `04e8a3301caf13548131b7ca91d7e7221eb5c20e`. شمارش فقط روی main، مبنای ثابت، workflow مربوط و تلاش اول است؛ مشاهده بعد از پایان پنجره انجام شد.
- Core: ۳ اجرای موفق `schedule` درون پنجره: [47345892504](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47345892504)، [47430928577](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47430928577)، [47471545551](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47471545551). طولانی‌ترین فاصلهٔ بومی داخل پنجره ۸:۰۱:۱۹. اولین اجرای بومی همان روز قبل از شروع پنجره بود و در شمارش نیست. ۲۸ اجرای موفق `workflow_dispatch`، از [47318116190](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47318116190) تا [47505863413](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47505863413)، جداگانه ثبت شدند و شاهد Native نیستند؛ آخرین stage نامزد آماده نداشت.
- Team: ۴ اجرای موفق `schedule`: [47311919905](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47311919905)، [47403552789](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47403552789)، [47463327949](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47463327949) و [47506474221](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47506474221). آخرین اجرا در ۱۳:۲۲:۳۱ تهران، ۸:۰۷:۲۸ پس از اجرای قبلی، verify و [cycle](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47506474221/job/145631843498) موفق؛ migration مخصوص PR اجرا نشد. صف `idle`، چهار نقش فقط سابقهٔ موفق و Roadmap غیراجرایی بود؛ اجرای تازهٔ نقش‌ها یا Draft جدید احراز نشد. طولانی‌ترین فاصلهٔ Team معادل ۸:۵۸:۳۳ بود. هیچ `workflow_dispatch` روی مبنای Team در این پنجره دیده نشد.
- **نتیجهٔ پذیرش: رد.** وقفه‌ها از آستانهٔ ۴۵ دقیقه عبور کردند؛ موفقیت اجراهای تکی و پشتیبان این معیار را جایگزین نمی‌کند. علت وقفه‌ها از شواهد GitHub معلوم نیست. مسیر انتشار مستقلِ پیشین ([Run 46977413049](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/46977413049) و [Core Draft #130](https://github.com/rosaalibaba20-creator/baios-core/pull/130)) تأیید جداگانه است و پذیرش پایداری نیست. پایش باقی می‌ماند؛ پنجرهٔ تازه اعلام نشد، هیچ زمان‌بند یا Watchdog و main تغییر نکرد و SOL فراخوانی نشد. امتیاز رسمی محصول ۴۱٫۱٪ و نبود میزبان پایدار مجاز بدون تغییر.

## ۲۰۲۶-۱۲-۰۵، ۱۴:۰۰ تهران: مرزبندی علت وقفهٔ بومی

- روی مبناهای ثابت، [Core، workflow 434646080](https://github.com/rosaalibaba20-creator/baios-core/blob/10c3fd4cd48d58db9e4912be95ba988df88d36af/.github/workflows/baios-agent-staging.yml) و [Team، workflow 434641782](https://github.com/rosaalibaba20-creator/baios-ai-team/blob/04e8a3301caf13548131b7ca91d7e7221eb5c20e/.github/workflows/autonomous-engine.yml) هر دو در API فعال‌اند. زمان‌بندی Core دقیقه‌های ۱۲، ۲۷، ۴۲ و ۵۷، و Team دقیقه‌های ۰۷، ۲۲، ۳۷ و ۵۲ است (UTC). این یعنی ۹۶ موعد اسمی برای هرکدام در ۲۴ ساعت، نه تضمین تحویل ۹۶ Run و نه امکان تطبیق یک‌به‌یک موعد با Run.
- در هر ۷ اجرای بومیِ مشاهده‌شده، فیلدهای `created_at` و `run_started_at` یکسان‌اند و آخرین به‌روزرسانی run حداکثر ۵۷ ثانیه پس از ثبت آن است. این شاهد، انتظار چندساعته در سطح Runهای **ثبت‌شده** را نشان نمی‌دهد؛ دربارهٔ زمان دقیق تحویل تریگر یا تریگرهای بدون Run چیزی اثبات نمی‌کند. [مستند GitHub دربارهٔ Schedule](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) امکان تأخیر را توضیح می‌دهد، نه علت این وقفه‌ها.
- [رخداد عمومی GitHub Actions](https://www.githubstatus.com/incidents/v78mpshn6902) ساعت ۰۲:۳۰ UTC روز ۴ دسامبر حل‌شده اعلام شد، بیش از هفت ساعت پیش از آغاز پنجرهٔ ۱۰:۰۱ UTC. نسبت‌دادن وقفهٔ بازه به این رخداد از شواهد عمومی ممکن نیست. برای تشخیص، پشتیبانی باید روی دو Workflow ID و بازهٔ دقیق UTC بررسی کند آیا تریگرهای زمان‌بندی اصلاً تولید یا پذیرفته شده‌اند و آیا بدون ساخت Run به تأخیر افتاده یا حذف شده‌اند. این یادداشت برای پروندهٔ پشتیبانی آماده است؛ تیکتی ارسال نشد و هیچ تنظیم یا مجوزی تغییر نکرد.

## ۲۰۲۶-۱۲-۰۵، ۱۵:۳۰ تهران: اجرای بومی تازهٔ Core پس از بسته‌شدن پنجره

- [Core run 47517005586](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47517005586)، ساعت ۱۵:۲۶:۲۳ تهران (۱۱:۵۶:۲۳ UTC)، مبنای ثابت `10c3fd4cd48d58db9e4912be95ba988df88d36af`، `schedule` و تلاش اول. verify و [stage](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47517005586/job/145664731750) موفق شدند؛ نامزد تأییدشده‌ای در صف آماده‌سازی نبود. فاصله از [اجرای بومی قبلی Core](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47471545551) برابر ۸:۴۸:۰۲ بود.
- این اجرا بعد از پایان پنجرهٔ ۲۴ساعته است و نتیجهٔ ردشده را عوض نمی‌کند. [پشتیبان 47514375743](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47514375743) از نوع `workflow_dispatch` بود و جداست. تازه‌ترین بومی Team همان [47506474221](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47506474221) است. پنجرهٔ تازه آغاز نشد؛ میزبان پایدار احراز نشده و پیشرفت رسمی ۴۱٫۱٪ ماند. هیچ تغییر main، زمان‌بندی یا Watchdog و هیچ فراخوانی SOL انجام نشد.

## ۲۰۲۶-۱۲-۰۵، ۲۲:۳۰ تهران: اجرای بومی جدید Team بعد از پنجره

- [اجرای 47555548215](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47555548215) ساعت ۲۲:۱۵:۰۶ تهران (۱۸:۴۵:۰۶ UTC)، روی مبنای ثابت `04e8a3301caf13548131b7ca91d7e7221eb5c20e`، از نوع `schedule` و تلاش اول بود. [verify](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47555548215/job/145784839269) و [cycle](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47555548215/job/145784917630) موفق بودند؛ دروازهٔ مهاجرت ویژهٔ PR اجرا نشد. زمان ایجاد و شروع برابر بود. فاصله از [اجرای بومی قبلی Team](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47506474221) ۸:۵۲:۳۵ بود.
- لاگ cycle: صف خالی، شاهد چهار نقش تاریخی، ۱۸ مأموریت برنامه‌ریزی‌شده (۱ پایان‌یافته، ۷ غیرفعال، ۱۰ وابسته به دروازهٔ خارجی) و `executable=False`. این اجرا شاهد آغاز کار جدید چهار نقش یا انتشار Draft تازه نیست.
- آخرین [اجرای بومی Core](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47517005586) همان ۱۵:۲۶:۲۳ تهران است. [پشتیبان Core 47553609134](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47553609134) از نوع `workflow_dispatch` و جداست. پنجرهٔ ردشده باز نشده، میزبان پایدار احراز نشده و پیشرفت رسمی ۴۱٫۱٪ ماند. این نوبت main، زمان‌بندی یا Watchdog تغییر نکرد و SOL فراخوانی نشد.

## ۲۰۲۶-۱۲-۰۶، ۰۰:۰۰ تهران: اجرای بومی جدید Core بعد از پنجره

- [Core run 47564403635](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47564403635)، ۲۳:۴۶:۱۳ تهران در ۵ دسامبر (۲۰:۱۶:۱۳ UTC)، `schedule` و تلاش اول روی `10c3fd4cd48d58db9e4912be95ba988df88d36af`؛ زمان ایجاد و شروع برابر. [verify](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47564403635/job/145812766643) و [stage](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47564403635/job/145812803718) موفق. فاصله از اجرای بومی قبلی Core ۸:۱۹:۵۰ بود.
- این اجرا بیرون از پنجرهٔ ردشده ثبت شد؛ آخرین اجرای بومی Team همان [47555548215](https://github.com/rosaalibaba20-creator/baios-ai-team/actions/runs/47555548215) است. [Core 47562809555](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47562809555) پشتیبان `workflow_dispatch` بود، نه بومی. پنجره باز نشد، میزبان پایدار احراز نشده و پیشرفت رسمی ۴۱٫۱٪ ماند؛ main، زمان‌بندی و Watchdog دست‌نخورده، بدون SOL.
