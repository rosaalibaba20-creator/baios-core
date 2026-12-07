from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import UUID, uuid4

import pytest

from application.use_cases.business_memory import (
    BusinessMemoryService,
    MemoryConflict,
    MemoryConsentRequired,
    MemoryNotFound,
)
from bootstrap.container import Container
from domains.memory import MemoryConsent, MemoryEntry
from infrastructure.repositories.business_memory_repository import InMemoryBusinessMemoryRepository
from infrastructure.tenancy.business_memory import (
    PostgresTenantMemoryRepository,
    TenantMemoryOutbox,
    create_tenant_memory_schema,
)
from infrastructure.tenancy.postgres import create_tenant_schema
from shared.tenant_context import TenantContext


def _consent(
    granted_by: UUID,
    *,
    purpose: str = "owner_preferences",
    policy_version: str = "v1",
    granted_at: datetime | None = None,
    expires_at: datetime | None = None,
) -> MemoryConsent:
    now = granted_at or datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
    return MemoryConsent(
        consent_id=uuid4(),
        purpose=purpose,
        policy_version=policy_version,
        granted_by=granted_by,
        granted_at=now,
        expires_at=expires_at,
    )


def test_memory_consent_and_entry_invariants():
    actor = uuid4()
    tenant = uuid4()
    now = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
    consent = _consent(actor, granted_at=now, expires_at=now + timedelta(days=30))
    assert consent.is_active(at=now - timedelta(seconds=1)) is False
    assert consent.is_active(at=now + timedelta(days=1), required_purpose="owner_preferences") is True
    assert consent.is_active(at=now + timedelta(days=1), required_purpose="marketing") is False
    assert consent.is_active(at=now + timedelta(days=30)) is False

    revoked = consent.revoke(actor_id=actor, at=now + timedelta(hours=2))
    assert revoked.is_active(at=now + timedelta(hours=1)) is False
    second_actor = uuid4()
    assert revoked.revoke(actor_id=second_actor, at=now + timedelta(hours=5)) == revoked

    with pytest.raises(ValueError, match="nonzero UUID"):
        _consent(UUID(int=0), granted_at=now)
    with pytest.raises(ValueError, match="timezone-aware"):
        MemoryConsent(uuid4(), "owner_preferences", "v1", actor, datetime(2026, 12, 1))
    with pytest.raises(ValueError, match="expires_at"):
        _consent(actor, granted_at=now, expires_at=now)
    with pytest.raises(ValueError, match="Invalid memory key"):
        MemoryEntry(uuid4(), tenant, None, "preference", "Invalid Key!", "ok", consent, actor, now, now)
    for sensitive in ("Call 09123456789", "Bearer secret_token_12345", "sk-secret123456", "a@b.com", "nul\x00"):
        with pytest.raises(ValueError):
            MemoryEntry(uuid4(), tenant, None, "preference", "tone", sensitive, consent, actor, now, now)


@pytest.fixture
def memory_harness(request):
    backend = request.param
    pg_url = None
    if backend == "postgres":
        pg_url = request.getfixturevalue("postgres_url")
        container = Container(pg_url)
        session = container.database_provider.session
        container.unit_of_work.run(lambda: create_tenant_schema(session))
        container.unit_of_work.run(lambda: create_tenant_memory_schema(session))
    else:
        container = Container(backend="memory")

    current_time = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)

    def make_service(context: TenantContext, *, fresh: bool = False) -> BusinessMemoryService:
        active_container = Container(pg_url) if (fresh and pg_url is not None) else container
        if backend == "postgres":
            repo = PostgresTenantMemoryRepository(active_container.database_provider.session, context)
            outbox = TenantMemoryOutbox(repo.scope, context.tenant_id)
        else:
            repo = InMemoryBusinessMemoryRepository(active_container.database_provider.session.store)
            outbox = active_container.outbox_repository
        return BusinessMemoryService(repo, active_container.unit_of_work, outbox, clock=lambda: current_time)

    def advance_time(delta: timedelta) -> datetime:
        nonlocal current_time
        current_time = current_time + delta
        return current_time

    return backend, container, make_service, advance_time


@pytest.mark.parametrize("memory_harness", ["memory", pytest.param("postgres", marks=pytest.mark.postgres)], indirect=True)
def test_business_memory_consent_isolation_revocation_and_outbox(memory_harness):
    backend, container, make_service, advance_time = memory_harness
    tenant_a, tenant_b = uuid4(), uuid4()
    actor_a, actor_b = uuid4(), uuid4()
    ctx_a = TenantContext(tenant_a, actor_a)
    ctx_b = TenantContext(tenant_b, actor_b)
    svc_a = make_service(ctx_a)
    svc_b = make_service(ctx_b)

    # Role policy enforcement: reader and service cannot write or revoke.
    active_consent = _consent(actor_a, granted_at=datetime(2026, 12, 6, 10, 0, tzinfo=UTC))
    with pytest.raises(PermissionError):
        svc_a.record_memory(
            ctx_a,
            actor_kind="user",
            role="reader",
            memory_id=uuid4(),
            subject_id=None,
            kind="preference",
            key="report.tone",
            value="concise Persian summary",
            consent=active_consent,
            request_id=uuid4(),
        )
    with pytest.raises(PermissionError):
        svc_a.record_memory(
            ctx_a,
            actor_kind="service",
            role="writer",
            memory_id=uuid4(),
            subject_id=None,
            kind="preference",
            key="report.tone",
            value="concise Persian summary",
            consent=active_consent,
            request_id=uuid4(),
        )

    # Revoked / expired / mismatched-purpose consent fails closed before persistence.
    revoked_consent = active_consent.revoke(actor_id=actor_a, at=datetime(2026, 12, 6, 11, 0, tzinfo=UTC))
    with pytest.raises(MemoryConsentRequired):
        svc_a.record_memory(
            ctx_a,
            actor_kind="user",
            role="owner",
            memory_id=uuid4(),
            subject_id=None,
            kind="preference",
            key="report.tone",
            value="concise",
            consent=revoked_consent,
            request_id=uuid4(),
        )
    with pytest.raises(MemoryConsentRequired):
        svc_a.record_memory(
            ctx_a,
            actor_kind="user",
            role="owner",
            memory_id=uuid4(),
            subject_id=None,
            kind="preference",
            key="report.tone",
            value="concise",
            consent=active_consent,
            request_id=uuid4(),
            required_purpose="ads_targeting",
        )

    # Valid write + idempotent replay + conflict detection.
    mem_id = uuid4()
    req_id = uuid4()
    stored = svc_a.record_memory(
        ctx_a,
        actor_kind="user",
        role="owner",
        memory_id=mem_id,
        subject_id=None,
        kind="preference",
        key="report.tone",
        value="concise Persian summary",
        consent=active_consent,
        request_id=req_id,
        required_purpose="owner_preferences",
    )
    assert stored.memory_id == mem_id
    assert stored.tenant_id == tenant_a

    assert svc_a.get_memory(ctx_a, actor_kind="user", role="owner", memory_id=mem_id) == stored
    assert len(svc_a.list_active_memories(ctx_a, actor_kind="user", role="reader")) == 1
    before_grant = active_consent.granted_at - timedelta(seconds=1)
    assert svc_a.list_active_memories(ctx_a, actor_kind="user", role="reader", as_of=before_grant) == []

    replayed = svc_a.record_memory(
        ctx_a,
        actor_kind="user",
        role="owner",
        memory_id=mem_id,
        subject_id=None,
        kind="preference",
        key="report.tone",
        value="concise Persian summary",
        consent=active_consent,
        request_id=uuid4(),
    )
    assert replayed == stored

    with pytest.raises(MemoryConflict):
        svc_a.record_memory(
            ctx_a,
            actor_kind="user",
            role="owner",
            memory_id=mem_id,
            subject_id=None,
            kind="preference",
            key="report.tone",
            value="mutated value",
            consent=active_consent,
            request_id=uuid4(),
        )

    # Tenant B cannot read, list, or revoke Tenant A's memory even knowing mem_id.
    assert svc_b.get_memory(ctx_b, actor_kind="user", role="reader", memory_id=mem_id) is None
    assert svc_b.list_active_memories(ctx_b, actor_kind="user", role="reader") == []
    with pytest.raises(MemoryNotFound):
        svc_b.revoke_consent(ctx_b, actor_kind="user", role="owner", memory_id=mem_id, request_id=uuid4())

    # Expiry hides entry from reads/lists without deleting audit history.
    expiring_id = uuid4()
    expiring_consent = _consent(
        actor_a,
        granted_at=datetime(2026, 12, 6, 10, 0, tzinfo=UTC),
        expires_at=datetime(2026, 12, 6, 13, 0, tzinfo=UTC),
    )
    svc_a.record_memory(
        ctx_a,
        actor_kind="user",
        role="writer",
        memory_id=expiring_id,
        subject_id=actor_a,
        kind="instruction",
        key="daily.window",
        value="Prefer Tehran midnight boundaries",
        consent=expiring_consent,
        request_id=uuid4(),
    )
    assert len(svc_a.list_active_memories(ctx_a, actor_kind="user", role="reader")) == 2
    assert (
        svc_a.get_memory(
            ctx_a,
            actor_kind="user",
            role="reader",
            memory_id=expiring_id,
            as_of=datetime(2026, 12, 6, 13, 0, tzinfo=UTC),
        )
        is None
    )

    # Revoking consent hides entry immediately and persists across fresh container/repository.
    advance_time(timedelta(minutes=5))
    revoked_entry = svc_a.revoke_consent(
        ctx_a, actor_kind="user", role="owner", memory_id=mem_id, request_id=uuid4()
    )
    assert revoked_entry.consent.revoked_by == actor_a
    fresh_a = make_service(ctx_a, fresh=True)
    assert fresh_a.get_memory(ctx_a, actor_kind="user", role="reader", memory_id=mem_id) is None
    assert [m.memory_id for m in fresh_a.list_active_memories(ctx_a, actor_kind="user", role="reader")] == [
        expiring_id
    ]
    # Idempotent second revocation succeeds without changing revoked_at.
    assert (
        fresh_a.revoke_consent(ctx_a, actor_kind="user", role="owner", memory_id=mem_id, request_id=uuid4())
        == revoked_entry
    )

    # Verify Outbox messages do not contain raw memory value in payload.
    if backend == "memory":
        events = container.outbox_repository.get_unprocessed()
        assert len(events) == 3  # 2 BusinessMemoryRecorded + 1 BusinessMemoryConsentRevoked
        for event in events:
            assert "concise Persian summary" not in str(event.payload)
    else:
        with container.database_provider.session.cursor() as cursor:
            cursor.execute(
                "SELECT event_type, payload FROM baios_tenant_outbox WHERE tenant_id = %s",
                (tenant_a,),
            )
            rows = cursor.fetchall()
        assert [r["event_type"] for r in rows].count("BusinessMemoryRecorded") == 2
        assert [r["event_type"] for r in rows].count("BusinessMemoryConsentRevoked") == 1
        for row in rows:
            assert "concise Persian summary" not in str(row["payload"])


@pytest.mark.parametrize("memory_harness", ["memory", pytest.param("postgres", marks=pytest.mark.postgres)], indirect=True)
def test_business_memory_rollback_on_outbox_failure_and_concurrency(memory_harness, monkeypatch):
    _backend, _container, make_service, _advance = memory_harness
    tenant = uuid4()
    actor = uuid4()
    ctx = TenantContext(tenant, actor)
    svc = make_service(ctx)
    consent = _consent(actor, granted_at=datetime(2026, 12, 6, 10, 0, tzinfo=UTC))

    # Outbox failure rolls back memory persistence atomically.
    failed_id = uuid4()
    with monkeypatch.context() as patch:
        patch.setattr(svc.outbox_repository, "save", lambda _m: (_ for _ in ()).throw(RuntimeError("outbox down")))
        with pytest.raises(RuntimeError, match="outbox down"):
            svc.record_memory(
                ctx,
                actor_kind="user",
                role="owner",
                memory_id=failed_id,
                subject_id=None,
                kind="policy_note",
                key="audit.rule",
                value="Keep audit immutable",
                consent=consent,
                request_id=uuid4(),
            )
    assert svc.get_memory(ctx, actor_kind="user", role="reader", memory_id=failed_id) is None

    # Concurrent identical writes commit once without error.
    concurrent_id = uuid4()
    ready = Barrier(2)

    def write_once():
        ready.wait(timeout=5)
        return make_service(ctx, fresh=True).record_memory(
            ctx,
            actor_kind="user",
            role="writer",
            memory_id=concurrent_id,
            subject_id=None,
            kind="operational_fact",
            key="pilot.city",
            value="Hamedan retail pilot",
            consent=consent,
            request_id=uuid4(),
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(write_once)
        f2 = pool.submit(write_once)
        assert f1.result(timeout=10) == f2.result(timeout=10)

    # Revocation rollback on Outbox failure preserves active memory.
    with monkeypatch.context() as patch:
        patch.setattr(svc.outbox_repository, "save", lambda _m: (_ for _ in ()).throw(RuntimeError("outbox down")))
        with pytest.raises(RuntimeError, match="outbox down"):
            svc.revoke_consent(ctx, actor_kind="user", role="owner", memory_id=concurrent_id, request_id=uuid4())
    assert svc.get_memory(ctx, actor_kind="user", role="reader", memory_id=concurrent_id) is not None
