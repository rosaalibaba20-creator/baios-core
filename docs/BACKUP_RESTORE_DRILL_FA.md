# پشتیبان‌گیری و تمرین بازیابی محیط استقرار

این سند تمرین پشتیبان‌گیری و بازیابی پایگاه PostgreSQL محیط
`deploy/staging` را روی همان میزبان و همان compose توضیح می‌دهد.
اهداف پایلوت تصویب‌شدهٔ مالک (مطابق
[اقدامات انسانی پذیرش L4](L4_HUMAN_ACTIONS_FA.md)، ۲۳ دسامبر ۲۰۲۶)
عبارت‌اند از **RTO حداکثر ۴ ساعت** و **RPO حداکثر ۲۴ ساعت** با
پشتیبان روزانه و تمرین بازیابی فصلی. این بسته ابزار و روش ثبت شاهد
را فراهم می‌کند تا زمان مشاهده‌شده با هدف مصوب مقایسه شود؛ تمرین
بازیابی روی میزبان هدف واقعی همچنان باز است و اندازه‌گیری آزمایشگاهی
جای آن را نمی‌گیرد. نگه‌داری پیش‌فرض ۱۴ نسخه نیز باید با سیاست
پاک‌شدن درخواست‌های حذف از پشتیبان (حداکثر ۳۰ روز) هماهنگ بماند.

> English summary: `backup.sh` takes a custom-format `pg_dump` from the
> running compose `db` service; `restore_drill.sh` restores it into a
> separate drill database (never the live one without an explicit flag
> plus confirmation), then checks club/consent/outbox/audit row counts
> and prints the observed restore time. Owner-approved pilot targets
> (`docs/L4_HUMAN_ACTIONS_FA.md`) are **RTO ≤ 4h** and **RPO ≤ 24h**
> (daily backups, quarterly drills); the real target-host drill stays open.

## پیش‌نیاز

- همان میزبان مجاز محیط staging با Docker Compose و پشتهٔ در حال اجرا
  (`db` و `api`)؛ فایل محلی `.staging.env` ساخته‌شده با `init_env.py`.
- هیچ رازی در فرمان‌ها چاپ یا در Git ثبت نمی‌شود؛ اسکریپت‌ها فقط نام
  متغیرها را می‌شناسند. خروجی پشتیبان دادهٔ واقعی دارد: آن را بیرون
  از مخزن، با مجوز `0600` نگه دارید و نسخهٔ رمزنگاری‌شدهٔ خارج از
  میزبان را طبق تصمیم مالک جدا ترتیب دهید؛ تمرین CI جایگزین آن نیست.
- هرگز برای توقف عادی از `docker compose down --volumes` استفاده
  نکنید؛ volume نام‌دار `staging-db` داده را نگه می‌دارد.

## گام‌های تمرین

۱. پشتیبان بگیرید (پیش‌فرض: `~/baios-staging-backups`، نگه‌داری
چرخشی ۱۴ نسخه و سقف زمانی `BAIOS_BACKUP_MAX_AGE_DAYS` پیش‌فرض **۳۰ روز**
مطابق سیاست مالک؛ با `BAIOS_BACKUP_DIR`، `BAIOS_BACKUP_KEEP` و
`BAIOS_BACKUP_MAX_AGE_DAYS` قابل تنظیم):

```bash
bash deploy/staging/backup.sh
```

خروجی موفق نام فایل زمان‌دار `baios_staging-<UTC>.dump` و فایل
چک‌سام `.sha256` کنار آن است. شکست با پیام `FAIL` و کد خروج غیرصفر
مشخص می‌شود و فایل ناقص باقی نمی‌ماند. فایل‌های قدیمی‌تر از سقف سنی
حتی اگر جزو تعداد `BAIOS_BACKUP_KEEP` باشند پاک می‌شوند؛ فایل تازه
تولیدشده هرگز در همان اجرا حذف نمی‌شود (PR #194).

۲. بازیابی را در پایگاه جداگانهٔ تمرین انجام دهید (مقصد پیش‌فرض
`baios_staging_restore_drill_<timestamp>` است و پایگاه زنده
`baios_staging` دست نمی‌خورد):

```bash
bash deploy/staging/restore_drill.sh \
  --require-checksum --require-tenant-club --enforce-rto \
  ~/baios-staging-backups/baios_staging-<UTC>.dump
```

اسکریپت چک‌سام را بررسی (با `--require-checksum` نبود `.sha256` یا
ابزار `sha256sum` خطا می‌دهد)، پایگاه تمرین را تازه می‌سازد، با
`pg_restore --exit-on-error --single-transaction` بازیابی می‌کند،
شمارش ۵ جدول قدیمی (`baios_club_members`، `baios_club_activities`،
`baios_club_consent_evidence`، `baios_outbox` و `baios_access_audit`)،
بیشینهٔ نسخهٔ `baios_schema_migrations` و ۷ جدول scoped باشگاه و
مستأجر (`baios_tenant_club_members`، `baios_tenant_club_activities`،
`baios_tenant_club_consent`، `baios_tenant_club_deletion_requests`،
`baios_tenant_resources`، `baios_tenant_outbox` و `baios_tenant_audit`)
را چاپ می‌کند، و وضعیت **RTO** (`BAIOS_RTO_TARGET_SECONDS`، پیش‌فرض
`14400` ثانیه = ۴ ساعت) و **RPO** (`BAIOS_RPO_TARGET_SECONDS`، پیش‌فرض
`86400` ثانیه = ۲۴ ساعت) را گزارش می‌دهد (PR #196). برای حذف خودکار
پایگاه تمرین پس از بررسی، `--drop-target-after` را اضافه کنید.

بازیابی روی پایگاه زنده فقط با هر دو شرط ممکن است و کار تمرین نیست:
پرچم `--i-understand-this-overwrites-live-db` و متغیر
`BAIOS_RESTORE_CONFIRM=baios_staging`. بدون هر دو، اسکریپت رد می‌کند.

۳. نتیجه را در صورت‌جلسهٔ تمرین ثبت کنید (جدول زیر) و شمارش‌ها را با
مبدأ مقایسه کنید؛ در صورت امکان `probe.py verify` را روی محیط جدا
اجرا کنید. زمان مشاهده‌شده جدا از هدف RTO ثبت می‌شود؛ مبنای RPO
فاصلهٔ آخرین دادهٔ قابل مشاهده در نسخهٔ بازیابی‌شده است.

## چک‌لیست ثبت تمرین

| مورد | مقدار |
| --- | --- |
| تاریخ و مسئول تمرین | |
| SHA نسخهٔ مستقر | |
| فایل پشتیبان و زمان آن (UTC) | |
| زمان شروع بازیابی و زمان آماده‌شدن | |
| زمان مشاهده‌شدهٔ بازیابی (ثانیه) | |
| هدف RTO مصوب مالک (اگر تصویب شده) | |
| مبنای RPO: آخرین دادهٔ قابل مشاهده | |
| شمارش جدول‌های کلیدی و نسخهٔ migration | |
| نتیجه: موفق / ناموفق و علت | |
| اقدام بعدی و مسئول آن | |

- [ ] پشتیبان با `SUCCESS` تمام شد و چک‌سام دارد.
- [ ] بازیابی در پایگاه جدا انجام شد، نه روی پایگاه زنده.
- [ ] شمارش باشگاه/رضایت با مبدأ برابر است.
- [ ] زمان مشاهده‌شده ثبت و با هدف مصوب (در صورت وجود) مقایسه شد.
- [ ] پایگاه تمرین حذف یا برای بررسی نگه داشته و تکلیفش روشن شد.
- [ ] نسخهٔ رمزنگاری‌شدهٔ خارج از میزبان طبق تصمیم مالک بررسی شد.

## محدودیت‌ها

- این ابزار پشتیبان منطقی (`pg_dump`) است، نه بازیابی نقطه‌ای
  (PITR/WAL)؛ اگر RPO مصوب به آن نیاز داشته باشد، طراحی جدا لازم است.
- زمان‌بندی خودکار (cron/systemd timer) و انتقال خارج از میزبان در
  این بسته نیست و به تصمیم مالک و میزبان مورد تأیید بستگی دارد.
- تست خودکار `deploy/staging/test_backup_restore_scripts.py` منطق
  اسکریپت‌ها را با stub بررسی می‌کند؛ شاهد نهایی، اجرای واقعی تمرین
  روی میزبان مورد تأیید و ثبت صورت‌جلسه است.
