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
