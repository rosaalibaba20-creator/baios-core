# M85-01 acceptance evidence — 2026-12-04

Baseline: `10c3fd4cd48d58db9e4912be95ba988df88d36af`, [CI 47118723421](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/47118723421): 309 memory, 217 PostgreSQL, 1 browser passed. No final L4 certification.

ADR-084/085: Core (unit of work tests); EventBus (dispatcher idempotency); Domain Contract Sandbox (repository contract); retail (customer club enrollment, replay, report); API (role and input tests); Database (restore rehearsal); A1 (rule-based follow-up); Daily Value (four report counters). These are inspected source/test samples, not exhaustive acceptance. Open PRs 103/104/106 cover related A1 recovery/browser/snapshot; 127/128 consent; 146–148 tenant boundaries; 158 staging. Do not duplicate or merge automatically.

Gap: PostgreSQL job rejects skipped test cases, but memory and explicit browser test invocation do not. This candidate adds equivalent fail-closed checks for those two paths, including empty reports. Existing pytest failure behavior is preserved. Candidate CI must pass before review; no production deployment or real data.

Remaining: persistent consent evidence and withdrawal, exact-head review of existing candidates, target environment RTO/RPO, seller/owner acceptance with approved data and independent eight-component review. Investment score unchanged.
