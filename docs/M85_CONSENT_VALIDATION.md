# Consent validation follow-up
Previous exact-head 5bba978: three CI success; actual nine XML reports 343 memory, 229 PostgreSQL, 1 browser, 22 targeted repeated, zero failure/error/skip. New candidate adds legacy synthetic schema upgrade, explicit policy for operation-ID clients and conflict rollback regression. Existing compatibility clients still lack explicit policy proof; single-organization enforcement remains open; a concurrent withdrawal/activity regression is added but not yet verified. No production authorization or merge.

Strict tenant enrollment now requires explicit policy and operation UUID; staging probe and tenant regressions updated. Legacy single-organization API still open; do not claim closure. Migration fix uses current schema. CI required.
