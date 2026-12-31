from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import uuid4

import pytest

from application.use_cases.mission_engine import (
    MissionDependencyError,
    MissionEngineService,
    MissionNotFoundError,
)
from bootstrap.container import Container
from domains.missions.mission import MissionRiskLevel, MissionStatus
from infrastructure.repositories.mission_repository import (
    InMemoryMissionRepository,
    MissionConflictError,
)
from infrastructure.tenancy.mission_store import (
    PostgresTenantMissionRepository,
    create_tenant_mission_schema,
)
from shared.tenant_context import TenantContext


@pytest.fixture
def mission_harness(request):
    backend = request.param
    current_time = {"now": datetime(2026, 12, 7, 13, 0, tzinfo=UTC)}

    def clock() -> datetime:
        return current_time["now"]

    def advance(*, seconds: int) -> datetime:
        current_time["now"] = current_time["now"] + timedelta(seconds=seconds)
        return current_time["now"]

    if backend == "memory":
        container = Container()
        repo = InMemoryMissionRepository(container.database_provider.session.store)

        def make_service(_ctx: TenantContext, *, fresh: bool = False) -> MissionEngineService:
            target_repo = (
                InMemoryMissionRepository(container.database_provider.session.store)
                if fresh
                else repo
            )
            return MissionEngineService(
                target_repo, container.unit_of_work, container.outbox_repository, clock=clock
            )

        return backend, container, make_service, advance

    postgres_url = request.getfixturevalue("postgres_url")
    container = Container(postgres_url)
    container.unit_of_work.run(
        lambda: create_tenant_mission_schema(container.database_provider.session)
    )

    def make_service(ctx: TenantContext, *, fresh: bool = False) -> MissionEngineService:
        target = Container(postgres_url) if fresh else container
        repo = PostgresTenantMissionRepository(target.database_provider.session, ctx)
        return MissionEngineService(repo, target.unit_of_work, target.outbox_repository, clock=clock)

    return backend, container, make_service, advance


def test_mission_domain_governance_and_safety_guards():
    container = Container()
    repo = InMemoryMissionRepository(container.database_provider.session.store)
    svc = MissionEngineService(repo, container.unit_of_work, container.outbox_repository)
    ctx = TenantContext(uuid4(), uuid4())

    # ADR-075: A4 autonomous level is explicitly forbidden.
    with pytest.raises(ValueError, match="A4"):
        svc.enqueue_mission(
            ctx,
            actor_kind="user",
            role="writer",
            mission_id=uuid4(),
            mission_key="AG-BAD-A4",
            title="Forbidden autonomous level",
            agent_level="A4",
            risk_level=MissionRiskLevel.LOW,
            requires_approval=False,
            request_id=uuid4(),
        )

    # High / critical risk missions cannot bypass explicit approval.
    with pytest.raises(ValueError, match="explicit approval"):
        svc.enqueue_mission(
            ctx,
            actor_kind="user",
            role="writer",
            mission_id=uuid4(),
            mission_key="AG-BAD-RISK",
            title="Critical task",
            agent_level="A2",
            risk_level=MissionRiskLevel.CRITICAL,
            requires_approval=False,
            request_id=uuid4(),
        )

    # Secrets and raw PII (including +989, Persian digits, and separated numbers) are blocked.
    for bad_title in (
        "Use key sk-secret12345678",
        "Token gho_1234567890abcdef",
        "Connect postgresql://user:pass@localhost/db",
        "Call customer 09123456789",
        "Call +989123456789",
        "شماره ۰۹۱۲۳۴۵۶۷۸۹",
        "Mobile 0912-345-6789",
        "Email admin@example.com",
        "Bad\x00Title",
    ):
        with pytest.raises(ValueError):
            svc.enqueue_mission(
                ctx,
                actor_kind="user",
                role="writer",
                mission_id=uuid4(),
                mission_key="AG-BAD-TEXT",
                title=bad_title,
                agent_level="A1",
                risk_level=MissionRiskLevel.LOW,
                requires_approval=False,
                request_id=uuid4(),
            )

    # Low-risk mission with requires_approval=False cannot be wedged in awaiting_approval.
    low_id = uuid4()
    svc.enqueue_mission(
        ctx,
        actor_kind="user",
        role="writer",
        mission_id=low_id,
        mission_key="AG-LOW-NO-APP",
        title="Direct approval mission",
        agent_level="A1",
        risk_level=MissionRiskLevel.LOW,
        requires_approval=False,
        request_id=uuid4(),
    )
    with pytest.raises(ValueError, match="does not require approval"):
        svc.submit_for_approval(
            ctx, actor_kind="user", role="writer", mission_id=low_id, request_id=uuid4()
        )


@pytest.mark.parametrize(
    "mission_harness",
    ["memory", pytest.param("postgres", marks=pytest.mark.postgres)],
    indirect=True,
)
def test_mission_lifecycle_approval_dependencies_and_tenant_isolation(mission_harness):
    backend, container, make_service, advance = mission_harness
    tenant_a = uuid4()
    tenant_b = uuid4()
    requester = uuid4()
    approver = uuid4()
    reader = uuid4()
    outsider = uuid4()

    requester_ctx = TenantContext(tenant_a, requester)
    approver_ctx = TenantContext(tenant_a, approver)
    reader_ctx = TenantContext(tenant_a, reader)
    outsider_ctx = TenantContext(tenant_b, outsider)

    req_svc = make_service(requester_ctx)
    app_svc = make_service(approver_ctx, fresh=True)
    read_svc = make_service(reader_ctx, fresh=True)
    other_svc = make_service(outsider_ctx, fresh=True)

    m1_id = uuid4()
    m2_id = uuid4()

    # Reader and service roles cannot enqueue.
    with pytest.raises(PermissionError):
        read_svc.enqueue_mission(
            reader_ctx,
            actor_kind="user",
            role="reader",
            mission_id=m1_id,
            mission_key="AG-BAIOS-M1",
            title="First mission",
            agent_level="A2",
            risk_level=MissionRiskLevel.HIGH,
            requires_approval=True,
            request_id=uuid4(),
        )
    with pytest.raises(PermissionError):
        req_svc.enqueue_mission(
            requester_ctx,
            actor_kind="service",
            role="owner",
            mission_id=m1_id,
            mission_key="AG-BAIOS-M1",
            title="First mission",
            agent_level="A2",
            risk_level=MissionRiskLevel.HIGH,
            requires_approval=True,
            request_id=uuid4(),
        )

    # Enqueue M1 (idempotent replay succeeds; conflicting replay fails).
    m1 = req_svc.enqueue_mission(
        requester_ctx,
        actor_kind="user",
        role="writer",
        mission_id=m1_id,
        mission_key="AG-BAIOS-M1",
        title="First mission",
        agent_level="A2",
        risk_level=MissionRiskLevel.HIGH,
        requires_approval=True,
        request_id=uuid4(),
    )
    assert m1.status is MissionStatus.QUEUED
    replayed = req_svc.enqueue_mission(
        requester_ctx,
        actor_kind="user",
        role="writer",
        mission_id=m1_id,
        mission_key="AG-BAIOS-M1",
        title="First mission",
        agent_level="A2",
        risk_level=MissionRiskLevel.HIGH,
        requires_approval=True,
        request_id=uuid4(),
    )
    assert replayed == m1
    with pytest.raises(MissionConflictError):
        req_svc.enqueue_mission(
            requester_ctx,
            actor_kind="user",
            role="writer",
            mission_id=m1_id,
            mission_key="AG-BAIOS-M1",
            title="Changed title",
            agent_level="A2",
            risk_level=MissionRiskLevel.HIGH,
            requires_approval=True,
            request_id=uuid4(),
        )
    with pytest.raises(MissionConflictError):
        req_svc.enqueue_mission(
            requester_ctx,
            actor_kind="user",
            role="writer",
            mission_id=uuid4(),
            mission_key="AG-BAIOS-M1",
            title="Duplicate key",
            agent_level="A1",
            risk_level=MissionRiskLevel.LOW,
            requires_approval=False,
            request_id=uuid4(),
        )

    # Enqueue M2 depending on M1 (low risk, no approval required).
    m2 = req_svc.enqueue_mission(
        requester_ctx,
        actor_kind="user",
        role="writer",
        mission_id=m2_id,
        mission_key="AG-BAIOS-M2",
        title="Dependent mission",
        agent_level="A1",
        risk_level=MissionRiskLevel.LOW,
        requires_approval=False,
        dependencies=(m1_id,),
        request_id=uuid4(),
    )
    app_svc.approve_mission(
        approver_ctx, actor_kind="user", role="owner", mission_id=m2.mission_id, request_id=uuid4()
    )

    # Cannot claim M2 while M1 is not yet succeeded.
    with pytest.raises(MissionDependencyError):
        app_svc.claim_mission(
            approver_ctx, actor_kind="user", role="owner", mission_id=m2.mission_id, request_id=uuid4()
        )

    # Submit M1 for approval; requester cannot self-approve even if owner.
    req_svc.submit_for_approval(
        requester_ctx, actor_kind="user", role="writer", mission_id=m1_id, request_id=uuid4()
    )
    with pytest.raises(PermissionError, match="Independent approver"):
        req_svc.approve_mission(
            requester_ctx, actor_kind="user", role="owner", mission_id=m1_id, request_id=uuid4()
        )

    # Cross-tenant actor cannot see or mutate Tenant A's missions.
    assert other_svc.get_mission(outsider_ctx, actor_kind="user", role="owner", mission_id=m1_id) is None
    with pytest.raises(MissionNotFoundError):
        other_svc.approve_mission(
            outsider_ctx, actor_kind="user", role="owner", mission_id=m1_id, request_id=uuid4()
        )

    # Independent approver approves M1, claims lease, and completes it.
    approved = app_svc.approve_mission(
        approver_ctx, actor_kind="user", role="owner", mission_id=m1_id, request_id=uuid4()
    )
    assert approved.status is MissionStatus.APPROVED
    assert approved.approver_id == approver

    claimed = app_svc.claim_mission(
        approver_ctx,
        actor_kind="user",
        role="owner",
        mission_id=m1_id,
        lease_seconds=120,
        request_id=uuid4(),
    )
    assert claimed.status is MissionStatus.RUNNING
    assert claimed.attempt_count == 1
    assert claimed.lease_owner == approver

    # Another worker cannot complete a lease they do not hold.
    other_worker_ctx = TenantContext(tenant_a, uuid4())
    with pytest.raises(PermissionError, match="Active lease owner"):
        make_service(other_worker_ctx, fresh=True).complete_mission(
            other_worker_ctx,
            actor_kind="user",
            role="owner",
            mission_id=m1_id,
            checkpoint_ref="sha:hijack",
            request_id=uuid4(),
        )

    completed = app_svc.complete_mission(
        approver_ctx,
        actor_kind="user",
        role="owner",
        mission_id=m1_id,
        checkpoint_ref="sha:abc1234",
        request_id=uuid4(),
    )
    assert completed.status is MissionStatus.SUCCEEDED
    assert completed.checkpoint_ref == "sha:abc1234"

    # Now M2's dependency is satisfied and can be claimed and completed.
    advance(seconds=10)
    m2_running = app_svc.claim_mission(
        approver_ctx, actor_kind="user", role="owner", mission_id=m2_id, request_id=uuid4()
    )
    assert m2_running.status is MissionStatus.RUNNING
    m2_done = app_svc.complete_mission(
        approver_ctx,
        actor_kind="user",
        role="owner",
        mission_id=m2_id,
        checkpoint_ref="sha:def5678",
        request_id=uuid4(),
    )
    assert m2_done.status is MissionStatus.SUCCEEDED

    # Reader can inspect checkpoints & list missions; Outbox payloads contain reference IDs only.
    checkpoints = read_svc.list_checkpoints(
        reader_ctx, actor_kind="user", role="reader", mission_id=m1_id
    )
    assert [cp.to_status for cp in checkpoints] == [
        MissionStatus.QUEUED,
        MissionStatus.AWAITING_APPROVAL,
        MissionStatus.APPROVED,
        MissionStatus.RUNNING,
        MissionStatus.SUCCEEDED,
    ]
    assert len(read_svc.list_missions(reader_ctx, actor_kind="user", role="reader")) == 2
    outbox_messages = container.outbox_repository.get_unprocessed()
    assert len(outbox_messages) == 9
    for msg in outbox_messages:
        assert "First mission" not in str(msg.payload)
        assert "Dependent mission" not in str(msg.payload)

    if backend == "postgres":
        from psycopg.errors import CheckViolation

        with container.database_provider.session.cursor() as cursor:
            cursor.execute("SELECT version FROM baios_schema_migrations ORDER BY version")
            assert [row["version"] for row in cursor] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]

        def attempt_a4_insert():
            with container.database_provider.session.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO baios_tenant_missions (
                        tenant_id, mission_id, mission_key, title, agent_level,
                        risk_level, requires_approval, status, requester_id,
                        created_at, updated_at
                    )
                    VALUES (%s, %s, 'AG-SQL-A4', 'Direct A4', 'A4', 'low', false, 'queued', %s, now(), now())
                    """,
                    (tenant_a, uuid4(), requester),
                )

        with pytest.raises(CheckViolation):
            container.unit_of_work.run(attempt_a4_insert)


@pytest.mark.parametrize(
    "mission_harness",
    ["memory", pytest.param("postgres", marks=pytest.mark.postgres)],
    indirect=True,
)
def test_mission_retry_lease_recovery_cancellation_and_concurrency(mission_harness, monkeypatch):
    _backend, _container, make_service, advance = mission_harness
    tenant = uuid4()
    writer = uuid4()
    owner = uuid4()
    writer_ctx = TenantContext(tenant, writer)
    owner_ctx = TenantContext(tenant, owner)

    w_svc = make_service(writer_ctx)
    o_svc = make_service(owner_ctx, fresh=True)

    # Atomic rollback if Outbox fails during enqueue or transition.
    rollback_id = uuid4()
    with monkeypatch.context() as patch:
        patch.setattr(
            w_svc.outbox_repository,
            "save",
            lambda _msg: (_ for _ in ()).throw(RuntimeError("outbox failure")),
        )
        with pytest.raises(RuntimeError, match="outbox failure"):
            w_svc.enqueue_mission(
                writer_ctx,
                actor_kind="user",
                role="writer",
                mission_id=rollback_id,
                mission_key="AG-ROLLBACK",
                title="Must roll back",
                agent_level="A1",
                risk_level=MissionRiskLevel.LOW,
                requires_approval=False,
                request_id=uuid4(),
            )
    assert o_svc.get_mission(owner_ctx, actor_kind="user", role="owner", mission_id=rollback_id) is None

    # Bounded retry and stale lease recovery.
    m_retry_id = uuid4()
    w_svc.enqueue_mission(
        writer_ctx,
        actor_kind="user",
        role="writer",
        mission_id=m_retry_id,
        mission_key="AG-RETRY",
        title="Retryable mission",
        agent_level="A1",
        risk_level=MissionRiskLevel.LOW,
        requires_approval=False,
        max_attempts=2,
        request_id=uuid4(),
    )
    o_svc.approve_mission(
        owner_ctx, actor_kind="user", role="owner", mission_id=m_retry_id, request_id=uuid4()
    )
    o_svc.claim_mission(
        owner_ctx,
        actor_kind="user",
        role="owner",
        mission_id=m_retry_id,
        lease_seconds=60,
        request_id=uuid4(),
    )
    # Transition rollback preserves previous mission state and does not leak uncommitted checkpoints.
    with monkeypatch.context() as patch:
        patch.setattr(
            o_svc.outbox_repository,
            "save",
            lambda _msg: (_ for _ in ()).throw(RuntimeError("outbox failure on transition")),
        )
        with pytest.raises(RuntimeError, match="outbox failure on transition"):
            o_svc.fail_or_requeue_mission(
                owner_ctx,
                actor_kind="user",
                role="owner",
                mission_id=m_retry_id,
                reason="Should roll back",
                allow_requeue=True,
                request_id=uuid4(),
            )
    still_running = o_svc.get_mission(
        owner_ctx, actor_kind="user", role="owner", mission_id=m_retry_id
    )
    assert still_running.status is MissionStatus.RUNNING
    assert len(o_svc.list_checkpoints(owner_ctx, actor_kind="user", role="owner", mission_id=m_retry_id)) == 3

    # Non-lease-owner cannot forcibly fail or requeue an active lease.
    hijack_ctx = TenantContext(tenant, uuid4())
    with pytest.raises(PermissionError, match="Active lease owner"):
        make_service(hijack_ctx, fresh=True).fail_or_requeue_mission(
            hijack_ctx,
            actor_kind="user",
            role="owner",
            mission_id=m_retry_id,
            reason="Unauthorized abort",
            allow_requeue=True,
            request_id=uuid4(),
        )

    # Cannot recover active lease before expiry.
    with pytest.raises(ValueError, match="not expired"):
        o_svc.recover_expired_lease(
            owner_ctx, actor_kind="user", role="owner", mission_id=m_retry_id, request_id=uuid4()
        )
    advance(seconds=61)
    recovered = o_svc.recover_expired_lease(
        owner_ctx, actor_kind="user", role="owner", mission_id=m_retry_id, request_id=uuid4()
    )
    assert recovered.status is MissionStatus.APPROVED
    assert recovered.attempt_count == 1

    # Second attempt fails and exhausts max_attempts=2 -> terminal FAILED.
    o_svc.claim_mission(
        owner_ctx,
        actor_kind="user",
        role="owner",
        mission_id=m_retry_id,
        lease_seconds=60,
        request_id=uuid4(),
    )
    failed = o_svc.fail_or_requeue_mission(
        owner_ctx,
        actor_kind="user",
        role="owner",
        mission_id=m_retry_id,
        reason="CI gate failed",
        allow_requeue=True,
        request_id=uuid4(),
    )
    assert failed.status is MissionStatus.FAILED

    # Concurrent claim of two independent approved missions enforces single running mission per tenant.
    m_a, m_b = uuid4(), uuid4()
    for mid, key in ((m_a, "AG-CONC-A"), (m_b, "AG-CONC-B")):
        w_svc.enqueue_mission(
            writer_ctx,
            actor_kind="user",
            role="writer",
            mission_id=mid,
            mission_key=key,
            title=f"Concurrent {key}",
            agent_level="A1",
            risk_level=MissionRiskLevel.LOW,
            requires_approval=False,
            request_id=uuid4(),
        )
        o_svc.approve_mission(
            owner_ctx, actor_kind="user", role="owner", mission_id=mid, request_id=uuid4()
        )

    barrier = Barrier(2)

    def claim_target(target_id):
        worker_ctx = TenantContext(tenant, uuid4())
        worker_svc = make_service(worker_ctx, fresh=True)
        barrier.wait(timeout=5)
        try:
            return ("ok", worker_svc.claim_mission(
                worker_ctx,
                actor_kind="user",
                role="owner",
                mission_id=target_id,
                enforce_single_running=True,
                request_id=uuid4(),
            ))
        except MissionConflictError:
            return ("conflict", None)

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(claim_target, m_a)
        f2 = pool.submit(claim_target, m_b)
        outcomes = [f1.result(timeout=10), f2.result(timeout=10)]

    assert sorted(status for status, _ in outcomes) == ["conflict", "ok"]

    # Unclaimed approved mission can be cancelled cleanly.
    remaining_id = m_b if outcomes[0][0] == "ok" else m_a
    cancelled = o_svc.cancel_mission(
        owner_ctx, actor_kind="user", role="owner", mission_id=remaining_id, request_id=uuid4()
    )
    assert cancelled.status is MissionStatus.CANCELLED


@pytest.mark.parametrize(
    "mission_harness",
    ["memory", pytest.param("postgres", marks=pytest.mark.postgres)],
    indirect=True,
)
@pytest.mark.parametrize("transition", ["complete", "requeue"])
def test_lease_expires_during_locked_read(mission_harness, monkeypatch, transition):
    _, container, make_service, advance = mission_harness
    tenant, mid = uuid4(), uuid4()
    writer, first, second = [TenantContext(tenant, uuid4()) for _ in range(3)]
    service = make_service(first, fresh=True)
    successor = make_service(second, fresh=True)
    args = dict(mission_id=mid, actor_kind="user", role="owner")
    make_service(writer).enqueue_mission(
        writer, actor_kind="user", role="writer", mission_id=mid,
        mission_key="LEASE-WAIT", title="Synthetic lease wait", agent_level="A1",
        risk_level=MissionRiskLevel.LOW, requires_approval=False, max_attempts=2,
        request_id=uuid4(),
    )
    service.approve_mission(first, **args, request_id=uuid4())
    lock = service.repository.lock_tenant_queue

    def delayed_lock(tenant_id):
        lock(tenant_id)
        advance(seconds=12)

    with monkeypatch.context() as patch:
        patch.setattr(service.repository, "lock_tenant_queue", delayed_lock)
        running = service.claim_mission(
            first, **args, lease_seconds=10, enforce_single_running=True, request_id=uuid4()
        )
    assert running.lease_expires_at == advance(seconds=0) + timedelta(seconds=10)
    advance(seconds=9)
    with pytest.raises(ValueError, match="not expired"):
        successor.recover_expired_lease(second, **args, request_id=uuid4())

    # Cross the expiry boundary inside the locking read without a wall-clock sleep.
    read = service.repository.get_mission
    stale_request = uuid4()

    def delayed_read(*a, **kw):
        result = read(*a, **kw)
        assert kw["for_update"]
        assert advance(seconds=1) == running.lease_expires_at
        return result

    with monkeypatch.context() as patch:
        patch.setattr(service.repository, "get_mission", delayed_read)
        with pytest.raises(PermissionError, match="expired"):
            if transition == "complete":
                service.complete_mission(first, **args, checkpoint_ref="late", request_id=stale_request)
            else:
                service.fail_or_requeue_mission(
                    first, **args, reason="late", allow_requeue=True, request_id=stale_request
                )
    assert successor.get_mission(second, **args) == running
    assert all(m.request_id != stale_request for m in container.outbox_repository.get_unprocessed())
    barrier = Barrier(2)

    def recover(worker):
        svc = make_service(worker, fresh=True)
        barrier.wait(timeout=5)
        try:
            return svc.recover_expired_lease(worker, **args, request_id=uuid4()).status
        except ValueError as exc:
            assert "Only running missions" in str(exc)
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(recover, (first, second)))
    assert results.count(MissionStatus.APPROVED) == results.count(None) == 1
    claimed = successor.claim_mission(second, **args, lease_seconds=10, request_id=uuid4())
    assert claimed.attempt_count == 2
    with pytest.raises(PermissionError, match="Active lease owner"):
        service.complete_mission(first, **args, checkpoint_ref="late", request_id=uuid4())
    done = successor.complete_mission(second, **args, checkpoint_ref="final", request_id=uuid4())
    assert done.status is MissionStatus.SUCCEEDED
    assert len(successor.list_checkpoints(second, **args)) == 6


@pytest.mark.parametrize(
    "mission_harness",
    ["memory", pytest.param("postgres", marks=pytest.mark.postgres)],
    indirect=True,
)
def test_mission_rolls_back_after_outbox_insert(mission_harness, monkeypatch):
    """A failure after a real Outbox write must roll back all three records."""
    _, _, make_service, _ = mission_harness
    tenant, mission_id = uuid4(), uuid4()
    writer_ctx, owner_ctx = [TenantContext(tenant, uuid4()) for _ in range(2)]
    writer = make_service(writer_ctx)
    owner = make_service(owner_ctx, fresh=True)
    reader = make_service(owner_ctx, fresh=True)
    read_args = dict(actor_kind="user", role="owner", mission_id=mission_id)
    enqueue_args = dict(
        actor_kind="user", role="writer", mission_id=mission_id,
        mission_key="AG-POST-SAVE-ROLLBACK", title="Synthetic atomicity",
        agent_level="A1", risk_level=MissionRiskLevel.LOW,
        requires_approval=False, request_id=uuid4(),
    )

    def pending_ids():
        return {msg.message_id for msg in reader.outbox_repository.get_unprocessed()}

    def fail_after_save(service):
        original_save = service.outbox_repository.save

        def save_then_fail(message):
            original_save(message)
            raise RuntimeError("synthetic failure after Outbox insert")

        return save_then_fail

    before_enqueue = pending_ids()
    with monkeypatch.context() as patch:
        patch.setattr(writer.outbox_repository, "save", fail_after_save(writer))
        with pytest.raises(RuntimeError, match="synthetic failure after Outbox insert"):
            writer.enqueue_mission(writer_ctx, **enqueue_args)
    assert reader.get_mission(owner_ctx, **read_args) is None
    assert reader.list_checkpoints(owner_ctx, **read_args) == []
    assert pending_ids() == before_enqueue

    # The same request can be retried, without a ghost checkpoint or event.
    writer.enqueue_mission(writer_ctx, **enqueue_args)
    assert len(reader.list_checkpoints(owner_ctx, **read_args)) == 1
    assert len(pending_ids() - before_enqueue) == 1
    owner.approve_mission(owner_ctx, **read_args, request_id=uuid4())
    owner.claim_mission(owner_ctx, **read_args, request_id=uuid4(), lease_seconds=60)
    before_mission = reader.get_mission(owner_ctx, **read_args)
    before_checkpoints = reader.list_checkpoints(owner_ctx, **read_args)
    before_transition = pending_ids()
    assert before_mission.status is MissionStatus.RUNNING
    complete_args = dict(**read_args, request_id=uuid4(), checkpoint_ref="sha:abcdef0")

    with monkeypatch.context() as patch:
        patch.setattr(owner.outbox_repository, "save", fail_after_save(owner))
        with pytest.raises(RuntimeError, match="synthetic failure after Outbox insert"):
            owner.complete_mission(owner_ctx, **complete_args)
    assert reader.get_mission(owner_ctx, **read_args) == before_mission
    assert reader.list_checkpoints(owner_ctx, **read_args) == before_checkpoints
    assert pending_ids() == before_transition

    completed = owner.complete_mission(owner_ctx, **complete_args)
    assert completed.status is MissionStatus.SUCCEEDED
    assert len(reader.list_checkpoints(owner_ctx, **read_args)) == len(before_checkpoints) + 1
    assert len(pending_ids() - before_transition) == 1
