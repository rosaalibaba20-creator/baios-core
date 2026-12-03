# IN-05 Sandbox migration and recovery

Scope: disposable synthetic PostgreSQL schema only. Never enable on a live customer database. Operator must provision registered fixtures and explicit BAIOS_IN05_SYNTHETIC_ONLY=1. The flag is not proof of physical isolation.

- Migration 1 adds nullable server-recorded refund timestamp. Legacy rows remain NULL; a scoped unknown refund yields INCONCLUSIVE. No invented backfill.
- Migration 2 adds nullable receipt result JSON. Legacy receipts remain unknown. Legacy non-JSON purchase audit is not considered independently verified. No automatic rewriting.
- Run governed store init inside the Core UoW; the version ledger and additive DDL commit together. Repeat is idempotent. Unknown ledger versions are rejected. No destructive downgrade; disable projection on a quiesced worker and restore a verified sandbox backup if rollback after commit is required.
- Explicit SandboxProjectionRuntime.enable() registers a projection handler; disable() stops that handler without removing data or changing Outbox. To recover missed events, enable and replay up to 100 explicit processed ClubActivityRecorded IDs per transaction; only registered fixtures, no redispatch or resetting delivery state. No automatic full backfill. Disable/enable requires a quiesced worker.
- Refund policy: all refunds count toward the purchase cap; the experiment includes only refunds recorded by the server before its exclusive end. Late entries remain in ledger but do not rewrite historical experiment evidence; unknown legacy timestamps fail closed. No client-supplied timestamp or production POS verification. Cost cutoff, full reconciliation, real consent, backup/restore exercise and production wiring are separate readiness gates.
