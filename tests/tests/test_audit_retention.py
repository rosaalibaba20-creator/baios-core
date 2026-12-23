"""Unit and PostgreSQL tests for 12-month non-personal access audit retention."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from infrastructure.security.access_audit_repository import (
    AUDIT_RETENTION_DAYS,
    AccessDecision,
    InMemoryAccessAuditRepository,
)


def _decision(occurred_at):
    return AccessDecision(
        request_id=uuid4(),
        action="club_report",
        actor_role="owner",
        decision="allowed",
        occurred_at=occurred_at,
        actor_id="synthetic-owner",
        actor_kind="user",
        http_status=200,
    )


def test_in_memory_audit_retention_dry_run_and_apply():
    now = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)
    repo = InMemoryAccessAuditRepository()
    old = _decision(now - timedelta(days=AUDIT_RETENTION_DAYS + 1))
    boundary = _decision(now - timedelta(days=AUDIT_RETENTION_DAYS))
    fresh = _decision(now - timedelta(days=10))
    for item in (old, boundary, fresh):
        repo.record(item)

    dry = repo.purge_expired(as_of=now, apply=False)
    assert dry["dry_run"] is True
    assert dry["expired_count"] == 1
    assert dry["deleted_count"] == 0
    assert repo.get_by_request_id(old.request_id) is not None

    applied = repo.purge_expired(as_of=now, apply=True)
    assert applied["dry_run"] is False
    assert applied["expired_count"] == 1
    assert applied["deleted_count"] == 1
    assert repo.get_by_request_id(old.request_id) is None
    assert repo.get_by_request_id(boundary.request_id) is not None
    assert repo.get_by_request_id(fresh.request_id) is not None


def test_audit_retention_rejects_invalid_arguments():
    repo = InMemoryAccessAuditRepository()
    with pytest.raises(ValueError, match="positive"):
        repo.purge_expired(retention_days=0)
    with pytest.raises(ValueError, match="positive"):
        repo.purge_expired(retention_days=True)
    with pytest.raises(ValueError, match="timezone-aware"):
        repo.purge_expired(as_of=datetime(2026, 12, 23, 12, 0))


@pytest.mark.postgres
def test_postgres_audit_retention_and_cli(postgres_url, monkeypatch, capsys):
    from bootstrap import audit_retention_cli
    from bootstrap.container import Container

    container = Container(postgres_url)
    audit = container.repository_provider.access_audit_repository
    now = datetime.now(UTC)
    old = _decision(now - timedelta(days=366))
    fresh = _decision(now - timedelta(days=5))
    audit.record(old)
    audit.record(fresh)

    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    assert audit_retention_cli.main([]) == 0
    dry_out = capsys.readouterr().out
    assert '"dry_run": true' in dry_out
    assert '"expired_count": 1' in dry_out
    assert '"deleted_count": 0' in dry_out
    assert str(old.request_id) not in dry_out
    assert audit.get_by_request_id(old.request_id) is not None

    assert audit_retention_cli.main(["--apply"]) == 0
    apply_out = capsys.readouterr().out
    assert '"dry_run": false' in apply_out
    assert '"deleted_count": 1' in apply_out
    assert audit.get_by_request_id(old.request_id) is None
    assert audit.get_by_request_id(fresh.request_id) is not None


@pytest.mark.postgres
def test_postgres_audit_retention_cli_tenant_and_all_scopes(
    postgres_url, monkeypatch, capsys
):
    import json

    from bootstrap import audit_retention_cli
    from bootstrap.container import Container
    from infrastructure.tenancy.postgres import create_tenant_schema

    container = Container(postgres_url)
    session = container.database_provider.session
    run = container.unit_of_work.run
    run(lambda: create_tenant_schema(session))

    audit = container.repository_provider.access_audit_repository
    now = datetime.now(UTC)
    old_access = _decision(now - timedelta(days=366))
    fresh_access = _decision(now - timedelta(days=5))
    audit.record(old_access)
    audit.record(fresh_access)

    tenant_a, tenant_b = uuid4(), uuid4()
    actor = uuid4()
    old_a, fresh_a, old_b = uuid4(), uuid4(), uuid4()

    def seed_tenant_audit():
        with session.cursor() as cur:
            cur.execute(
                "INSERT INTO baios_tenant_audit "
                "(tenant_id, request_id, actor_id, action, recorded_at) "
                "VALUES (%s,%s,%s,%s,%s), (%s,%s,%s,%s,%s), (%s,%s,%s,%s,%s)",
                (
                    tenant_a, old_a, actor, "old.a", now - timedelta(days=370),
                    tenant_a, fresh_a, actor, "fresh.a", now - timedelta(days=3),
                    tenant_b, old_b, actor, "old.b", now - timedelta(days=400),
                ),
            )

    run(seed_tenant_audit)
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)

    # CLI rejects invalid scope/tenant flag combinations before touching DB.
    with pytest.raises(SystemExit):
        audit_retention_cli.main(["--tenant-id", str(tenant_a)])
    with pytest.raises(SystemExit):
        audit_retention_cli.main(
            ["--scope", "tenant", "--tenant-id", "00000000-0000-0000-0000-000000000000"]
        )
    with pytest.raises(SystemExit):
        audit_retention_cli.main(["--app"])

    # Dry-run --scope tenant reports only eligible count for tenant A.
    assert (
        audit_retention_cli.main(
            ["--scope", "tenant", "--tenant-id", str(tenant_a)]
        )
        == 0
    )
    dry_tenant = json.loads(capsys.readouterr().out)
    assert dry_tenant["dry_run"] is True
    assert dry_tenant["eligible"] == 1
    assert dry_tenant["deleted"] == 0
    assert str(old_a) not in json.dumps(dry_tenant)

    # Scoped --apply removes only tenant A's expired row.
    assert (
        audit_retention_cli.main(
            ["--scope", "tenant", "--tenant-id", str(tenant_a), "--apply"]
        )
        == 0
    )
    applied_tenant = json.loads(capsys.readouterr().out)
    assert applied_tenant["dry_run"] is False
    assert applied_tenant["deleted"] == 1

    # Dry-run --scope all reports both remaining expired rows without deleting.
    assert audit_retention_cli.main(["--scope", "all"]) == 0
    dry_all = json.loads(capsys.readouterr().out)
    assert dry_all["dry_run"] is True
    assert dry_all["access_audit"]["expired_count"] == 1
    assert dry_all["tenant_audit"]["eligible"] == 1

    # Atomic rollback check: if tenant purge fails inside --scope all --apply,
    # access audit row is NOT deleted.
    def fail_tenant(*args, **kwargs):
        raise RuntimeError("simulated tenant purge failure")

    monkeypatch.setattr(audit_retention_cli, "purge_expired_tenant_audit", fail_tenant)
    with pytest.raises(RuntimeError, match="simulated tenant purge failure"):
        audit_retention_cli.main(["--scope", "all", "--apply"])
    assert audit.get_by_request_id(old_access.request_id) is not None

    # Restore real purge and verify --scope all --apply deletes both cleanly.
    from infrastructure.tenancy.postgres import purge_expired_tenant_audit

    monkeypatch.setattr(
        audit_retention_cli, "purge_expired_tenant_audit", purge_expired_tenant_audit
    )
    assert audit_retention_cli.main(["--scope", "all", "--apply"]) == 0
    applied_all = json.loads(capsys.readouterr().out)
    assert applied_all["dry_run"] is False
    assert applied_all["access_audit"]["deleted_count"] == 1
    assert applied_all["tenant_audit"]["deleted"] == 1
    assert audit.get_by_request_id(old_access.request_id) is None
    assert audit.get_by_request_id(fresh_access.request_id) is not None

    def remaining_tenant_rows():
        with session.cursor() as cur:
            cur.execute("SELECT request_id FROM baios_tenant_audit")
            return {row["request_id"] for row in cur.fetchall()}

    assert run(remaining_tenant_rows) == {fresh_a}
