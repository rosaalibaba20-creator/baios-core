"""Additive, transactional IN-05 sandbox migrations; no production bootstrap.

The caller owns an active PostgreSQL UoW. No fabricated legacy values or
destructive downgrade. An interrupted migration rolls back schema and ledger.
"""

MIGRATIONS = {
    1: ("refund-recorded-at-v1",
        "ALTER TABLE in05_refund ADD COLUMN IF NOT EXISTS recorded_at timestamptz"),
    2: ("receipt-result-v2",
        "ALTER TABLE in05_http_receipt ADD COLUMN IF NOT EXISTS result jsonb"),
}


def apply_migrations(session, *, target):
    if not session.is_active():
        raise RuntimeError("Active sandbox migration transaction required")
    if target not in MIGRATIONS:
        raise ValueError("Unknown sandbox migration target")
    with session.cursor() as c:
        c.execute("SELECT pg_advisory_xact_lock(hashtextextended('baios.in05:' || current_schema(),0))")
        c.execute("""CREATE TABLE IF NOT EXISTS in05_schema_migration (
            version integer PRIMARY KEY, migration text NOT NULL,
            applied_at timestamptz NOT NULL DEFAULT clock_timestamp())""")
        c.execute("SELECT version,migration FROM in05_schema_migration ORDER BY version")
        existing={r["version"]:r["migration"] for r in c.fetchall()}
        if (any(v not in MIGRATIONS or MIGRATIONS[v][0]!=name for v,name in existing.items())
            or sorted(existing)!=list(range(1,max(existing,default=0)+1))):
            raise RuntimeError("Unknown or inconsistent IN-05 migration ledger")
        for version in range(1,target+1):
            if version in existing:
                continue
            name,ddl=MIGRATIONS[version]
            c.execute(ddl)
            c.execute("INSERT INTO in05_schema_migration(version,migration) VALUES (%s,%s)",(version,name))


def require_governed_schema(session):
    with session.cursor() as c:
        c.execute("SELECT to_regclass('in05_schema_migration') AS ledger")
        if not c.fetchone()["ledger"]:
            raise RuntimeError("IN-05 migration required")
        c.execute("SELECT version,migration FROM in05_schema_migration ORDER BY version")
        actual={r["version"]:r["migration"] for r in c.fetchall()}
    if actual!={v:spec[0] for v,spec in MIGRATIONS.items()}:
        raise RuntimeError("IN-05 migration required")
