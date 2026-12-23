# نقطه بازیابی (`RECOVERY_CHECKPOINT.md`)

- **Project ID:** `BAIOS-CORE-ANTIGRAVITY-001` (پس از `BAIOS-CDF-001`)
- **Base Branch / SHA:** `main` (`4f99016b66b7c1b52c48dce962068b827eec88ee`, ادغام‌شده تا PR #214 و #103 تا #106 / #126؛ CI سرشاخهٔ #214: [`51398267546`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51398267546): `553` Memory + `145` subtest + `19` staging `unittest` + `8` staging `pytest` + `287` PostgreSQL 16 + `2` Chromium = **869 موفق، صفر شکست، صفر skip، صفر annotation**؛ آخرین CI کامل‌شدهٔ `main`: [`51398473262`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51398473262) روی `dd3b42c`)
- **Working Branch:** `dev/l4-docs-sync-4f99016`
- **Completed Technical Milestones (PRs #179–#214 and #103–#106 / #126 on `main`):**
  - گارد انقضای Lease مأموریت (`#179`, `1f9dcc5`)
  - تعریف بازگشت بر مبنای روز تهران و پنهان‌سازی پس از لغو رضایت D01/D02 (`#180`, `cd008c7`)
  - وضعیت صریح `no_handler` اجراکننده (`#181`, `1a86d9e`)
  - پیامد HTTP scoped (`API-4`)، هم‌بستگی رزرو بودجه (`DB-4`) و اسکریپت‌های `backup.sh`/`restore_drill.sh` (`#182`, `8ac2dfc`)
  - رابط scoped باشگاه (`/tenant-club`) و تاریخچهٔ فعالیت (`#183`, `760ee07`)
  - ثبت‌کنندهٔ تمرین ۱۸مرحله‌ای HMD و نخستین مأموریت فقط‌خواندنی `CLUB-FOLLOW-UP` (`#184`, `e93c4f5`)
  - سرکوب آمار کم‌تعداد در مرز خارجی دروازهٔ مدل (`#185`, `38fcea9`)
  - ثبت درخواست حذف عضو scoped با وضعیت `pending_owner_policy` (`#186`, `dffb46e`)
  - دکمهٔ غیرمخرب ثبت درخواست حذف در `/tenant-club` و تمرین سرتاسری مرورگر D01/D02/A1/HMD-16 (`#187`, `a75b811`)
  - سخت‌سازی دفاعی P2: پالایش URI پایگاه‌داده (`postgres://`/`postgresql://`) در `sanitizer.py` و محافظت `Object.hasOwn` در هر دو `club.js` (`#188`, `4d0546f`)
  - بررسی جدول هفتم `baios_tenant_club_deletion_requests` در `deploy/staging/start.py`، بررسی منشأ A1 و رد ۴۰۳ فروشنده در `deploy/staging/probe.py` و تست محافظ `test_staging_schema_check.py` (`#189`, `73af43b`)
  - تصویب رسمی مالک در `docs/L4_HUMAN_ACTIONS_FA.md` (`#190`, `4059f38`)
  - اجرای خودکار آزمون‌های `deploy/staging/` (`14` تست `unittest` + `6` تست `pytest`) در جاب Memory و به‌روزرسانی نقطهٔ بازیابی (`#191`, `2e28c78`)
  - هم‌ترازسازی اسناد و کامنت آستانهٔ ۵ با مصوبات رسمی مالک (`#192`, `a5f0f03`)
  - اجرای ناشناس‌سازی درخواست حذف عضو با پیش‌فرض dry-run، `retention_summary` و `club_retention_cli.py` (`#193`, `5b69809`)
  - پاک‌سازی ۳۰روزهٔ پشتیبان‌ها با `BAIOS_BACKUP_MAX_AGE_DAYS` در `deploy/staging/backup.sh` (`#194`, `c113228`)
  - پاک‌سازی ۱۲ماههٔ `baios_access_audit` با پیش‌فرض dry-run و `audit_retention_cli.py` (`#195`, `f0996b3`)
  - بررسی ۷ جدول scoped، گزینهٔ `--require-checksum` و گزارش RTO/RPO در `deploy/staging/restore_drill.sh` (`#196`, `1977855`)
  - ستون `recorded_at`، ارتقای `upgrade_tenant_schema` در `start.py` و `purge_expired_tenant_audit` با پیش‌فرض dry-run (`#197`, `cf89c2a`)
  - ناشناس‌سازی پس از ۱۲ ماه بی‌فعالیتی (`anonymize_inactive_members`) و دستور `anonymize-inactive` در `club_retention_cli.py` (`#198`, `05a2925`)
  - اتصال `baios_tenant_audit` به `audit_retention_cli.py` با `--scope {access,tenant,all}` و rollback اتمیک (`#199`, `e1b1540`)
  - هم‌ترازسازی اسناد L4 و `BACKUP_RESTORE_DRILL_FA.md` با ادغام‌های #192 تا #198 (`#200`, `1fe0c86`)
  - اعتبارسنجی `Contract.customer` و حفظ سازگاری `from_storage` (`#201`, `4a77e35`)
  - محدودسازی `PostgresOutboxRepository.trace_request` و اعتبارسنجی `get_pending_ids` (`#202`, `ea69e81`)
  - بررسی `baios_tenant_audit.recorded_at` در `tenant_club_schema_is_ready` (`#203`, `2b38a44`)
  - محدودسازی `_ScopedJourneyOutbox.trace_request` (`#204`, `abeca12`)
  - رد UUID صفر `tenant_id` و `actor` در `OutcomeStore.__init__` (`#205`, `8a6a4ed`)
  - هم‌ترازسازی اسناد L4 و نقطهٔ بازیابی با ادغام‌های #199 تا #204 (`#206`, `347317d`)
  - رد UUID صفر `tenant_id` در `OutcomeProjection.__init__` (`#207`, `bc6068e`)
  - هم‌ترازسازی اسناد L4 و نقطهٔ بازیابی با ادغام‌های #205 تا #207 (`#208`, `ba49213`)
  - تجمیع ۸ فایل تست رگرسیون مرزی شمارهٔ موبایل از پیش‌نویس‌های منسوخ #108 تا #124 (`#209`, `1af56e5`؛ شاخه‌ها حفظ شدند)
  - تمرین بازیابی A1 با فرمان مستقل `process-outbox`، `delivered_ids` و ردیابی رد ۴۰۳ فروشنده (`#103`, `3c03539`)
  - آزمون مرورگر A1، بازپخش idempotent مراجعه و محافظ `ownerViewVersion` در `customer_club_assets/club.js` (`#104`, `68b70ba`)
  - الزامی‌کردن گزینه‌های صریح CLI خط مبنای بیمه (`#105`, `386520a`)
  - تابع کمکی مستقل `summarize_counts` در `report_summary.py` (`#126`, `8291e3d`)
  - مقایسهٔ بازه‌های باشگاه مشتریان از یک snapshot واحد با حفظ قاعدهٔ D01 (`#106`, `fe18acf`)
  - هم‌سان‌سازی محافظ `ownerViewVersion` و متن `owner_permission_required` در `tenant_club_assets/club.js` (`#210`, `7d49508`)
  - هم‌ترازسازی اسناد L4 و ماتریس با `fe18acf` (`#211`, `a5481de`)
  - ارتقای پین‌شدهٔ `actions/upload-artifact` به `v7.0.2` (`node24`) و حذف کامل هشدار deprecation (`#212`, `8d0c357`)
  - افزودن `allow_abbrev=False` و رد UUID صفر در `audit_retention_cli.py` و `club_retention_cli.py` (`#213`, `dd3b42c`)
  - افزودن `allow_abbrev=False` و رد UUID صفر در `mission_runner_cli.py` و `postgres_cli.py` (`#214`, `4f99016`)
- **Open Technical PR:** هیچ PR فنی بازی باقی نمانده است (فقط همین PR هم‌ترازسازی اسناد؛ پیش‌نویس‌های `#155` و `#157` خارج از MVP فعلی باز و دست‌نخورده‌اند).
- **L4 Status:** **HOLD / NO-GO** برای دادهٔ واقعی (`۰/۸` مؤلفه و `۰/۳۲` محور با تأیید مستقل انسانی؛ ۱۴ ردیف مصنوعی `HMD` و ۱ ردیف تاریخی `CI-BASE` در CSV `PASS` دارند).
- **Owner-Approved Policies (PR #190, `4059f38`, [L4_HUMAN_ACTIONS_FA.md](../../docs/L4_HUMAN_ACTIONS_FA.md)):**
  - سیاست نگهداری/حذف داده (۱۲ ماه بی‌فعالیتی، اجرای درخواست حذف تا ۷ روز کاری، پاک‌شدن از پشتیبان تا ۳۰ روز، ممیزی غیرشخصی تا ۱۲ ماه)
  - آستانهٔ رسمی آمار کم‌تعداد = **۵** (تأییدشده؛ دیگر موقت نیست)
  - اهداف بازیابی پایلوت: **RTO ≤ ۴ ساعت** و **RPO ≤ ۲۴ ساعت** (پشتیبان روزانه، تمرین فصلی)
- **Remaining Real-Data / Human Gates (Next Step):**
  1. رأی کتبی **بازبین انسان مستقل** روی هر ۸ جزء و ۳۲ محور پذیرش (فرم در `docs/L4_HUMAN_ACTIONS_FA.md`).
  2. تمرین پیوسته و پذیرش با **فروشنده و مالک واقعی مغازه** (تمرین شبیه‌سازی‌شده جای آن را نمی‌گیرد).
  3. **بازبینی حقوقی** متن رضایت و سیاست نگهداری/حذف.
  4. **تمرین بازیابی واقعی روی میزبان هدف** و مقایسه با سقف مصوب RTO ≤ ۴ ساعت / RPO ≤ ۲۴ ساعت.
  5. تصمیم دربارهٔ بستن یا بایگانی Draft PRهای قدیمی (`#138` تا `#174`).
