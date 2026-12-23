# نقطه بازیابی (`RECOVERY_CHECKPOINT.md`)

- **Project ID:** `BAIOS-CORE-ANTIGRAVITY-001` (پس از `BAIOS-CDF-001`)
- **Base Branch / SHA:** `main` (`bc6068e322d7c67db983ad41b8a3c28fadc2fc42`, ادغام‌شده تا PR #207؛ CI روی `main` برای `347317d`: [`51284881583`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51284881583)، CI سرشاخهٔ #207: [`51283668325`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51283668325): `535` Memory + `27` staging + `285` PostgreSQL 16 + `2` Chromium، صفر شکست و صفر skip)
- **Working Branch:** `docs/sync-l4-merges-205-207`
- **Completed Technical Milestones (PRs #179–#207 on `main`):**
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
- **Open Technical PR:** هیچ PR فنی بازی باقی نمانده است (فقط PR هم‌ترازسازی اسناد نهایی همین شاخه).
- **L4 Status:** **HOLD / NO-GO** برای دادهٔ واقعی (`۰/۸` مؤلفه و `۰/۳۲` محور با تأیید مستقل انسانی).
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
