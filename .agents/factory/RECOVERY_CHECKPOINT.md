# نقطه بازیابی (`RECOVERY_CHECKPOINT.md`)

- **Project ID:** `BAIOS-CDF-001`
- **Active Mission:** `AG-BAIOS-001`
- **Base Branch / SHA:** `main` (`10c3fd4`)
- **Working Branch:** `antigravity/core-development`
- **Previous Pushed Commit:** `503655b4ce7a94acbe8ce1080f7c4967c8e903f0`
- **Current State:** پیاده‌سازی پایه و گام دوم `Product AI Gateway` (Circuit Breaker تک‌پروب، پالایش کامل کلید/مقدار PII و اسرار، `AIGatewayMetrics`، مسیر `/v1/ai-gateway/metrics`، اتصال `/v1/insurance/renewals`، CLI `bootstrap.ai_gateway_cli`، محیط `.agents/environment.json` و حافظهٔ کارخانه) تکمیل و با ۳۲۸ تست حافظه‌ای و ارزیابی ۴/۴ تأیید شد.
- **Test Evidence (Local Windows):** `D:\.baios-venv\Scripts\python.exe -m pytest -q -m "not postgres"` -> `328 passed, 217 deselected in 5.86s`; `python -m bootstrap.ai_gateway_cli evaluate` -> `4/4 passed (100.0%)`.
- **Open Gates / Blockers:**
  1. بازکردن Draft PR در GitHub (`https://github.com/rosaalibaba20-creator/baios-core/pull/new/antigravity/core-development`) برای اجرای `tests.yml` (Memory + PostgreSQL 16 + Chromium).
  2. فعال‌سازی دستی ۳ اتوماسیون ایجادشده توسط مالک در `[Open Automations Dashboard](sidecar://dashboard)`.
- **Next Action:** Push نهایی روی `antigravity/core-development`، بازکردن Draft PR و بررسی نتایج CI گیت‌هاب روی رأس دقیق شاخه.
