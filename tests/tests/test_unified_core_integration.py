from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
import json
from threading import Event
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
import pytest

from application.use_cases.business_memory import BusinessMemoryService
from application.use_cases.customer_club import MembershipConsentRequired
from application.use_cases.single_consent import SingleConsent
from bootstrap.container import Container
from domains.customer_club.events import ClubActivityRecorded, ClubMemberEnrolled
from domains.memory import BusinessMemoryConsentRevoked, BusinessMemoryRecorded, MemoryConsent
from infrastructure.database.schemas import postgres_schema
from infrastructure.outbox.outbox_message import OutboxMessage
from infrastructure.outbox.outbox_processor import OutboxProcessor
from infrastructure.outbox.postgres_outbox_repository import (
    PostgresOutboxEnvelopeStore,
    PostgresOutboxRepository,
    create_outbox_envelope_schema,
)
from infrastructure.repositories.business_memory_repository import InMemoryBusinessMemoryRepository
from infrastructure.tenancy.business_memory import (
    PostgresTenantMemoryRepository,
    TenantMemoryOutbox,
    create_tenant_memory_schema,
)
from infrastructure.tenancy.customer_club import create_tenant_club_schema
from infrastructure.tenancy.postgres import create_tenant_schema
from presentation.customer_club_api import MEMBERS_PATH, RECOMMENDATION_PATH
from presentation.http_api import create_app
from presentation.tenant_club_api import MEMBERS as TENANT_MEMBERS
from shared.role_policy import require_permission
from shared.tenant_context import TenantContext


def test_unified_role_policy_preserves_b02_and_memory_grants():
    for kind, role, action in (
        ("user", "reader", "member.lookup"),
        ("user", "reader", "memory.read"),
        ("user", "writer", "consent.withdraw"),
        ("user", "writer", "memory.write"),
        ("user", "writer", "memory.revoke"),
        ("user", "owner", "report.aggregate"),
        ("user", "owner", "memory.read"),
        ("user", "owner", "memory.write"),
        ("user", "owner", "memory.revoke"),
    ):
        require_permission(kind, role, action)

    for kind, role, action in (
        ("user", "reader", "consent.withdraw"),
        ("user", "reader", "memory.write"),
        ("user", "reader", "memory.revoke"),
        ("user", "writer", "report.aggregate"),
        ("user", "owner", "consent.withdraw"),
        ("user", "owner", "member.enroll"),
        ("service", "owner", "memory.read"),
    ):
        with pytest.raises(PermissionError):
            require_permission(kind, role, action)


def test_unified_b01_single_consent_cross_member_operation_conflict_and_gateway_flow(monkeypatch):
    container = Container(backend="memory")
    actors = [
        {"id": "seller-01", "kind": "user", "role": "writer", "token": "u-writer"},
        {"id": "reader-01", "kind": "user", "role": "reader", "token": "u-reader"},
        {"id": "owner-01", "kind": "user", "role": "owner", "token": "u-owner"},
    ]
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps(actors))
    writer_h = {"Authorization": "Bearer u-writer"}
    owner_h = {"Authorization": "Bearer u-owner"}
    reader_h = {"Authorization": "Bearer u-reader"}

    op_id = uuid4()
    grant = {
        "mobile": "09000000081",
        "consent": True,
        "policy_version": "sandbox-v1",
        "operation_id": str(op_id),
    }

    with TestClient(create_app(container)) as client:
        enrolled = client.post(MEMBERS_PATH, json=grant, headers=writer_h)
        assert enrolled.status_code == 200
        enroll_req_id = enrolled.headers["X-Request-ID"]
        member_id = enrolled.json()["member_id"]

        # B01: conflicting operation_id on another mobile rolls back member, evidence, and outbox.
        conflict = client.post(
            MEMBERS_PATH,
            json={**grant, "mobile": "09000000082"},
            headers=writer_h,
        )
        assert conflict.status_code == 409
        assert container.customer_club.lookup("09000000082") is None

        # B01: reusing the same operation_id for withdrawal on that member yields 409 (never 500).
        withdraw_conflict = client.post(
            f"{MEMBERS_PATH}/{member_id}/consent/withdraw",
            json={"operation_id": str(op_id)},
            headers=writer_h,
        )
        assert withdraw_conflict.status_code == 409

        # B01: second member cannot reuse member_1's enrollment operation_id for withdrawal (409, never 500).
        second = client.post(
            MEMBERS_PATH,
            json={**grant, "mobile": "09000000089", "operation_id": str(uuid4())},
            headers=writer_h,
        )
        assert second.status_code == 200
        second_id = second.json()["member_id"]
        cross_member_conflict = client.post(
            f"{MEMBERS_PATH}/{second_id}/consent/withdraw",
            json={"operation_id": str(op_id)},
            headers=writer_h,
        )
        assert cross_member_conflict.status_code == 409

        activity_id = uuid4()
        act_resp = client.post(
            f"{MEMBERS_PATH}/{member_id}/activities",
            json={"activity_id": str(activity_id), "kind": "purchase"},
            headers=writer_h,
        )
        assert act_resp.status_code == 200
        act_req_id = act_resp.headers["X-Request-ID"]

        # PR167 AI Gateway provenance + metrics RBAC.
        rec = client.get(
            RECOMMENDATION_PATH,
            params={"from_date": "2026-12-07", "to_date": "2026-12-07"},
            headers=owner_h,
        )
        assert rec.status_code == 200
        assert rec.headers["X-AI-Source"] == "rule_based"
        assert client.get("/v1/ai-gateway/metrics", headers=reader_h).status_code == 403
        metrics = client.get("/v1/ai-gateway/metrics", headers=owner_h)
        assert metrics.status_code == 200
        assert metrics.headers["Cache-Control"] == "no-store"
        assert metrics.json()["rule_based_count"] >= 1

    # PR169 Event Envelope correlation propagated from SingleConsent HTTP requests through EventBus.
    delivered = []
    container.bus.subscribe(ClubMemberEnrolled, delivered.append)
    container.bus.subscribe(ClubActivityRecorded, delivered.append)
    assert container.outbox_processor.process_pending() == 3
    assert [(e.event_type, e.correlation_id, e.version) for e in delivered if e.correlation_id in (enroll_req_id, act_req_id)] == [
        ("ClubMemberEnrolled", enroll_req_id, 1),
        ("ClubActivityRecorded", act_req_id, 1),
    ]


def test_unified_business_memory_emits_adr056_correlated_outbox_messages():
    container = Container(backend="memory")
    repo = InMemoryBusinessMemoryRepository(container.database_provider.session.store)
    now = datetime(2026, 12, 7, 14, 0, tzinfo=UTC)
    svc = BusinessMemoryService(
        repo,
        container.unit_of_work,
        container.outbox_repository,
        clock=lambda: now,
    )
    ctx = TenantContext(uuid4(), uuid4())
    consent = MemoryConsent(
        consent_id=uuid4(),
        purpose="store_preferences",
        policy_version="sandbox-v1",
        granted_by=ctx.actor_id,
        granted_at=now,
    )
    req_record = uuid4()
    mem_id = uuid4()
    svc.record_memory(
        ctx,
        actor_kind="user",
        role="writer",
        memory_id=mem_id,
        subject_id=None,
        kind="preference",
        key="pilot.language",
        value="fa-IR",
        consent=consent,
        request_id=req_record,
    )
    req_revoke = uuid4()
    svc.revoke_consent(
        ctx, actor_kind="user", role="writer", memory_id=mem_id, request_id=req_revoke
    )
    pending = container.outbox_repository.get_unprocessed()
    assert [(m.event_type, m.version, m.correlation_id) for m in pending] == [
        ("BusinessMemoryRecorded", 1, str(req_record)),
        ("BusinessMemoryConsentRevoked", 1, str(req_revoke)),
    ]
    delivered = []
    container.bus.subscribe(BusinessMemoryRecorded, delivered.append)
    container.bus.subscribe(BusinessMemoryConsentRevoked, delivered.append)
    assert container.outbox_processor.process_pending() == 2
    assert [(type(e).__name__, e.correlation_id, e.version) for e in delivered] == [
        ("BusinessMemoryRecorded", str(req_record), 1),
        ("BusinessMemoryConsentRevoked", str(req_revoke), 1),
    ]


@pytest.mark.postgres
def test_b01_single_consent_concurrent_withdrawal_serializes_activity(postgres_url, monkeypatch):
    core = Container(postgres_url)
    writer_ctx_actor = "seller-concurrent"
    member = SingleConsent(core.customer_club).enroll(
        "09000000083",
        None,
        consent=True,
        policy_version="sandbox-v1",
        operation_id=uuid4(),
        actor_id=writer_ctx_actor,
        request_id=uuid4(),
    )

    def make_lifecycle():
        return SingleConsent(Container(postgres_url).customer_club)

    withdraw_svc = make_lifecycle()
    activity_svc = make_lifecycle()
    locked, attempted, release = Event(), Event(), Event()
    orig_append = SingleConsent._append
    orig_lock = SingleConsent._lock

    def wrapped_append(self, member_id, operation_id, decision, actor_id, request_id):
        orig_append(self, member_id, operation_id, decision, actor_id, request_id)
        if decision == "withdrawn":
            locked.set()
            assert release.wait(10)

    def wrapped_lock(self, member_id):
        if self is activity_svc:
            attempted.set()
        orig_lock(self, member_id)

    monkeypatch.setattr(SingleConsent, "_append", wrapped_append)
    monkeypatch.setattr(SingleConsent, "_lock", wrapped_lock)

    with ThreadPoolExecutor(max_workers=2) as pool:
        w_fut = pool.submit(
            withdraw_svc.withdraw, member.member_id, uuid4(), writer_ctx_actor, uuid4()
        )
        try:
            assert locked.wait(10)
            a_fut = pool.submit(
                activity_svc.activity, member.member_id, uuid4(), "visit", uuid4()
            )
            assert attempted.wait(10)
        finally:
            release.set()
        w_fut.result(timeout=15)
        with pytest.raises(MembershipConsentRequired):
            a_fut.result(timeout=15)

    assert core.customer_club.history(member.member_id, limit=10, offset=0) == []


@pytest.mark.postgres
def test_unified_postgres_m85_b02_memory_envelope_and_gateway(postgres_url, monkeypatch):
    core = Container(postgres_url)
    session = core.database_provider.session
    core.unit_of_work.run(lambda: create_tenant_schema(session))
    core.unit_of_work.run(lambda: create_tenant_club_schema(session))
    core.unit_of_work.run(lambda: create_tenant_memory_schema(session))
    core.unit_of_work.run(lambda: create_outbox_envelope_schema(session))

    tenant_a, tenant_b = uuid4(), uuid4()
    actor_a, actor_b, owner_single = uuid4(), uuid4(), uuid4()
    identities = [
        {"id": str(actor_a), "tenant_id": str(tenant_a), "role": "writer", "kind": "user", "token": "tok-a"},
        {"id": str(actor_b), "tenant_id": str(tenant_b), "role": "writer", "kind": "user", "token": "tok-b"},
        {"id": str(owner_single), "role": "owner", "kind": "user", "token": "tok-owner"},
    ]
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps(identities))

    with TestClient(create_app(core, enable_tenant_club=True)) as client:
        # B02 tenant enrollment + cross-tenant isolation
        grant = {
            "mobile": "09000000084",
            "consent": True,
            "policy_version": "sandbox-v1",
            "operation_id": str(uuid4()),
        }
        res_a = client.post(TENANT_MEMBERS, json=grant, headers={"Authorization": "Bearer tok-a"})
        assert res_a.status_code == 200
        member_a = res_a.json()["member_id"]
        assert (
            client.post(
                f"{TENANT_MEMBERS}/{member_a}/consent/withdraw",
                json={"operation_id": str(uuid4())},
                headers={"Authorization": "Bearer tok-b"},
            ).status_code
            == 404
        )
        assert (
            client.get(
                "/v1/ai-gateway/metrics", headers={"Authorization": "Bearer tok-a"}
            ).status_code
            == 403
        )
        assert (
            client.get(
                "/v1/ai-gateway/metrics", headers={"Authorization": "Bearer tok-owner"}
            ).status_code
            == 200
        )

    # Business Memory + Migration 9 coexistence + Outbox Envelope sidecar
    ctx_a = TenantContext(tenant_a, actor_a)
    ctx_b = TenantContext(tenant_b, actor_b)
    now = datetime(2026, 12, 7, 14, 30, tzinfo=UTC)
    repo_a = PostgresTenantMemoryRepository(session, ctx_a)
    repo_b = PostgresTenantMemoryRepository(session, ctx_b)
    mem_svc_a = BusinessMemoryService(
        repo_a,
        core.unit_of_work,
        TenantMemoryOutbox(repo_a.scope, tenant_a),
        clock=lambda: now,
    )
    mem_svc_b = BusinessMemoryService(
        repo_b,
        core.unit_of_work,
        TenantMemoryOutbox(repo_b.scope, tenant_b),
        clock=lambda: now,
    )
    mem_id = uuid4()
    mem_svc_a.record_memory(
        ctx_a,
        actor_kind="user",
        role="writer",
        memory_id=mem_id,
        subject_id=None,
        kind="preference",
        key="store.timezone",
        value="Asia/Tehran",
        consent=MemoryConsent(uuid4(), "store_preferences", "sandbox-v1", actor_a, now),
        request_id=uuid4(),
    )
    assert mem_svc_b.get_memory(ctx_b, actor_kind="user", role="reader", memory_id=mem_id) is None

    env_repo = PostgresOutboxRepository(session, envelope_store=PostgresOutboxEnvelopeStore(session))
    env_msg = OutboxMessage(
        str(uuid4()),
        "ContractCreated",
        {"contract_id": "C-UNIFIED-ENV"},
        request_id=uuid4(),
        version=2,
        correlation_id="corr-unified",
        causation_id="cause-unified",
    )
    core.unit_of_work.run(lambda: env_repo.save(env_msg))
    loaded = env_repo.get_by_id(env_msg.message_id)
    assert (loaded.version, loaded.correlation_id, loaded.causation_id) == (
        2,
        "corr-unified",
        "cause-unified",
    )

    with session.cursor() as cursor:
        cursor.execute("SELECT version FROM baios_schema_migrations ORDER BY version")
        assert [row["version"] for row in cursor] == list(range(1, 10))
