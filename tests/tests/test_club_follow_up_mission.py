"""Regression tests: first production mission type (read-only club follow-up).

Synthetic in-memory data only. The handler must compute the existing
deterministic recommendation over aggregate counts, require independent
human approval, stay inside the runner tenant, make no AI call, and
write/send nothing to customer data.
"""

from types import SimpleNamespace
from uuid import uuid4

import pytest

from application.use_cases.club_follow_up_mission import make_club_follow_up_handler
from application.use_cases.customer_club import CustomerClub
from application.use_cases.mission_engine import MissionEngineService
from application.use_cases.mission_runner import GovernedMissionRunner
from bootstrap import mission_runner_cli
from bootstrap.container import Container
from domains.customer_club.report import ClubReport
from domains.missions.mission import MissionRiskLevel, MissionStatus
from infrastructure.repositories.mission_repository import InMemoryMissionRepository
from shared.tenant_context import TenantContext

_KEY = "CLUB-FOLLOW-UP-20261201-20261207"


class _ReadOnlyRepository:
    """Aggregate-report stub; any customer-data write fails the test."""

    def __init__(self, reports):
        self._reports = list(reports)
        self.report_calls = 0
        self.write_calls = []

    def report(self, starts_at, ends_at):
        self.report_calls += 1
        return self._reports.pop(0)

    def insert_member(self, member):
        self.write_calls.append("insert_member")
        raise AssertionError("mission handler must not write customer data")

    def insert_activity(self, activity):
        self.write_calls.append("insert_activity")
        raise AssertionError("mission handler must not write customer data")


def _exploding(name):
    def fail(*args, **kwargs):
        raise AssertionError(f"mission handler must not touch {name}")

    return fail


def _club_factory(reports_by_tenant, factory_contexts, repositories):
    def factory(context):
        factory_contexts.append(context)
        repository = _ReadOnlyRepository(reports_by_tenant[context.tenant_id])
        repositories.append(repository)
        return CustomerClub(
            repository,
            SimpleNamespace(run=_exploding("unit_of_work")),
            SimpleNamespace(save=_exploding("outbox")),
        )

    return factory


def _service():
    container = Container(backend="memory")
    repo = InMemoryMissionRepository(container.database_provider.session.store)
    return MissionEngineService(repo, container.unit_of_work, container.outbox_repository)


def _approved_mission(service, tenant_id, mission_key, *, requires_approval=True):
    writer = TenantContext(tenant_id, uuid4())
    owner = TenantContext(tenant_id, uuid4())
    mission_id = uuid4()
    service.enqueue_mission(
        writer,
        actor_kind="user",
        role="writer",
        mission_id=mission_id,
        mission_key=mission_key,
        title="Synthetic club follow-up recommendation",
        agent_level="A1",
        risk_level=MissionRiskLevel.LOW,
        requires_approval=requires_approval,
        request_id=uuid4(),
    )
    if requires_approval:
        service.submit_for_approval(
            writer, actor_kind="user", role="writer",
            mission_id=mission_id, request_id=uuid4(),
        )
    service.approve_mission(
        owner, actor_kind="user", role="owner",
        mission_id=mission_id, request_id=uuid4(),
    )
    return owner, mission_id


def test_approved_mission_runs_read_only_and_only_recommends():
    service = _service()
    tenant_id = uuid4()
    owner, mission_id = _approved_mission(service, tenant_id, _KEY)
    contexts, repositories = [], []
    factory = _club_factory(
        {tenant_id: [ClubReport(1, 2, 3, 2), ClubReport(4, 5, 6, 5)]},
        contexts, repositories,
    )
    runner = GovernedMissionRunner(
        service, handlers=mission_runner_cli.build_mission_handlers(factory)
    )

    report = runner.run_once(owner, actor_kind="user", role="owner")

    assert report.status == "executed_succeeded"
    assert report.ai_calls_used == 0
    assert report.checkpoint_ref == (
        "club-follow-up:v1:2026-12-01..2026-12-07"
        ":reason=fewer_returning_members:returning=2:previous=5"
        ":owner-action-required"
    )
    assert [context.tenant_id for context in contexts] == [tenant_id]
    assert repositories[0].report_calls == 2
    assert repositories[0].write_calls == []
    stored = service.get_mission(
        owner, actor_kind="user", role="reader", mission_id=mission_id
    )
    assert stored.status is MissionStatus.SUCCEEDED
    assert stored.checkpoint_ref == report.checkpoint_ref


def test_invalid_window_payload_fails_without_reading_club_data():
    service = _service()
    tenant_id = uuid4()
    owner, _mission_id = _approved_mission(
        service, tenant_id, "CLUB-FOLLOW-UP-20261301-20261307"
    )
    contexts, repositories = [], []
    factory = _club_factory({tenant_id: []}, contexts, repositories)
    runner = GovernedMissionRunner(
        service, handlers=mission_runner_cli.build_mission_handlers(factory)
    )

    report = runner.run_once(owner, actor_kind="user", role="owner")

    assert report.status == "executed_failed"
    assert report.checkpoint_ref is None
    assert contexts == []
    assert repositories == []


def test_auto_approved_mission_cannot_execute_without_independent_approval():
    service = _service()
    tenant_id = uuid4()
    owner, _mission_id = _approved_mission(
        service, tenant_id, _KEY, requires_approval=False
    )
    contexts, repositories = [], []
    factory = _club_factory({tenant_id: []}, contexts, repositories)
    runner = GovernedMissionRunner(
        service, handlers=mission_runner_cli.build_mission_handlers(factory)
    )

    report = runner.run_once(owner, actor_kind="user", role="owner")

    assert report.status == "executed_failed"
    assert contexts == []
    assert repositories == []


def test_handler_denies_cross_tenant_mission_before_factory():
    service = _service()
    tenant_id = uuid4()
    owner, mission_id = _approved_mission(service, tenant_id, _KEY)
    mission = service.get_mission(
        owner, actor_kind="user", role="reader", mission_id=mission_id
    )
    contexts, repositories = [], []
    handler = make_club_follow_up_handler(
        _club_factory({tenant_id: []}, contexts, repositories)
    )
    other_tenant_ctx = SimpleNamespace(
        tenant_context=TenantContext(uuid4(), uuid4())
    )

    with pytest.raises(PermissionError):
        handler(mission, other_tenant_ctx)
    assert contexts == []
    assert repositories == []


def test_each_tenant_reads_only_its_own_aggregate_counts():
    reports = {}
    checkpoints = {}
    for returning, previous in ((2, 5), (7, 3)):
        service = _service()
        tenant_id = uuid4()
        reports[tenant_id] = [
            ClubReport(0, 1, 1, returning),
            ClubReport(0, 1, 1, previous),
        ]
        owner, _mission_id = _approved_mission(service, tenant_id, _KEY)
        contexts, repositories = [], []
        runner = GovernedMissionRunner(
            service,
            handlers=mission_runner_cli.build_mission_handlers(
                _club_factory(reports, contexts, repositories)
            ),
        )
        report = runner.run_once(owner, actor_kind="user", role="owner")
        assert report.status == "executed_succeeded"
        assert [context.tenant_id for context in contexts] == [tenant_id]
        checkpoints[tenant_id] = report.checkpoint_ref

    assert ":returning=2:previous=5:" in list(checkpoints.values())[0]
    assert ":reason=no_decline_in_returning_members:returning=7:previous=3:" in (
        list(checkpoints.values())[1]
    )
