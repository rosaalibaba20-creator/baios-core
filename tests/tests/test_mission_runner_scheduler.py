from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from application.use_cases.mission_engine import MissionEngineService
from application.use_cases.mission_runner import GovernedMissionRunner, MissionSchedulerService
from bootstrap import mission_runner_cli
from bootstrap.container import Container
from core.ai_gateway import AIGateway, AIGatewayPolicy, AIRequest
from domains.missions.events import (
    MissionApproved,
    MissionCompleted,
    MissionEnqueued,
    MissionStarted,
)
from domains.missions.mission import MissionRiskLevel, MissionStatus
from domains.missions.schedule import MissionExecutionBudget, MissionSchedule
from infrastructure.outbox.outbox_processor import OutboxProcessor
from infrastructure.outbox.postgres_outbox_repository import (
    PostgresOutboxEnvelopeStore,
    PostgresOutboxRepository,
    create_outbox_envelope_schema,
)
from infrastructure.repositories.mission_repository import (
    InMemoryMissionRepository,
    InMemoryMissionScheduleRepository,
)
from infrastructure.tenancy.mission_store import (
    PostgresTenantMissionRepository,
    PostgresTenantMissionScheduleRepository,
    create_tenant_mission_schema,
)
from shared.tenant_context import TenantContext


@pytest.fixture
def runner_harness(request):
    backend = request.param
    current = {"now": datetime(2026, 12, 7, 18, 0, tzinfo=UTC)}

    def tick_clock() -> datetime:
        current["now"] = current["now"] + timedelta(seconds=1)
        return current["now"]

    def advance(*, seconds: int) -> datetime:
        current["now"] = current["now"] + timedelta(seconds=seconds)
        return current["now"]

    if backend == "memory":
        container = Container(backend="memory")
        mission_repo = InMemoryMissionRepository(container.database_provider.session.store)
        schedule_repo = InMemoryMissionScheduleRepository(container.database_provider.session.store)

        def make_services(_ctx: TenantContext, *, fresh: bool = False):
            m_repo = (
                InMemoryMissionRepository(container.database_provider.session.store)
                if fresh
                else mission_repo
            )
            s_repo = (
                InMemoryMissionScheduleRepository(container.database_provider.session.store)
                if fresh
                else schedule_repo
            )
            m_svc = MissionEngineService(
                m_repo, container.unit_of_work, container.outbox_repository, clock=tick_clock
            )
            sched_svc = MissionSchedulerService(
                s_repo, m_svc, container.unit_of_work, clock=tick_clock
            )
            return m_svc, sched_svc, container.outbox_processor

        return backend, container, make_services, advance, lambda: current["now"]

    postgres_url = request.getfixturevalue("postgres_url")
    container = Container(postgres_url)
    session = container.database_provider.session
    container.unit_of_work.run(lambda: create_tenant_mission_schema(session))
    container.unit_of_work.run(lambda: create_outbox_envelope_schema(session))

    def make_services(ctx: TenantContext, *, fresh: bool = False):
        target = Container(postgres_url) if fresh else container
        tgt_session = target.database_provider.session
        outbox_repo = PostgresOutboxRepository(
            tgt_session, envelope_store=PostgresOutboxEnvelopeStore(tgt_session)
        )
        m_svc = MissionEngineService(
            PostgresTenantMissionRepository(tgt_session, ctx),
            target.unit_of_work,
            outbox_repo,
            clock=tick_clock,
        )
        sched_svc = MissionSchedulerService(
            PostgresTenantMissionScheduleRepository(tgt_session, ctx),
            m_svc,
            target.unit_of_work,
            clock=tick_clock,
        )
        processor = OutboxProcessor(
            outbox_repo, container.dispatcher, unit_of_work=target.unit_of_work
        )
        return m_svc, sched_svc, processor

    return backend, container, make_services, advance, lambda: current["now"]


def test_mission_schedule_and_budget_domain_guards():
    with pytest.raises(ValueError, match="max_executions_per_window"):
        MissionExecutionBudget(max_executions_per_window=0)
    with pytest.raises(ValueError, match="max_executions_per_window"):
        MissionExecutionBudget(max_executions_per_window=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="window_seconds"):
        MissionExecutionBudget(window_seconds=0)
    with pytest.raises(ValueError, match="max_ai_calls_per_mission"):
        MissionExecutionBudget(max_ai_calls_per_mission=-1)
    with pytest.raises(ValueError, match="lease_seconds"):
        MissionExecutionBudget(lease_seconds=9)

    now = datetime(2026, 12, 7, 18, 0, tzinfo=UTC)
    tenant_id, requester_id = uuid4(), uuid4()

    # ADR-075: A4 schedules rejected.
    with pytest.raises(ValueError, match="A4"):
        MissionSchedule.create(
            schedule_id=uuid4(),
            tenant_id=tenant_id,
            requester_id=requester_id,
            mission_key_prefix="SCHED-BAD",
            title="Forbidden autonomous schedule",
            agent_level="A4",
            risk_level=MissionRiskLevel.LOW,
            interval_seconds=300,
            next_run_at=now,
            now=now,
        )

    # High-risk, medium-risk, or A3 schedules cannot enable auto_approve_low_risk.
    for level, risk in (
        ("A2", MissionRiskLevel.HIGH),
        ("A2", MissionRiskLevel.CRITICAL),
        ("A1", MissionRiskLevel.MEDIUM),
        ("A3", MissionRiskLevel.LOW),
    ):
        with pytest.raises(ValueError, match="auto_approve_low_risk"):
            MissionSchedule.create(
                schedule_id=uuid4(),
                tenant_id=tenant_id,
                requester_id=requester_id,
                mission_key_prefix="SCHED-GATE",
                title="Gated schedule",
                agent_level=level,
                risk_level=risk,
                interval_seconds=300,
                next_run_at=now,
                auto_approve_low_risk=True,
                now=now,
            )

    with pytest.raises(ValueError, match="interval_seconds"):
        MissionSchedule.create(
            schedule_id=uuid4(),
            tenant_id=tenant_id,
            requester_id=requester_id,
            mission_key_prefix="SCHED-FAST",
            title="Too frequent",
            agent_level="A1",
            risk_level=MissionRiskLevel.LOW,
            interval_seconds=59,
            next_run_at=now,
            now=now,
        )

    sched = MissionSchedule.create(
        schedule_id=uuid4(),
        tenant_id=tenant_id,
        requester_id=requester_id,
        mission_key_prefix="CLUB-DIGEST",
        title="Daily customer club summary",
        agent_level="A1",
        risk_level=MissionRiskLevel.LOW,
        interval_seconds=300,
        next_run_at=now,
        auto_approve_low_risk=True,
        now=now,
    )
    assert not sched.requires_approval
    assert sched.slot_mission_id(now) == sched.slot_mission_id(now)
    assert sched.slot_mission_key(now) == "CLUB-DIGEST-20261207T180000Z"

    # Coalesces missed 15-minute outage cleanly to the next future slot.
    after_outage = now + timedelta(minutes=16)
    advanced = sched.mark_dispatched(slot_time=now, now=after_outage)
    assert advanced.next_run_at == now + timedelta(minutes=20)
    assert advanced.last_dispatched_at == now


@pytest.mark.parametrize(
    "runner_harness",
    ["memory", pytest.param("postgres", marks=pytest.mark.postgres)],
    indirect=True,
)
def test_runner_recovers_lease_enforces_single_active_and_ai_budget(runner_harness):
    _backend, container, make_services, advance, get_now = runner_harness
    tenant_id = uuid4()
    writer_ctx = TenantContext(tenant_id, uuid4())
    owner_ctx = TenantContext(tenant_id, uuid4())
    worker_ctx = TenantContext(tenant_id, uuid4())
    writer_svc, _, _ = make_services(writer_ctx)
    owner_svc, _, processor = make_services(owner_ctx, fresh=True)
    worker_svc, _, _ = make_services(worker_ctx, fresh=True)

    # RBAC fail-closed checks for runner.
    runner = GovernedMissionRunner(
        owner_svc,
        handlers={},
        outbox_processor=processor,
        ai_gateway=container.ai_gateway,
        clock=get_now,
    )
    with pytest.raises(PermissionError):
        runner.run_once(writer_ctx, actor_kind="user", role="writer")
    with pytest.raises(PermissionError):
        runner.run_once(owner_ctx, actor_kind="service", role="owner")
    with pytest.raises(PermissionError):
        runner.run_once(None, actor_kind="user", role="owner")

    # Stale mission A gets claimed directly then expires before runner tick.
    m1_id = uuid4()
    writer_svc.enqueue_mission(
        writer_ctx,
        actor_kind="user",
        role="writer",
        mission_id=m1_id,
        mission_key="DIGEST-STALE-01",
        title="Recoverable AI digest",
        agent_level="A1",
        risk_level=MissionRiskLevel.LOW,
        requires_approval=False,
        request_id=uuid4(),
    )
    owner_svc.approve_mission(
        owner_ctx, actor_kind="user", role="owner", mission_id=m1_id, request_id=uuid4()
    )
    owner_svc.claim_mission(
        owner_ctx,
        actor_kind="user",
        role="owner",
        mission_id=m1_id,
        lease_seconds=30,
        request_id=uuid4(),
    )

    # Active mission check before lease expiration returns busy_active_mission.
    busy_report = runner.run_once(worker_ctx, actor_kind="user", role="owner")
    assert busy_report.status == "busy_active_mission"
    assert busy_report.mission_id == m1_id

    advance(seconds=60)
    m2_id = uuid4()
    writer_svc.enqueue_mission(
        writer_ctx,
        actor_kind="user",
        role="writer",
        mission_id=m2_id,
        mission_key="DIGEST-SECOND-02",
        title="Second queued digest",
        agent_level="A1",
        risk_level=MissionRiskLevel.LOW,
        requires_approval=False,
        request_id=uuid4(),
    )
    owner_svc.approve_mission(
        owner_ctx, actor_kind="user", role="owner", mission_id=m2_id, request_id=uuid4()
    )

    def digest_handler(mission, exec_ctx):
        res = exec_ctx.invoke_ai(
            AIRequest(
                task="club_follow_up",
                request_id=uuid4(),
                actor_id=str(exec_ctx.tenant_context.actor_id),
                context={"returning_members": 4},
                fallback=lambda: {"summary": "steady"},
                deterministic_explanation="steady_returning_members",
            )
        )
        assert res.source == "rule_based"
        # Second call exceeds max_ai_calls_per_mission=1 and fails closed.
        with pytest.raises(PermissionError, match="budget exhausted"):
            exec_ctx.invoke_ai(
                AIRequest(
                    task="club_follow_up",
                    request_id=uuid4(),
                    actor_id=str(exec_ctx.tenant_context.actor_id),
                    context={},
                    fallback=lambda: {},
                )
            )
        return f"runner:{mission.mission_key}:done"

    delivered = []
    for event_cls in (MissionEnqueued, MissionApproved, MissionStarted, MissionCompleted):
        container.bus.subscribe(event_cls, delivered.append)

    bounded_runner = GovernedMissionRunner(
        worker_svc,
        handlers={"DIGEST-STALE-01": digest_handler, "DIGEST-SECOND-02": digest_handler},
        outbox_processor=processor,
        ai_gateway=container.ai_gateway,
        budget_policy=MissionExecutionBudget(max_executions_per_window=1, max_ai_calls_per_mission=1),
        clock=get_now,
    )

    first_report = bounded_runner.run_once(worker_ctx, actor_kind="user", role="owner")
    assert first_report.status == "executed_succeeded"
    assert first_report.mission_id == m1_id
    assert first_report.recovered_mission_ids == (m1_id,)
    assert first_report.ai_calls_used == 1
    assert first_report.ai_rule_based == 1
    assert first_report.ai_model_assisted == 0
    assert first_report.ai_circuit_state == "closed"
    assert first_report.checkpoint_ref == "runner:DIGEST-STALE-01:done"
    assert first_report.outbox_delivered >= 1
    assert any(isinstance(ev, MissionCompleted) and ev.mission_id == m1_id for ev in delivered)

    # Budget window of 1 prevents claiming mission 2 until window expires.
    exhausted = bounded_runner.run_once(worker_ctx, actor_kind="user", role="owner")
    assert exhausted.status == "budget_exhausted"
    assert exhausted.mission_id is None


@pytest.mark.parametrize(
    "runner_harness",
    ["memory", pytest.param("postgres", marks=pytest.mark.postgres)],
    indirect=True,
)
def test_runner_failure_triggers_bounded_retry_without_leaking_secrets(runner_harness):
    _backend, _container, make_services, _advance, get_now = runner_harness
    tenant_id = uuid4()
    ctx = TenantContext(tenant_id, uuid4())
    svc, _, processor = make_services(ctx)
    mission_id = uuid4()
    svc.enqueue_mission(
        ctx,
        actor_kind="user",
        role="writer",
        mission_id=mission_id,
        mission_key="FAIL-RETRY-01",
        title="Failing job",
        agent_level="A1",
        risk_level=MissionRiskLevel.LOW,
        requires_approval=False,
        max_attempts=2,
        request_id=uuid4(),
    )
    svc.approve_mission(
        ctx, actor_kind="user", role="owner", mission_id=mission_id, request_id=uuid4()
    )

    def flaky_handler(_mission, _exec_ctx):
        raise RuntimeError("do not leak sk-secret12345678 or 09123456789")

    runner = GovernedMissionRunner(
        svc, handlers={"FAIL-RETRY-01": flaky_handler}, outbox_processor=processor, clock=get_now
    )
    reports = runner.run_ticks(ctx, max_ticks=3, actor_kind="user", role="owner")
    assert [r.status for r in reports] == ["executed_failed", "executed_failed", "idle"]
    assert all(r.error_code == "runner_error:RuntimeError" for r in reports[:2])

    final_mission = svc.get_mission(ctx, actor_kind="user", role="reader", mission_id=mission_id)
    assert final_mission is not None
    assert final_mission.status is MissionStatus.FAILED
    assert final_mission.attempt_count == 2
    checkpoints = svc.list_checkpoints(ctx, actor_kind="user", role="reader", mission_id=mission_id)
    assert all("sk-secret" not in c.note and "09123456789" not in c.note for c in checkpoints)


@pytest.mark.parametrize(
    "runner_harness",
    ["memory", pytest.param("postgres", marks=pytest.mark.postgres)],
    indirect=True,
)
def test_scheduler_idempotent_dispatch_approval_gates_and_tenant_isolation(runner_harness):
    _backend, container, make_services, _advance, get_now = runner_harness
    tenant_a, tenant_b = uuid4(), uuid4()
    writer_a = TenantContext(tenant_a, uuid4())
    owner_a = TenantContext(tenant_a, uuid4())
    writer_b = TenantContext(tenant_b, uuid4())

    m_svc_a, sched_a, proc_a = make_services(writer_a)
    m_svc_a_owner, _, _ = make_services(owner_a, fresh=True)
    _, sched_b, _ = make_services(writer_b, fresh=True)

    start_at = get_now()
    sched_high_id = uuid4()
    sched_low_id = uuid4()

    sched_a.register_schedule(
        writer_a,
        actor_kind="user",
        role="writer",
        schedule_id=sched_high_id,
        mission_key_prefix="SCHED-HIGH",
        title="High risk periodic audit",
        agent_level="A2",
        risk_level=MissionRiskLevel.HIGH,
        interval_seconds=300,
        next_run_at=start_at,
        auto_approve_low_risk=False,
    )
    sched_a.register_schedule(
        writer_a,
        actor_kind="user",
        role="writer",
        schedule_id=sched_low_id,
        mission_key_prefix="SCHED-LOW",
        title="Low risk recurring summary",
        agent_level="A1",
        risk_level=MissionRiskLevel.LOW,
        interval_seconds=300,
        next_run_at=start_at,
        auto_approve_low_risk=True,
    )

    # Cross-tenant schedule isolation.
    assert sched_b.schedule_repository.get_schedule(tenant_b, sched_low_id) is None
    assert sched_b.schedule_repository.list_schedules(tenant_b) == []

    # Dispatch due schedules with explicit owner approver for opted-in low-risk schedule.
    dispatched = sched_a.dispatch_due_schedules(
        writer_a, actor_kind="user", role="writer", approver_context=owner_a
    )
    assert len(dispatched) == 2
    by_prefix = {m.mission_key.rsplit("-", 1)[0]: m for m in dispatched}
    assert by_prefix["SCHED-HIGH"].status is MissionStatus.QUEUED
    assert by_prefix["SCHED-LOW"].status is MissionStatus.APPROVED

    # Immediate duplicate dispatch does not enqueue extra slots.
    assert sched_a.dispatch_due_schedules(writer_a, approver_context=owner_a) == []

    runner = GovernedMissionRunner(
        m_svc_a_owner,
        handlers={"SCHED-LOW": lambda m, _ctx: f"ok:{m.mission_key}"},
        outbox_processor=proc_a,
        ai_gateway=container.ai_gateway,
        clock=get_now,
    )
    report = runner.run_once(owner_a, actor_kind="user", role="owner")
    assert report.status == "executed_succeeded"
    assert report.mission_id == by_prefix["SCHED-LOW"].mission_id
    # High-risk scheduled task remains gated until explicit independent approval.
    high_mission = m_svc_a.get_mission(
        writer_a, actor_kind="user", role="reader", mission_id=by_prefix["SCHED-HIGH"].mission_id
    )
    assert high_mission is not None
    assert high_mission.status is MissionStatus.QUEUED


def test_runner_blocks_live_model_when_dry_run_required():
    container = Container(backend="memory")
    repo = InMemoryMissionRepository(container.database_provider.session.store)
    ctx = TenantContext(uuid4(), uuid4())
    svc = MissionEngineService(repo, container.unit_of_work, container.outbox_repository)
    live_gateway = AIGateway(policy=AIGatewayPolicy(live_model_enabled=True))

    mission_id = uuid4()
    svc.enqueue_mission(
        ctx,
        actor_kind="user",
        role="writer",
        mission_id=mission_id,
        mission_key="DRY-RUN-GUARD",
        title="Dry run guard mission",
        agent_level="A1",
        risk_level=MissionRiskLevel.LOW,
        requires_approval=False,
        request_id=uuid4(),
    )
    svc.approve_mission(
        ctx, actor_kind="user", role="owner", mission_id=mission_id, request_id=uuid4()
    )

    def try_live_call(_mission, exec_ctx):
        exec_ctx.invoke_ai(
            AIRequest(
                task="club_follow_up",
                request_id=uuid4(),
                actor_id="owner-1",
                context={},
                fallback=lambda: {},
            )
        )
        return "unreachable"

    runner = GovernedMissionRunner(
        svc,
        handlers={"DRY-RUN-GUARD": try_live_call},
        ai_gateway=live_gateway,
        budget_policy=MissionExecutionBudget(require_live_model_disabled_dry_run=True),
    )
    report = runner.run_once(ctx, actor_kind="user", role="owner")
    assert report.status == "executed_failed"
    assert report.error_code == "runner_error:PermissionError"


def test_mission_runner_cli_fails_closed_without_database_config(monkeypatch, capsys):
    for var in ("BAIOS_POSTGRES_URL", "DATABASE_URL"):
        monkeypatch.delenv(var, raising=False)
    exit_code = mission_runner_cli.main(
        ["status", "--tenant-id", str(uuid4()), "--actor-id", str(uuid4())]
    )
    assert exit_code == 1
    assert '"database_not_configured"' in capsys.readouterr().out


@pytest.mark.parametrize("runner_harness", [pytest.param("postgres", marks=pytest.mark.postgres)], indirect=True)
def test_runner_durable_budget_survives_restart_and_fails_closed(runner_harness):
    from application.budget_ledger import MISSION_EXECUTION_SCOPE
    from infrastructure.budget_ledger_postgres import PostgresBudgetLedger
    from infrastructure.database.postgres import PostgresSession

    _, container, make_services, _, mission_clock = runner_harness
    ctx = TenantContext(uuid4(), uuid4())
    svc, _, _ = make_services(ctx)
    ids = [uuid4(), uuid4()]
    for i, mission_id in enumerate(ids):
        svc.enqueue_mission(ctx, actor_kind="user", role="writer", mission_id=mission_id,
            mission_key=f"BUDGET-TEST-{i}", title="Synthetic budget check", agent_level="A1",
            risk_level=MissionRiskLevel.LOW, requires_approval=False, request_id=uuid4())
        svc.approve_mission(ctx, actor_kind="user", role="owner", mission_id=mission_id,
                            request_id=uuid4())

    handled = []
    def handler(mission, _context):
        handled.append(mission.mission_id)
        return "synthetic-checkpoint"

    def new_runner():
        service, _, _ = make_services(ctx, fresh=True)
        ledger = PostgresBudgetLedger(PostgresSession(container.database_provider.connection))
        return GovernedMissionRunner(service, handlers={"BUDGET-TEST": handler},
            budget_policy=MissionExecutionBudget(max_executions_per_window=1),
            budget_ledger=ledger, clock=mission_clock)

    first = new_runner().run_once(ctx)
    assert first.status == "executed_succeeded" and len(handled) == 1
    assert new_runner().run_once(ctx).status == "budget_exhausted"
    # The worker's clock is deliberately fixed in the past by the harness;
    # only the PostgreSQL clock is used for the durable counting window.
    with container.database_provider.session.cursor() as cursor:
        cursor.execute("SELECT status, reserved_at, clock_timestamp() AS db_now "
            "FROM baios_budget_ledger WHERE tenant_id=%s AND scope=%s", (ctx.tenant_id, MISSION_EXECUTION_SCOPE))
        row = cursor.fetchone()
        assert row["status"] == "committed"
        assert timedelta(0) <= row["db_now"] - row["reserved_at"] < timedelta(minutes=1)
        cursor.execute("ALTER TABLE baios_budget_ledger RENAME TO ledger_unavailable")
    unavailable = new_runner().run_once(ctx)
    assert unavailable.status == "budget_unavailable"
    assert unavailable.error_code == "budget_ledger_unavailable"
    assert len(handled) == 1
    remaining = svc.list_missions(ctx, actor_kind="user", role="owner", status=MissionStatus.APPROVED)
    assert len(remaining) == 1 and remaining[0].mission_id not in handled


@pytest.mark.parametrize(
    "runner_harness",
    ["memory", pytest.param("postgres", marks=pytest.mark.postgres)],
    indirect=True,
)
def test_runner_preserves_committed_success_when_outbox_is_unavailable(runner_harness, monkeypatch):
    _, container, make_services, _, clock = runner_harness
    ctx = TenantContext(uuid4(), uuid4())
    svc, _, processor = make_services(ctx)
    mission_id = uuid4()
    svc.enqueue_mission(
        ctx, actor_kind="user", role="writer", mission_id=mission_id,
        mission_key="DELIVERY-01", title="Synthetic delivery check", agent_level="A1",
        risk_level=MissionRiskLevel.LOW, requires_approval=False, request_id=uuid4(),
    )
    svc.approve_mission(
        ctx, actor_kind="user", role="owner", mission_id=mission_id, request_id=uuid4()
    )

    handled, completions = [], []
    container.bus.subscribe(MissionCompleted, completions.append)

    def handle(mission, _exec_ctx):
        handled.append(mission.mission_id)
        return "synthetic-checkpoint"

    process_pending = processor.process_pending

    def unavailable(*, limit):
        raise RuntimeError("simulated outbox outage with private detail")

    runner = GovernedMissionRunner(
        svc, handlers={"DELIVERY-01": handle}, outbox_processor=processor, clock=clock
    )
    monkeypatch.setattr(processor, "process_pending", unavailable)
    report = runner.run_once(ctx)
    assert report.status == "executed_succeeded"
    assert report.checkpoint_ref == "synthetic-checkpoint"
    assert report.error_code is None
    assert report.outbox_error_code == "outbox_delivery_unavailable"
    assert report.outbox_delivered == 0
    assert "private detail" not in repr(report)
    assert mission_runner_cli._serialize_report(report)["outbox_error_code"] == report.outbox_error_code
    assert completions == []

    fresh_service, _, _ = make_services(ctx, fresh=True)
    persisted = fresh_service.get_mission(ctx, actor_kind="user", role="reader", mission_id=mission_id)
    assert persisted is not None and persisted.status is MissionStatus.SUCCEEDED
    assert persisted.attempt_count == 1

    monkeypatch.setattr(processor, "process_pending", process_pending)
    recovered = runner.run_once(ctx)
    assert recovered.status == "idle"
    assert recovered.outbox_delivered > 0
    assert "outbox_error_code" not in mission_runner_cli._serialize_report(recovered)
    assert handled == [mission_id]
    assert [event.mission_id for event in completions] == [mission_id]
