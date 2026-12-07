# نقطه بازیابی (`RECOVERY_CHECKPOINT.md`)

- **Project ID:** `BAIOS-CDF-001`
- **Active Mission:** `AG-BAIOS-005` (Post-171 Mission Engine Rebase, Integration & Acceptance)
- **Base Branch / SHA:** `main` (`3628252d4a491a40debc9b2f9f8b038dd0d3ef86`, merged PR #171, CI Run `47839738257` `success`)
- **Working Branch:** `antigravity/mission-ag-baios-004`
- **Draft PR:** https://github.com/rosaalibaba20-creator/baios-core/pull/170
- **Prior Rebase Verification Commit:** `56b6ac942a3014889628f1cdbcf080cb0d1e6cb4` (CI Run `47840695972` `success`)
- **Completed Post-171 Architectural Alignments:**
  - `src/shared/role_policy.py` + `src/domains/missions/policy.py` (centralized `mission.*` grants and delegation via `authorize_tenant_action`)
  - `src/domains/missions/events.py` + `src/infrastructure/outbox/outbox_processor.py` + `src/application/use_cases/mission_engine.py` (ADR-056 `version`/`correlation_id`/`causation_id`, `from_payload()`, `_EVENT_TYPES`)
  - `src/infrastructure/tenancy/mission_store.py` (`TenantMissionOutbox` + safe conditional `baios_tenant_outbox` envelope columns)
  - `tests/tests/test_mission_engine_post171_integration.py` + `tests/tests/test_postgres_restore.py` (`test_mission_engine_and_outbox_survive_logical_restore`)
  - `.github/workflows/tests.yml` (JUnit XML artifacts uploaded for `memory-junit`, `postgres-junit`, `browser-junit`)
- **Next Action:**
  1. اجرای ممیزی مستقل `A07/A14` روی تفاوت شاخهٔ `antigravity/mission-ag-baios-004` نسبت به `main` (`3628252`).
  2. پوش به `origin/antigravity/mission-ag-baios-004` (بدون force-push)، تأیید سبزشدن CI کامل همراه با Artifactهای JUnit روی SHA نهایی و ثبت شواهد در Draft PR #170 (بدون Merge در `main`).
