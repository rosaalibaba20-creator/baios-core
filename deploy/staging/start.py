"""Synthetic-only compose entry point for a dedicated staging database."""

import os
from urllib.parse import quote

import psycopg
import uvicorn
from bootstrap.container import Container
from infrastructure.database.schemas.postgres_schema import initialize_postgres_schema
from infrastructure.tenancy.customer_club import create_tenant_club_schema, upgrade_tenant_club_schema
from infrastructure.tenancy.postgres import create_tenant_schema, upgrade_tenant_schema
from presentation.http_api import create_app
from presentation.sandbox_identity import configured_identities

_ADVISORY_KEY = 68272503340


def initialize(url):
    # This deployment wrapper owns a fresh staging schema only. Do not use it
    # to adopt provisioned tenant tables or to migrate customer data.
    with psycopg.connect(url, autocommit=True, connect_timeout=5) as guard:
        guard.execute("SET lock_timeout = '20s'")
        guard.execute("SELECT pg_advisory_lock(%s)", (_ADVISORY_KEY,))
        container = Container(url)
        session = container.database_provider.session
        run = container.unit_of_work.run
        run(lambda: initialize_postgres_schema(session))

        def tenant_schema():
            with session.cursor() as cursor:
                cursor.execute("""CREATE TABLE IF NOT EXISTS baios_staging_schema (
                    version integer PRIMARY KEY CHECK (version = 1)
                )""")
                cursor.execute("SELECT version FROM baios_staging_schema WHERE version = 1")
                if cursor.fetchone() is not None:
                    upgrade_tenant_schema(session)
                    upgrade_tenant_club_schema(session)
                    cursor.execute("""
                        SELECT to_regclass('public.baios_tenant_club_consent') AS consent,
                               to_regclass('public.baios_tenant_club_deletion_requests') AS deletion_requests,
                               to_regclass('public.baios_tenant_club_members') AS members,
                               to_regclass('public.baios_tenant_club_activities') AS activities,
                               to_regclass('public.baios_tenant_outbox') AS outbox,
                               to_regclass('public.baios_tenant_audit') AS audit,
                               to_regclass('public.baios_tenant_resources') AS resources
                    """)
                    if not all(cursor.fetchone().values()):
                        raise RuntimeError("Staging tenant schema is incomplete")
                    return
            create_tenant_schema(session)
            create_tenant_club_schema(session)
            with session.cursor() as cursor:
                cursor.execute("INSERT INTO baios_staging_schema VALUES (1)")
        run(tenant_schema)
        return container


def main():
    password = os.environ["BAIOS_STAGING_DB_PASSWORD"]
    if len(password) < 32:
        raise RuntimeError("Generate staging credentials before starting")
    identities = configured_identities(os.environ["BAIOS_SANDBOX_IDENTITIES"])
    if any(not i.tenant_context or i.actor_kind != "user" for i in identities.values()):
        raise RuntimeError("Staging requires explicitly scoped synthetic users")
    url = "postgresql://baios_staging:" + quote(password, safe="") + "@db:5432/baios_staging"
    app = create_app(initialize(url), enable_tenant_club=True)
    uvicorn.run(app, host="0.0.0.0", port=8080, access_log=False, proxy_headers=False)


if __name__ == "__main__":
    main()
