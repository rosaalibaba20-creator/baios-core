# نقطه بازیابی (`RECOVERY_CHECKPOINT.md`)

- **Project ID:** `BAIOS-CORE-ANTIGRAVITY-001` (پس از `BAIOS-CDF-001`)
- **Base Branch / SHA:** `main` (`73af43b0c170eadc55ddc6604e0bc64a86bc9f3b`, ادغام‌شده تا PR #189، [CI `51200457232`](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/51200457232): `472` Memory + `280` PostgreSQL 16 + `2` Chromium، صفر شکست و صفر skip)
- **Working Branch:** `dev/l4-ci-staging-tests-and-handover`
- **Completed Technical Milestones (PRs #179–#189 on `main`):**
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
- **Current PR Scope:** اجرای خودکار آزمون‌های `deploy/staging/` (`14` تست `unittest` + `6` تست `pytest` برای `backup.sh`/`restore_drill.sh`) داخل جاب Memory در `.github/workflows/tests.yml` و هم‌ترازسازی اسناد شواهد و نقطهٔ بازیابی با `73af43b`.
- **L4 Status:** **HOLD / NO-GO** (`۰/۸` مؤلفه و `۰/۳۲` محور با تأیید مستقل انسانی).
- **Remaining Owner / Human Actions (Next Step):**
  1. بازبینی مستقل چهارمحوری (`REV-IND`) با ثبت هویت بازبین، SHA، یافته‌ها و رأی.
  2. تمرین پیوستهٔ ۱۸مرحله‌ای با نقش‌های واقعی (`HUMAN`) و ثبت با `deploy/staging/rehearsal_recorder.py`.
  3. تصویب سیاست نگهداری/حذف سخت یا ناشناس‌سازی و نحوهٔ اجرای درخواست‌های `pending_owner_policy`.
  4. تأیید آستانهٔ آمار کم‌تعداد (`5`) در `recommend_club_follow_up.py`.
  5. تصویب RTO/RPO عددی و اجرای تمرین واقعی بازیابی روی میزبان هدف.
  6. تصمیم دربارهٔ بستن یا بایگانی Draft PRهای قدیمی (`#138` تا `#174`).
