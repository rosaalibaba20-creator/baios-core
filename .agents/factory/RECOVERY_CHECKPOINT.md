# نقطه بازیابی (`RECOVERY_CHECKPOINT.md`)

- **Project ID:** `BAIOS-CDF-001`
- **Active Mission:** `AG-BAIOS-006` (Mission Runner Worker, Scheduled Triggers & AI Budget Binding)
- **Base Branch / SHA:** `main` (`1f697a9699006d6ee6494adeebfba799e917f202`, merged PR #170, CI Run `47889619959` `success`)
- **Working Branch:** `antigravity/mission-ag-baios-006`
- **Implemented Modules:**
  - `src/domains/missions/schedule.py` + `src/domains/missions/__init__.py`
  - `src/application/use_cases/mission_runner.py`
  - `src/infrastructure/repositories/mission_repository.py` + `src/infrastructure/tenancy/mission_store.py` (`baios_tenant_mission_schedules`)
  - `src/bootstrap/mission_runner_cli.py`
  - `tests/tests/test_mission_runner_scheduler.py` + `tests/tests/test_postgres_restore.py` (`test_mission_schedule_and_runner_survive_logical_restore`)
- **Next Action:**
  1. تأیید تست‌های حافظه (`tests/tests`) و پوش به `origin/antigravity/mission-ag-baios-006`.
  2. باز کردن Draft PR روی GitHub و تأیید سبزشدن CI کامل (Memory + PostgreSQL + بازیابی منطقی + Chromium + JUnit XML).
