"""Unit and PostgreSQL tests for approved member anonymization & retention."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from application.use_cases.customer_club import CustomerClub, MemberNotFound
from application.use_cases.tenant_consent import (
    DELETION_REQUEST_COMPLETED,
    DELETION_REQUEST_PENDING,
    POLICY_VERSION,
    ConsentConflict,
    DeletionRequestNotFound,
    TenantConsent,
    business_days_cutoff,
)


class _ScriptedCursor:
    def __init__(self, script, statements):
        self._script = script
        self._statements = statements
        self.rowcount = 0
        self._row = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, statement, params=None):
        self._statements.append(statement)
        self._row, self.rowcount = next(self._script)

    def fetchone(self):
        return self._row


class _UnitOfWork:
    def is_active(self):
        return True

    def run(self, operation):
        return operation()


class _FakeScope:
    def __init__(self):
        self.audits = []

    def record_audit(self, request_id, action):
        self.audits.append((request_id, action))


class _Club:
    def __init__(self, script):
        self.unit_of_work = _UnitOfWork()
        self.statements = []
        shared = iter(script)
        session = type(
            "Session",
            (),
            {"cursor": lambda _self: _ScriptedCursor(shared, self.statements)},
        )()
        self.repository = type(
            "Repository",
            (),
            {"session": session, "tenant_id": uuid4(), "scope": _FakeScope()},
        )()


def test_business_days_cutoff_skips_weekends():
    # Monday 2026-12-21 minus 7 weekdays -> Thursday 2026-12-10.
    monday = datetime(2026, 12, 21, 10, 0, tzinfo=UTC)
    assert business_days_cutoff(monday, 7) == datetime(2026, 12, 10, 10, 0, tzinfo=UTC)
    assert business_days_cutoff(monday, 0) == monday
    with pytest.raises(ValueError, match="timezone-aware"):
        business_days_cutoff(datetime(2026, 12, 21, 10, 0), 7)
    with pytest.raises(ValueError, match="non-negative"):
        business_days_cutoff(monday, -1)


def test_execute_deletion_zero_operation_rejected_without_sql():
    club = _Club([])
    with pytest.raises(ConsentConflict):
        TenantConsent(club).execute_deletion(UUID(int=0), uuid4(), uuid4(), apply=True)
    assert club.statements == []


def test_execute_deletion_missing_request_raises_not_found():
    club = _Club([(None, 0)])
    with pytest.raises(DeletionRequestNotFound):
        TenantConsent(club).execute_deletion(uuid4(), uuid4(), uuid4(), apply=False)


def test_execute_deletion_dry_run_never_mutates_data():
    member_id = uuid4()
    club = _Club([
        ({"member_id": member_id, "status": DELETION_REQUEST_PENDING, "completed_at": None}, 1),
        ({"member_id": member_id, "anonymized_at": None}, 1),
    ])
    result = TenantConsent(club).execute_deletion(uuid4(), uuid4(), uuid4(), apply=False)
    assert result["dry_run"] is True
    assert result["status"] == DELETION_REQUEST_PENDING
    assert result["already_completed"] is False
    assert result["would_anonymize"] is True
    joined = "\n".join(club.statements).upper()
    assert "UPDATE " not in joined
    assert "INSERT " not in joined
    assert "DELETE " not in joined
    assert club.repository.scope.audits == []


def test_execute_deletion_already_completed_is_idempotent():
    member_id = uuid4()
    done_at = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)
    club = _Club([
        ({"member_id": member_id, "status": DELETION_REQUEST_COMPLETED, "completed_at": done_at}, 1),
    ])
    result = TenantConsent(club).execute_deletion(uuid4(), uuid4(), uuid4(), apply=True)
    assert result["status"] == DELETION_REQUEST_COMPLETED
    assert result["already_completed"] is True
    assert result["completed_at"] == done_at
    assert result["dry_run"] is False
    assert club.repository.scope.audits == []


@pytest.mark.postgres
def test_anonymization_upgrade_execution_rollback_isolation_and_cli(postgres_url, monkeypatch, capsys):
    from bootstrap import club_retention_cli
    from bootstrap.container import Container
    from infrastructure.tenancy.customer_club import (
        PostgresTenantClubRepository,
        TenantClubOutbox,
        create_tenant_club_schema,
        tenant_club_schema_is_ready,
        upgrade_tenant_club_schema,
    )
    from infrastructure.tenancy.postgres import create_tenant_schema
    from shared.tenant_context import TenantContext

    container = Container(postgres_url)
    session = container.database_provider.session
    container.unit_of_work.run(lambda: create_tenant_schema(session))
    container.unit_of_work.run(lambda: create_tenant_club_schema(session))

    # Simulate legacy schema before anonymization columns and status CHECK upgrade.
    def downgrade_to_legacy():
        with session.cursor() as cursor:
            cursor.execute("ALTER TABLE baios_tenant_club_members ALTER COLUMN mobile SET NOT NULL")
            cursor.execute("ALTER TABLE baios_tenant_club_members DROP COLUMN anonymized_at")
            cursor.execute("ALTER TABLE baios_tenant_club_deletion_requests DROP COLUMN completed_at")
            cursor.execute("ALTER TABLE baios_tenant_club_deletion_requests DROP COLUMN completed_by")
            cursor.execute(
                "ALTER TABLE baios_tenant_club_deletion_requests "
                "DROP CONSTRAINT baios_tenant_club_deletion_requests_status_check"
            )
            cursor.execute(
                "ALTER TABLE baios_tenant_club_deletion_requests "
                "ADD CHECK (status = 'pending_owner_policy')"
            )

    container.unit_of_work.run(downgrade_to_legacy)
    assert container.database_provider.is_ready(additional_schema_check=tenant_club_schema_is_ready) is False

    # Upgrade twice: idempotent and ready afterwards.
    container.unit_of_work.run(lambda: upgrade_tenant_club_schema(session))
    container.unit_of_work.run(lambda: upgrade_tenant_club_schema(session))
    assert container.database_provider.is_ready(additional_schema_check=tenant_club_schema_is_ready) is True

    tenant_a, actor_a = uuid4(), uuid4()
    tenant_b, actor_b = uuid4(), uuid4()
    ctx_a = TenantContext(tenant_a, actor_a)
    ctx_b = TenantContext(tenant_b, actor_b)
    repo_a = PostgresTenantClubRepository(session, ctx_a)
    repo_b = PostgresTenantClubRepository(session, ctx_b)
    club_a = CustomerClub(repo_a, container.unit_of_work, TenantClubOutbox(repo_a.scope, tenant_a))
    club_b = CustomerClub(repo_b, container.unit_of_work, TenantClubOutbox(repo_b.scope, tenant_b))
    lifecycle_a = TenantConsent(club_a)
    lifecycle_b = TenantConsent(club_b)

    mobile = "09000000055"
    member = lifecycle_a.enroll(
        mobile, "نام مصنوعی", consent=True, request_id=uuid4(),
        actor_id=actor_a, policy_version=POLICY_VERSION, operation_id=uuid4(),
    )
    lifecycle_a.activity(member.member_id, uuid4(), "purchase", request_id=uuid4())
    lifecycle_a.activity(member.member_id, uuid4(), "visit", request_id=uuid4())
    today = datetime.now(UTC).date()
    report_before = club_a.report(today - timedelta(days=1), today + timedelta(days=1))

    deletion_op = uuid4()
    assert lifecycle_a.request_deletion(
        member.member_id, deletion_op, actor_a, uuid4()
    ) == DELETION_REQUEST_PENDING

    # Retention summary shows counts only (zero PII).
    summary = lifecycle_a.retention_summary()
    assert summary["pending_deletion_requests"] == 1
    assert summary["overdue_deletion_requests"] == 0
    assert summary["anonymized_members"] == 0
    assert summary["inactive_members"] == 0
    assert mobile not in str(summary)
    assert "نام مصنوعی" not in str(summary)

    # Cross-tenant isolation: tenant B sees zeros and cannot execute tenant A's request.
    assert lifecycle_b.retention_summary()["pending_deletion_requests"] == 0
    with pytest.raises(DeletionRequestNotFound):
        lifecycle_b.execute_deletion(deletion_op, actor_b, uuid4(), apply=True)

    # CLI rejects zero UUIDs and abbreviated destructive flags before touching DB.
    zero_uuid = "00000000-0000-0000-0000-000000000000"
    for invalid_argv in (
        ["status", "--tenant-id", zero_uuid, "--actor-id", str(actor_a)],
        ["status", "--tenant-id", str(tenant_a), "--actor-id", zero_uuid],
        [
            "execute-deletion",
            "--tenant-id", str(tenant_a),
            "--actor-id", str(actor_a),
            "--operation-id", zero_uuid,
        ],
        [
            "execute-deletion",
            "--tenant-id", str(tenant_a),
            "--actor-id", str(actor_a),
            "--operation-id", str(deletion_op),
            "--app",
        ],
    ):
        with pytest.raises(SystemExit):
            club_retention_cli.main(invalid_argv)

    # CLI defaults to dry-run and changes nothing.
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    assert club_retention_cli.main([
        "execute-deletion",
        "--tenant-id", str(tenant_a),
        "--actor-id", str(actor_a),
        "--operation-id", str(deletion_op),
    ]) == 0
    dry_output = capsys.readouterr().out
    assert '"dry_run": true' in dry_output
    assert mobile not in dry_output
    assert club_a.lookup(mobile) is not None

    # Rollback safety: an audit write failure rolls back anonymization and consent withdrawal.
    original_record = repo_a.scope.record_audit

    def fail_audit(_request_id, _action):
        raise RuntimeError("simulated audit failure")

    repo_a.scope.record_audit = fail_audit
    with pytest.raises(RuntimeError, match="simulated audit failure"):
        lifecycle_a.execute_deletion(deletion_op, actor_a, uuid4(), apply=True)
    repo_a.scope.record_audit = original_record
    assert club_a.lookup(mobile) is not None
    with session.cursor() as cursor:
        cursor.execute(
            "SELECT status FROM baios_tenant_club_deletion_requests WHERE tenant_id=%s AND operation_id=%s",
            (tenant_a, deletion_op),
        )
        assert cursor.fetchone()["status"] == DELETION_REQUEST_PENDING

    # Explicit --apply executes anonymization atomically.
    assert club_retention_cli.main([
        "execute-deletion",
        "--tenant-id", str(tenant_a),
        "--actor-id", str(actor_a),
        "--operation-id", str(deletion_op),
        "--apply",
    ]) == 0
    apply_output = capsys.readouterr().out
    assert '"status": "completed"' in apply_output
    assert '"already_completed": false' in apply_output
    assert mobile not in apply_output
    assert "نام مصنوعی" not in apply_output

    # Identifiers hard-deleted, consent withdrawn, lookup/history hidden.
    with session.cursor() as cursor:
        cursor.execute(
            "SELECT mobile, first_name, anonymized_at FROM baios_tenant_club_members "
            "WHERE tenant_id=%s AND member_id=%s",
            (tenant_a, member.member_id),
        )
        row = cursor.fetchone()
    assert row["mobile"] is None
    assert row["first_name"] is None
    assert row["anonymized_at"] is not None
    assert club_a.lookup(mobile) is None
    with pytest.raises(MemberNotFound):
        lifecycle_a.history(member.member_id, limit=10, offset=0)

    # Aggregate accounting report counts stay intact.
    report_after = club_a.report(today - timedelta(days=1), today + timedelta(days=1))
    assert report_after == report_before

    # Idempotent retry preserves anonymized_at and completed_at.
    retry = lifecycle_a.execute_deletion(deletion_op, actor_a, uuid4(), apply=True)
    assert retry["already_completed"] is True
    assert retry["status"] == DELETION_REQUEST_COMPLETED

    # Re-enrollment with the same mobile later creates a brand-new unlinked member_id.
    reenrolled = lifecycle_a.enroll(
        mobile, "عضو جدید", consent=True, request_id=uuid4(),
        actor_id=actor_a, policy_version=POLICY_VERSION, operation_id=uuid4(),
    )
    assert reenrolled.member_id != member.member_id

    # Retention status reflects completed + anonymized counts (zero pending).
    final_summary = lifecycle_a.retention_summary()
    assert final_summary["pending_deletion_requests"] == 0
    assert final_summary["completed_deletion_requests"] == 1
    assert final_summary["anonymized_members"] == 1

    # Audit trail recorded the execution without PII.
    with session.cursor() as cursor:
        cursor.execute(
            "SELECT action FROM baios_tenant_audit WHERE tenant_id=%s AND action=%s",
            (tenant_a, "member.deletion_executed:allowed"),
        )
        assert cursor.fetchone() is not None
