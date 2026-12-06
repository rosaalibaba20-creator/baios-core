# نقطه بازیابی (`RECOVERY_CHECKPOINT.md`)

- **Project ID:** `BAIOS-CDF-001`
- **Active Mission:** `AG-BAIOS-001`
- **Base Branch / SHA:** `main` (`10c3fd4`)
- **Working Branch:** `antigravity/core-development`
- **Latest Code Commit:** `4e80ab51aec08d184111965d72fc391953efb4b1` (مبتنی بر `503655b4ce7a94acbe8ce1080f7c4967c8e903f0`)
- **Independent Post-Fix Review (`A07`):** `PASS` روی `4e80ab5` (مکالمهٔ `7a785a13-3340-4db4-9c0e-a8f132e8a483`)
- **Test Evidence (Local Windows):** `D:\.baios-venv\Scripts\python.exe -m pytest -q -m "not postgres"` → `328 passed, 217 deselected in 5.46s`؛ `python -m bootstrap.ai_gateway_cli evaluate` → `4/4 passed (100.0%)`.
- **Browser Draft PR Subagent (`e4698246-d9f5-4ebf-8c72-8f1f0f60b5ec`):** متوقف در صفحهٔ ورود GitHub (`https://github.com/login` — `NEEDS_LOGIN`)؛ آمادهٔ ادامه با `send_message` پس از ورود کاربر.
- **Cloud Migration Status:** نشست فعلی روی میزبان محلی ویندوز (`CLIENT1` / `Remote Control`) اجرا می‌شود؛ محیط ابری `Google Antigravity Remote Agents` تنها از طریق `https://antigravity.google.com` و اتصال OAuth GitHub توسط کاربر قابل راه‌اندازی است. فایل `.agents/environment.json` برای `/env-setup` ابری آماده شده است.
- **Next Action:**
  1. ورود کاربر به GitHub در پنجرهٔ مرورگر (برای ساخت Draft PR از `antigravity/core-development` و اجرای CI) و/یا بازکردن پروژهٔ Remote Agent در `https://antigravity.google.com`.
  2. فعال‌سازی ۳ اتوماسیون ایجادشده در `[Open Automations Dashboard](sidecar://dashboard)`.
