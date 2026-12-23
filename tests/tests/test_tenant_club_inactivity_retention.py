"""Unit and PostgreSQL tests for 12-month inactivity anonymization."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from application.use_cases.tenant_consent import (
    INACTIVITY_RETENTION_DAYS,
    POLICY_VERSION,
    TenantConsent,
)


class _Cursor:
    def __init__(self, rows):
        self._rows = rows
        self.executed = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params=()):
        self.executed.append((sql, params))

    def fetchall(self):
        return list(self._rows)


class _Session:
    def __init__(self, rows):
        self.cursor_obj = _Cursor(rows)

    def cursor(self):
        return self.cursor_obj


class _Scope:
    def __init__(self):
        self.audits = []

    def record_audit(self, request_id, action):
        self.audits.append((request_id, action))


class _Repo:
    def __init__(self, tenant_id, rows):
        self.tenant_id = tenant_id
        self.session = _Session(rows)
        self.scope = _Scope()


class _UoW:
    def run(self, fn):
        return fn()


class _Club:
    def __init__(self, repo):
        self.repository = repo
        self.unit_of_work = _UoW()


@pytest.mark.parametrize("bad_days", [0, -1, True, False, 1.5, "365"])
def test_anonymize_inactive_rejects_invalid_retention_days(bad_days):
    lifecycle = TenantConsent(_Club(_Repo(uuid4(), [])))
    with pytest.raises(ValueError, match="retention_days"):
        lifecycle.anonymize_inactive_members(uuid4(), uuid4(), retention_days=bad_days)


def test_anonymize_inactive_rejects_naive_as_of():
    lifecycle = TenantConsent(_Club(_Repo(uuid4(), [])))
    with pytest.raises(ValueError, match="timezone-aware"):
        lifecycle.anonymize_inactive_members(
            uuid4(), uuid4(), as_of=datetime(2026, 12, 23, 12, 0)
        )


def test_anonymize_inactive_dry_run_and_empty_apply_do_not_mutate_or_audit():
    repo = _Repo(uuid4(), [{"member_id": uuid4()}, {"member_id": uuid4()}])
    lifecycle = TenantConsent(_Club(repo))
    now = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)
    result = lifecycle.anonymize_inactive_members(uuid4(), uuid4(), as_of=now)
    assert result["dry_run"] is True
    assert result["retention_days"] == INACTIVITY_RETENTION_DAYS
    assert result["eligible_count"] == 2
    assert result["anonymized_count"] == 0
    assert result["cutoff"] == now - timedelta(days=365)
    assert all("UPDATE" not in sql for sql, _ in repo.session.cursor_obj.executed)
    assert repo.scope.audits == []

    empty_repo = _Repo(uuid4(), [])
    empty_lifecycle = TenantConsent(_Club(empty_repo))
    applied = empty_lifecycle.anonymize_inactive_members(
        uuid4(), uuid4(), as_of=now, apply=True
    )
    assert applied["dry_run"] is False
    assert applied["eligible_count"] == 0
    assert applied["anonymized_count"] == 0
    assert empty_repo.scope.audits == []


@pytest.mark.postgres
def test_anonymize_inactive_members_postgres_isolation_rollback_and_cli(
    postgres_url, monkeypatch, capsys
):
    from application.use_cases.customer_club import CustomerClub
    from bootstrap import club_retention_cli
    from bootstrap.container import Container
    from infrastructure.tenancy.customer_club import (
        PostgresTenantClubRepository,
        TenantClubOutbox,
        create_tenant_club_schema,
    )
    from infrastructure.tenancy.postgres import create_tenant_schema
    from shared.tenant_context import TenantContext

    container = Container(postgres_url)
    session = container.database_provider.session
    run = container.unit_of_work.run
    run(lambda: create_tenant_schema(session))
    run(lambda: create_tenant_club_schema(session))

    tenant_a, actor_a = uuid4(), uuid4()
    tenant_b, actor_b = uuid4(), uuid4()
    repo_a = PostgresTenantClubRepository(session, TenantContext(tenant_a, actor_a))
    repo_b = PostgresTenantClubRepository(session, TenantContext(tenant_b, actor_b))
    club_a = CustomerClub(repo_a, container.unit_of_work, TenantClubOutbox(repo_a.scope, tenant_a))
    club_b = CustomerClub(repo_b, container.unit_of_work, TenantClubOutbox(repo_b.scope, tenant_b))
    life_a = TenantConsent(club_a)
    life_b = TenantConsent(club_b)

    now = datetime.now(UTC)

    # Member A: joined 400 days ago, no activity -> eligible.
    old_no_act = life_a.enroll(
        "09000000101", "قدیمی بی‌فعالیت", consent=True, request_id=uuid4(),
        actor_id=actor_a, policy_version=POLICY_VERSION, operation_id=uuid4(),
    )
    # Member B: joined 400 days ago, activity 200 days ago -> active (keep).
    still_active = life_a.enroll(
        "09000000102", "عضو فعال", consent=True, request_id=uuid4(),
        actor_id=actor_a, policy_version=POLICY_VERSION, operation_id=uuid4(),
    )
    act_recent = uuid4()
    life_a.activity(still_active.member_id, act_recent, "purchase", request_id=uuid4())
    # Member C: joined 500 days ago, activity 370 days ago -> eligible, activity preserved.
    old_with_act = life_a.enroll(
        "09000000103", "قدیمی باخرید", consent=True, request_id=uuid4(),
        actor_id=actor_a, policy_version=POLICY_VERSION, operation_id=uuid4(),
    )
    act_old = uuid4()
    life_a.activity(old_with_act.member_id, act_old, "purchase", request_id=uuid4())
    # Member D in Tenant B: joined 500 days ago -> isolated from Tenant A.
    other_old = life_b.enroll(
        "09000000104", "مستأجر دیگر", consent=True, request_id=uuid4(),
        actor_id=actor_b, policy_version=POLICY_VERSION, operation_id=uuid4(),
    )

    def backdate():
        with session.cursor() as cur:
            cur.execute(
                "UPDATE baios_tenant_club_members SET joined_at=%s WHERE member_id=%s",
                (now - timedelta(days=400), old_no_act.member_id),
            )
            cur.execute(
                "UPDATE baios_tenant_club_members SET joined_at=%s WHERE member_id=%s",
                (now - timedelta(days=400), still_active.member_id),
            )
            cur.execute(
                "UPDATE baios_tenant_club_activities SET recorded_at=%s WHERE activity_id=%s",
                (now - timedelta(days=200), act_recent),
            )
            cur.execute(
                "UPDATE baios_tenant_club_members SET joined_at=%s WHERE member_id=%s",
                (now - timedelta(days=500), old_with_act.member_id),
            )
            cur.execute(
                "UPDATE baios_tenant_club_activities SET recorded_at=%s WHERE activity_id=%s",
                (now - timedelta(days=370), act_old),
            )
            cur.execute(
                "UPDATE baios_tenant_club_members SET joined_at=%s WHERE member_id=%s",
                (now - timedelta(days=500), other_old.member_id),
            )

    run(backdate)

    # CLI dry-run defaults to no mutation and prints zero PII.
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    assert club_retention_cli.main([
        "anonymize-inactive",
        "--tenant-id", str(tenant_a),
        "--actor-id", str(actor_a),
    ]) == 0
    dry_out = capsys.readouterr().out
    assert '"dry_run": true' in dry_out
    assert '"eligible_count": 2' in dry_out
    assert '"anonymized_count": 0' in dry_out
    assert "09000000101" not in dry_out
    assert "09000000103" not in dry_out

    # Audit failure rolls back anonymization and consent withdrawal.
    orig_audit = repo_a.scope.record_audit

    def fail_audit(_req, _act):
        raise RuntimeError("simulated audit failure")

    repo_a.scope.record_audit = fail_audit
    with pytest.raises(RuntimeError, match="simulated audit failure"):
        life_a.anonymize_inactive_members(actor_a, uuid4(), apply=True)
    repo_a.scope.record_audit = orig_audit
    assert club_a.lookup("09000000101") is not None
    assert club_a.lookup("09000000103") is not None

    # CLI --apply anonymizes only tenant A's two inactive members.
    assert club_retention_cli.main([
        "anonymize-inactive",
        "--tenant-id", str(tenant_a),
        "--actor-id", str(actor_a),
        "--apply",
    ]) == 0
    apply_out = capsys.readouterr().out
    assert '"dry_run": false' in apply_out
    assert '"eligible_count": 2' in apply_out
    assert '"anonymized_count": 2' in apply_out
    assert "09000000" not in apply_out

    # Active member and tenant B remain untouched; old member activity preserved.
    assert club_a.lookup("09000000101") is None
    assert club_a.lookup("09000000103") is None
    assert club_a.lookup("09000000102") is not None
    assert club_b.lookup("09000000104") is not None

    def inspect_db():
        with session.cursor() as cur:
            cur.execute(
                "SELECT member_id, mobile, first_name, anonymized_at "
                "FROM baios_tenant_club_members WHERE tenant_id=%s",
                (tenant_a,),
            )
            members = {r["member_id"]: r for r in cur.fetchall()}
            assert members[old_no_act.member_id]["mobile"] is None
            assert members[old_no_act.member_id]["first_name"] is None
            assert members[old_no_act.member_id]["anonymized_at"] is not None
            assert members[old_with_act.member_id]["mobile"] is None
            assert members[old_with_act.member_id]["first_name"] is None
            assert members[old_with_act.member_id]["anonymized_at"] is not None
            assert members[still_active.member_id]["anonymized_at"] is None
            cur.execute(
                "SELECT count(*) AS total FROM baios_tenant_club_activities "
                "WHERE tenant_id=%s AND member_id=%s",
                (tenant_a, old_with_act.member_id),
            )
            assert cur.fetchone()["total"] == 1
            cur.execute(
                "SELECT count(*) AS total FROM baios_tenant_audit "
                "WHERE tenant_id=%s AND action=%s",
                (tenant_a, "member.inactivity_anonymized:allowed"),
            )
            assert cur.fetchone()["total"] == 1

    run(inspect_db)

    # Repeat is a no-op.
    repeat = life_a.anonymize_inactive_members(actor_a, uuid4(), apply=True)
    assert repeat["eligible_count"] == 0
    assert repeat["anonymized_count"] == 0
