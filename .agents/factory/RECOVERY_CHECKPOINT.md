# نقطه بازیابی (`RECOVERY_CHECKPOINT.md`)

- **Project ID:** `BAIOS-CORE-ANTIGRAVITY-001` (پس از `BAIOS-CDF-001`)
- **Base Branch / SHA:** `main` (`2e28c78b721c36ec090ba388c9c40f304d9d9c75`, ادغام‌شده تا PR #190 و PR #191، [CI `51201910109`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51201910109): `472` Memory + `20` staging + `280` PostgreSQL 16 + `2` Chromium، صفر شکست و صفر skip)
- **Working Branch:** `docs/align-l4-owner-approvals-20261223`
- **Completed Technical Milestones (PRs #179–#191 on `main`):**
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
- **Current PR Scope:** هم‌ترازسازی اسناد L4، راهنمای پشتیبان/بازیابی و کامنت آستانهٔ ۵ در `recommend_club_follow_up.py` با مصوبات رسمی `docs/L4_HUMAN_ACTIONS_FA.md` و شاهد `2e28c78` (CI `51201910109`).
- **L4 Status:** **HOLD / NO-GO** برای دادهٔ واقعی (`۰/۸` مؤلفه و `۰/۳۲` محور با تأیید مستقل انسانی).
- **Owner-Approved Policies (PR #190, `4059f38`, [L4_HUMAN_ACTIONS_FA.md](../../docs/L4_HUMAN_ACTIONS_FA.md)):**
  - سیاست نگهداری/حذف داده (۱۲ ماه بی‌فعالیتی، اجرای درخواست حذف تا ۷ روز کاری، پاک‌شدن از پشتیبان تا ۳۰ روز، ممیزی غیرشخصی تا ۱۲ ماه)
  - آستانهٔ رسمی آمار کم‌تعداد = **۵** (تأییدشده؛ دیگر موقت نیست)
  - اهداف بازیابی پایلوت: **RTO ≤ ۴ ساعت** و **RPO ≤ ۲۴ ساعت** (پشتیبان روزانه، تمرین فصلی)
- **Remaining Real-Data / Human Gates (Next Step):**
  1. رأی کتبی **بازبین انسان مستقل** روی هر ۸ جزء و ۳۲ محور پذیرش (فرم در `docs/L4_HUMAN_ACTIONS_FA.md`).
  2. تمرین پیوسته و پذیرش با **فروشنده و مالک واقعی مغازه** (تمرین شبیه‌سازی‌شده جای آن را نمی‌گیرد).
  3. **بازبینی حقوقی** متن رضایت و سیاست نگهداری/حذف.
  4. **تمرین بازیابی واقعی روی میزبان هدف** و پیاده‌سازی اجرای حذف سخت/ناشناس‌سازی مطابق سیاست مصوب.
  5. تصمیم دربارهٔ بستن یا بایگانی Draft PRهای قدیمی (`#138` تا `#174`).
