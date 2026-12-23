"""Unit and PostgreSQL tests for baios_tenant_audit 12-month retention."""

from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest

from bootstrap.container import Container
from infrastructure.tenancy.postgres import (
    TENANT_AUDIT_RETENTION_DAYS,
    create_tenant_schema,
    purge_expired_tenant_audit,
    tenant_audit_cutoff,
    upgrade_tenant_schema,
)


class _DummySession:
    def is_active(self):
        return False


def test_tenant_audit_cutoff_defaults_to_365_days_utc():
    now = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)
    assert TENANT_AUDIT_RETENTION_DAYS == 365
    assert tenant_audit_cutoff(now=now) == now - timedelta(days=365)


@pytest.mark.parametrize("bad_days", [0, -1, True, False, 1.5, "365"])
def test_tenant_audit_cutoff_rejects_invalid_days(bad_days):
    with pytest.raises(ValueError, match="retention_days"):
        tenant_audit_cutoff(retention_days=bad_days)


def test_tenant_audit_cutoff_rejects_naive_datetime():
    with pytest.raises(ValueError, match="timezone-aware"):
        tenant_audit_cutoff(now=datetime(2026, 12, 23, 12, 0))


def test_purge_expired_tenant_audit_rejects_zero_tenant_and_requires_tx_for_apply():
    with pytest.raises(ValueError, match="non-zero UUID"):
        purge_expired_tenant_audit(_DummySession(), tenant_id=UUID(int=0))
    with pytest.raises(RuntimeError, match="active transaction"):
        purge_expired_tenant_audit(_DummySession(), apply=True)


@pytest.mark.postgres
def test_tenant_audit_upgrade_and_dry_run_purge_isolation(postgres_url):
    container = Container(postgres_url)
    session = container.database_provider.session
    run = container.unit_of_work.run

    tenant_a = uuid4()
    tenant_b = uuid4()
    actor_a = uuid4()
    actor_b = uuid4()
    legacy_req = uuid4()
    old_a = uuid4()
    fresh_a = uuid4()
    old_b = uuid4()
    now = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)

    # Create schema, simulate a legacy baios_tenant_audit table without recorded_at.
    from infrastructure.tenancy.customer_club import (
        create_tenant_club_schema,
        tenant_club_schema_is_ready,
    )

    def setup_legacy():
        create_tenant_schema(session)
        create_tenant_club_schema(session)
        with session.cursor() as cursor:
            cursor.execute("ALTER TABLE baios_tenant_audit DROP COLUMN recorded_at")
            cursor.execute(
                "INSERT INTO baios_tenant_audit (tenant_id, request_id, actor_id, action) "
                "VALUES (%s, %s, %s, %s)",
                (tenant_a, legacy_req, actor_a, "legacy.action"),
            )

    run(setup_legacy)
    assert container.database_provider.is_ready(additional_schema_check=tenant_club_schema_is_ready) is False

    # Upgrade is idempotent and preserves existing rows with a populated recorded_at.
    def upgrade_twice():
        upgrade_tenant_schema(session)
        upgrade_tenant_schema(session)
        with session.cursor() as cursor:
            cursor.execute(
                "SELECT action, recorded_at FROM baios_tenant_audit WHERE tenant_id=%s AND request_id=%s",
                (tenant_a, legacy_req),
            )
            row = cursor.fetchone()
            assert row is not None
            assert row["action"] == "legacy.action"
            assert row["recorded_at"] is not None

    run(upgrade_twice)
    assert container.database_provider.is_ready(additional_schema_check=tenant_club_schema_is_ready) is True

    def seed():
        with session.cursor() as cursor:
            cursor.execute(
                "INSERT INTO baios_tenant_audit (tenant_id, request_id, actor_id, action, recorded_at) "
                "VALUES (%s, %s, %s, %s, %s), (%s, %s, %s, %s, %s), (%s, %s, %s, %s, %s)",
                (
                    tenant_a, old_a, actor_a, "old.a", now - timedelta(days=366),
                    tenant_a, fresh_a, actor_a, "fresh.a", now - timedelta(days=10),
                    tenant_b, old_b, actor_b, "old.b", now - timedelta(days=400),
                ),
            )

    run(seed)

    # Dry-run reports eligible rows without deleting anything.
    dry = run(lambda: purge_expired_tenant_audit(session, now=now))
    assert dry["applied"] is False
    assert dry["eligible"] == 2
    assert dry["deleted"] == 0

    # Tenant-scoped apply deletes only tenant A's expired row.
    scoped = run(lambda: purge_expired_tenant_audit(session, now=now, apply=True, tenant_id=tenant_a))
    assert scoped["applied"] is True
    assert scoped["eligible"] == 1
    assert scoped["deleted"] == 1

    # Unscoped apply removes tenant B's expired row and leaves fresh + legacy rows.
    rest = run(lambda: purge_expired_tenant_audit(session, now=now, apply=True))
    assert rest["applied"] is True
    assert rest["eligible"] == 1
    assert rest["deleted"] == 1

    # Second run is a no-op.
    repeat = run(lambda: purge_expired_tenant_audit(session, now=now, apply=True))
    assert repeat["eligible"] == 0
    assert repeat["deleted"] == 0

    def remaining():
        with session.cursor() as cursor:
            cursor.execute("SELECT request_id FROM baios_tenant_audit ORDER BY action")
            return {row["request_id"] for row in cursor.fetchall()}

    assert run(remaining) == {legacy_req, fresh_a}
