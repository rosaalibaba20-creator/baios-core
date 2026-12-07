from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from application.use_cases.business_memory import BusinessMemoryService
from application.use_cases.mission_engine import MissionEngineService
from bootstrap.container import Container
from core.ai_gateway import AIGateway, AIRequest
from domains.memory import MemoryConsent
from domains.missions.events import (
    MissionApprovalRequested,
    MissionApproved,
    MissionCancelled,
    MissionCompleted,
    MissionEnqueued,
    MissionStarted,
)
from domains.missions.mission import MissionRiskLevel, MissionStatus
from domains.missions.policy import authorize_mission_action
from infrastructure.outbox.outbox_processor import OutboxProcessor
from infrastructure.outbox.postgres_outbox_repository import (
    PostgresOutboxEnvelopeStore,
    PostgresOutboxRepository,
    create_outbox_envelope_schema,
)
from infrastructure.repositories.mission_repository import InMemoryMissionRepository
from infrastructure.tenancy.business_memory import (
    PostgresTenantMemoryRepository,
    TenantMemoryOutbox,
    create_tenant_memory_schema,
)
from infrastructure.tenancy.customer_club import create_tenant_club_schema
from infrastructure.tenancy.mission_store import (
    PostgresTenantMissionRepository,
    TenantMissionOutbox,
    create_tenant_mission_schema,
)
from infrastructure.tenancy.postgres import PostgresTenantRepository, create_tenant_schema
from shared.role_policy import require_permission
from shared.tenant_context import TenantContext


def test_shared_role_policy_includes_mission_grants_alongside_b02_and_memory():
    for kind, role, action in (
        ("user", "reader", "member.lookup"),
        ("user", "reader", "memory.read"),
        ("user", "reader", "mission.read"),
        ("user", "writer", "consent.withdraw"),
        ("user", "writer", "memory.write"),
        ("user", "writer", "mission.enqueue"),
        ("user", "writer", "mission.submit_approval"),
        ("user", "owner", "report.aggregate"),
        ("user", "owner", "memory.revoke"),
        ("user", "owner", "mission.read"),
        ("user", "owner", "mission.enqueue"),
        ("user", "owner", "mission.submit_approval"),
        ("user", "owner", "mission.approve"),
        ("user", "owner", "mission.execute"),
        ("user", "owner", "mission.complete"),
        ("user", "owner", "mission.fail"),
        ("user", "owner", "mission.recover"),
        ("user", "owner", "mission.cancel"),
    ):
        require_permission(kind, role, action)

    for kind, role, action in (
        ("user", "reader", "mission.enqueue"),
        ("user", "reader", "mission.approve"),
        ("user", "writer", "mission.approve"),
        ("user", "writer", "mission.execute"),
        ("user", "writer", "mission.cancel"),
        ("user", "writer", "report.aggregate"),
        ("user", "owner", "member.enroll"),
        ("service", "owner", "mission.read"),
    ):
        with pytest.raises(PermissionError):
            require_permission(kind, role, action)

    tenant_a, tenant_b = uuid4(), uuid4()
    ctx = TenantContext(tenant_a, uuid4())
    authorize_mission_action(
        ctx,
        actor_kind="user",
        role="owner",
        resource_tenant=tenant_a,
        action="mission.approve",
    )
    with pytest.raises(PermissionError):
        authorize_mission_action(
            ctx,
            actor_kind="user",
            role="owner",
            resource_tenant=tenant_b,
            action="mission.approve",
        )
    with pytest.raises(PermissionError):
        authorize_mission_action(
            None,
            actor_kind="user",
            role="owner",
            resource_tenant=tenant_a,
            action="mission.read",
        )


def test_mission_engine_emits_adr056_correlated_outbox_and_dispatches_to_event_bus():
    container = Container(backend="memory")
    repo = InMemoryMissionRepository(container.database_provider.session.store)
    now = datetime(2026, 12, 7, 15, 0, tzinfo=UTC)
    svc = MissionEngineService(
        repo,
        container.unit_of_work,
        container.outbox_repository,
        clock=lambda: now,
    )

    tenant_id = uuid4()
    writer_ctx = TenantContext(tenant_id, uuid4())
    approver_ctx = TenantContext(tenant_id, uuid4())
    worker_ctx = TenantContext(tenant_id, uuid4())

    mission_1 = uuid4()
    req_enqueue = uuid4()
    req_submit = uuid4()
    req_approve = uuid4()
    req_claim = uuid4()
    req_complete = uuid4()

    svc.enqueue_mission(
        writer_ctx,
        actor_kind="user",
        role="writer",
        mission_id=mission_1,
        mission_key="AG-POST171-01",
        title="Governed lifecycle end-to-end",
        agent_level="A2",
        risk_level=MissionRiskLevel.HIGH,
        requires_approval=True,
        request_id=req_enqueue,
    )
    svc.submit_for_approval(
        writer_ctx, actor_kind="user", role="writer", mission_id=mission_1, request_id=req_submit
    )
    svc.approve_mission(
        approver_ctx, actor_kind="user", role="owner", mission_id=mission_1, request_id=req_approve
    )
    svc.claim_mission(
        worker_ctx, actor_kind="user", role="owner", mission_id=mission_1, request_id=req_claim
    )
    svc.complete_mission(
        worker_ctx,
        actor_kind="user",
        role="owner",
        mission_id=mission_1,
        checkpoint_ref="ckpt-post171-done",
        request_id=req_complete,
    )

    mission_2 = uuid4()
    req_enqueue_2 = uuid4()
    req_cancel_2 = uuid4()
    svc.enqueue_mission(
        writer_ctx,
        actor_kind="user",
        role="writer",
        mission_id=mission_2,
        mission_key="AG-POST171-02",
        title="Cancellable low-risk task",
        agent_level="A1",
        risk_level=MissionRiskLevel.LOW,
        requires_approval=False,
        request_id=req_enqueue_2,
    )
    cancelled = svc.cancel_mission(
        approver_ctx, actor_kind="user", role="owner", mission_id=mission_2, request_id=req_cancel_2
    )
    assert cancelled.status is MissionStatus.CANCELLED

    pending = container.outbox_repository.get_unprocessed()
    assert [(m.event_type, m.version, m.correlation_id) for m in pending] == [
        ("MissionEnqueued", 1, str(req_enqueue)),
        ("MissionApprovalRequested", 1, str(req_submit)),
        ("MissionApproved", 1, str(req_approve)),
        ("MissionStarted", 1, str(req_claim)),
        ("MissionCompleted", 1, str(req_complete)),
        ("MissionEnqueued", 1, str(req_enqueue_2)),
        ("MissionCancelled", 1, str(req_cancel_2)),
    ]

    delivered = []
    for event_cls in (
        MissionEnqueued,
        MissionApprovalRequested,
        MissionApproved,
        MissionStarted,
        MissionCompleted,
        MissionCancelled,
    ):
        container.bus.subscribe(event_cls, delivered.append)

    assert container.outbox_processor.process_pending() == 7
    assert [(e.event_type, e.version, e.correlation_id) for e in delivered] == [
        ("MissionEnqueued", 1, str(req_enqueue)),
        ("MissionApprovalRequested", 1, str(req_submit)),
        ("MissionApproved", 1, str(req_approve)),
        ("MissionStarted", 1, str(req_claim)),
        ("MissionCompleted", 1, str(req_complete)),
        ("MissionEnqueued", 1, str(req_enqueue_2)),
        ("MissionCancelled", 1, str(req_cancel_2)),
    ]


@pytest.mark.postgres
def test_mission_engine_coexists_with_m85_memory_outbox_envelope_and_ai_gateway(postgres_url):
    core = Container(postgres_url)
    session = core.database_provider.session
    core.unit_of_work.run(lambda: create_tenant_schema(session))
    core.unit_of_work.run(lambda: create_tenant_club_schema(session))
    core.unit_of_work.run(lambda: create_tenant_memory_schema(session))
    core.unit_of_work.run(lambda: create_tenant_mission_schema(session))
    core.unit_of_work.run(lambda: create_outbox_envelope_schema(session))

    with session.cursor() as cursor:
        cursor.execute("SELECT version FROM baios_schema_migrations ORDER BY version")
        assert [row["version"] for row in cursor.fetchall()] == list(range(1, 10))

    now = datetime(2026, 12, 7, 15, 15, tzinfo=UTC)
    tick = {"seconds": 0}

    def next_clock() -> datetime:
        tick["seconds"] += 1
        return now + timedelta(seconds=tick["seconds"])

    tenant_a, tenant_b = uuid4(), uuid4()
    writer_a, owner_a, writer_b = uuid4(), uuid4(), uuid4()
    ctx_a_writer = TenantContext(tenant_a, writer_a)
    ctx_a_owner = TenantContext(tenant_a, owner_a)
    ctx_b_writer = TenantContext(tenant_b, writer_b)

    # 1. Business Memory + AI Gateway fail-closed coexistence
    mem_repo_a = PostgresTenantMemoryRepository(session, ctx_a_writer)
    mem_svc_a = BusinessMemoryService(
        mem_repo_a,
        core.unit_of_work,
        TenantMemoryOutbox(mem_repo_a.scope, tenant_a),
        clock=next_clock,
    )
    mem_id = uuid4()
    mem_svc_a.record_memory(
        ctx_a_writer,
        actor_kind="user",
        role="writer",
        memory_id=mem_id,
        subject_id=None,
        kind="preference",
        key="mission.window",
        value="off-peak",
        consent=MemoryConsent(uuid4(), "store_preferences", "sandbox-v1", writer_a, now),
        request_id=uuid4(),
    )

    gateway = AIGateway()
    ai_res = gateway.execute(
        AIRequest(
            task="club_follow_up",
            request_id=uuid4(),
            actor_id=str(owner_a),
            context={"returning_members": 1},
            fallback=lambda: {"reason": "rule_based_safe_default"},
            deterministic_explanation="rule_based_safe_default",
        )
    )
    assert ai_res.source == "rule_based"
    assert ai_res.fallback_reason == "live_model_disabled"

    # 2. Mission Engine -> PostgresOutboxRepository + PostgresOutboxEnvelopeStore -> OutboxProcessor -> EventBus
    envelope_store = PostgresOutboxEnvelopeStore(session)
    outbox_repo = PostgresOutboxRepository(session, envelope_store=envelope_store)
    mission_repo_a = PostgresTenantMissionRepository(session, ctx_a_writer)
    mission_repo_b = PostgresTenantMissionRepository(session, ctx_b_writer)
    svc_a_writer = MissionEngineService(
        mission_repo_a, core.unit_of_work, outbox_repo, clock=next_clock
    )
    svc_a_owner = MissionEngineService(
        PostgresTenantMissionRepository(session, ctx_a_owner),
        core.unit_of_work,
        outbox_repo,
        clock=next_clock,
    )
    svc_b = MissionEngineService(
        mission_repo_b, core.unit_of_work, outbox_repo, clock=next_clock
    )

    mission_id = uuid4()
    req_1, req_2, req_3 = uuid4(), uuid4(), uuid4()
    svc_a_writer.enqueue_mission(
        ctx_a_writer,
        actor_kind="user",
        role="writer",
        mission_id=mission_id,
        mission_key="AG-PG-ENV-01",
        title="Outbox envelope mission",
        agent_level="A2",
        risk_level=MissionRiskLevel.HIGH,
        requires_approval=True,
        request_id=req_1,
    )
    svc_a_writer.submit_for_approval(
        ctx_a_writer, actor_kind="user", role="writer", mission_id=mission_id, request_id=req_2
    )
    svc_a_owner.approve_mission(
        ctx_a_owner, actor_kind="user", role="owner", mission_id=mission_id, request_id=req_3
    )

    # Cross-tenant read must return None even when mission_id matches.
    assert svc_b.get_mission(ctx_b_writer, actor_kind="user", role="reader", mission_id=mission_id) is None

    delivered = []
    for event_cls in (MissionEnqueued, MissionApprovalRequested, MissionApproved):
        core.bus.subscribe(event_cls, delivered.append)
    processor = OutboxProcessor(
        outbox_repo, core.dispatcher, unit_of_work=core.unit_of_work
    )
    assert processor.process_pending() == 3
    assert [(e.event_type, e.version, e.correlation_id) for e in delivered] == [
        ("MissionEnqueued", 1, str(req_1)),
        ("MissionApprovalRequested", 1, str(req_2)),
        ("MissionApproved", 1, str(req_3)),
    ]

    # 3. TenantMissionOutbox writes atomically into baios_tenant_resources + baios_tenant_outbox
    scope_b = PostgresTenantRepository(session, ctx_b_writer)
    tenant_outbox_svc = MissionEngineService(
        mission_repo_b,
        core.unit_of_work,
        TenantMissionOutbox(scope_b, tenant_b),
        clock=lambda: now,
    )
    tenant_mission_id = uuid4()
    tenant_req = uuid4()
    tenant_outbox_svc.enqueue_mission(
        ctx_b_writer,
        actor_kind="user",
        role="writer",
        mission_id=tenant_mission_id,
        mission_key="AG-TENANT-OUTBOX-01",
        title="Tenant outbox scoped mission",
        agent_level="A1",
        risk_level=MissionRiskLevel.LOW,
        requires_approval=False,
        request_id=tenant_req,
    )
    with session.cursor() as cursor:
        cursor.execute(
            """
            SELECT event_type, request_id, payload
            FROM baios_tenant_outbox
            WHERE tenant_id = %s AND resource_id = %s
            """,
            (tenant_b, tenant_mission_id),
        )
        rows = cursor.fetchall()
        assert len(rows) == 1
        assert rows[0]["event_type"] == "MissionEnqueued"
        assert rows[0]["request_id"] == tenant_req
        assert rows[0]["payload"]["mission_id"] == str(tenant_mission_id)

    # 4. Atomic rollback: outbox failure rolls back both mission row and checkpoint.
    class _FailingOutbox:
        def save(self, _message):
            raise RuntimeError("simulated outbox failure")

    failing_svc = MissionEngineService(
        mission_repo_b, core.unit_of_work, _FailingOutbox(), clock=lambda: now
    )
    rollback_id = uuid4()
    with pytest.raises(RuntimeError, match="simulated outbox failure"):
        failing_svc.enqueue_mission(
            ctx_b_writer,
            actor_kind="user",
            role="writer",
            mission_id=rollback_id,
            mission_key="AG-ROLLBACK-01",
            title="Must roll back cleanly",
            agent_level="A1",
            risk_level=MissionRiskLevel.LOW,
            requires_approval=False,
            request_id=uuid4(),
        )
    assert svc_b.get_mission(ctx_b_writer, actor_kind="user", role="reader", mission_id=rollback_id) is None
    assert svc_b.list_checkpoints(ctx_b_writer, actor_kind="user", role="reader", mission_id=rollback_id) == []
