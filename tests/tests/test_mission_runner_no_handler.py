"""Regression tests: approved work with no registered handler fails closed.

Previously the CLI wired ``handlers={}`` into ``GovernedMissionRunner`` and
``run_once`` folded "approved missions are waiting but nothing can run
them" into a misleading ``idle`` report (exit code 0 from the CLI). These
tests pin the explicit ``no_handler`` behaviour and the handler-registry
validation, using only synthetic in-memory data.
"""

from uuid import uuid4

import pytest

from application.use_cases.mission_engine import MissionEngineService
from application.use_cases.mission_runner import GovernedMissionRunner
from bootstrap import mission_runner_cli
from bootstrap.container import Container
from domains.missions.mission import MissionRiskLevel, MissionStatus
from infrastructure.repositories.mission_repository import InMemoryMissionRepository
from shared.tenant_context import TenantContext


def _service_and_context():
    container = Container(backend="memory")
    repo = InMemoryMissionRepository(container.database_provider.session.store)
    service = MissionEngineService(repo, container.unit_of_work, container.outbox_repository)
    return container, service, TenantContext(uuid4(), uuid4())


def _approved_mission(service, ctx, mission_key):
    mission_id = uuid4()
    service.enqueue_mission(
        ctx,
        actor_kind="user",
        role="writer",
        mission_id=mission_id,
        mission_key=mission_key,
        title="Synthetic waiting mission",
        agent_level="A1",
        risk_level=MissionRiskLevel.LOW,
        requires_approval=False,
        request_id=uuid4(),
    )
    service.approve_mission(
        ctx, actor_kind="user", role="owner", mission_id=mission_id, request_id=uuid4()
    )
    return mission_id


def test_empty_registry_reports_no_handler_not_idle_and_keeps_mission_approved():
    container, service, ctx = _service_and_context()
    mission_id = _approved_mission(service, ctx, "SYNTH-WAITING-01")

    runner = GovernedMissionRunner(
        service, handlers={}, outbox_processor=container.outbox_processor
    )
    report = runner.run_once(ctx, actor_kind="user", role="owner")

    assert report.status == "no_handler"
    assert report.error_code == "no_handler_registered"
    assert report.mission_id == mission_id
    assert report.unhandled_mission_ids == (mission_id,)
    assert report.checkpoint_ref is None

    # Nothing was claimed, failed, or dropped: the mission is still waiting.
    stored = service.get_mission(ctx, actor_kind="user", role="reader", mission_id=mission_id)
    assert stored is not None
    assert stored.status is MissionStatus.APPROVED
    assert stored.attempt_count == 0

    # The CLI serialization exposes the unhandled ids explicitly.
    payload = mission_runner_cli._serialize_report(report)
    assert payload["status"] == "no_handler"
    assert payload["unhandled_mission_ids"] == [str(mission_id)]


def test_no_waiting_work_still_reports_idle_with_empty_registry():
    _container, service, ctx = _service_and_context()
    runner = GovernedMissionRunner(service, handlers={})
    report = runner.run_once(ctx, actor_kind="user", role="owner")
    assert report.status == "idle"
    assert report.error_code is None
    assert report.unhandled_mission_ids == ()


def test_unhandled_ready_missions_are_listed_alongside_executed_one():
    _container, service, ctx = _service_and_context()
    handled_id = _approved_mission(service, ctx, "SYNTH-HANDLED-01")
    waiting_id = _approved_mission(service, ctx, "SYNTH-WAITING-02")

    runner = GovernedMissionRunner(
        service, handlers={"SYNTH-HANDLED": lambda mission, _ctx: "synthetic-checkpoint"}
    )
    assert runner.registered_handler_keys == ("SYNTH-HANDLED",)
    assert runner.resolves_handler("SYNTH-HANDLED-01") is True
    assert runner.resolves_handler("SYNTH-WAITING-02") is False

    report = runner.run_once(ctx, actor_kind="user", role="owner")
    assert report.status == "executed_succeeded"
    assert report.mission_id == handled_id
    assert report.unhandled_mission_ids == (waiting_id,)


def test_dependency_blocked_mission_is_not_reported_as_unhandled():
    _container, service, ctx = _service_and_context()
    blocker_id = _approved_mission(service, ctx, "SYNTH-BLOCKER-01")
    dependent_id = uuid4()
    service.enqueue_mission(
        ctx,
        actor_kind="user",
        role="writer",
        mission_id=dependent_id,
        mission_key="SYNTH-DEPENDENT-01",
        title="Synthetic dependent mission",
        agent_level="A1",
        risk_level=MissionRiskLevel.LOW,
        requires_approval=False,
        dependencies=(blocker_id,),
        request_id=uuid4(),
    )
    service.approve_mission(
        ctx, actor_kind="user", role="owner", mission_id=dependent_id, request_id=uuid4()
    )

    runner = GovernedMissionRunner(service, handlers={})
    report = runner.run_once(ctx, actor_kind="user", role="owner")
    # Only the dependency-ready blocker is unhandled; the dependent mission
    # is not ready yet and must not be counted.
    assert report.status == "no_handler"
    assert report.unhandled_mission_ids == (blocker_id,)


def test_invalid_handler_registry_entries_fail_fast():
    _container, service, _ctx = _service_and_context()
    with pytest.raises(ValueError):
        GovernedMissionRunner(service, handlers={"": lambda m, c: "x"})
    with pytest.raises(ValueError):
        GovernedMissionRunner(service, handlers={"bad key!": lambda m, c: "x"})
    with pytest.raises(TypeError):
        GovernedMissionRunner(service, handlers={"SYNTH-OK": "not-callable"})


def test_cli_registry_is_the_single_explicit_seam():
    # Exactly one production mission type is registered (the read-only
    # club follow-up recommendation); the registry must say so explicitly
    # instead of the CLI passing a bare ``handlers={}`` literal, and it
    # requires the tenant-scoped club factory.
    handlers = mission_runner_cli.build_mission_handlers(lambda context: None)
    assert list(handlers) == ["CLUB-FOLLOW-UP"]
    assert callable(handlers["CLUB-FOLLOW-UP"])


def test_cli_rejects_zero_uuids_and_abbreviated_flags():
    zero_uuid = "00000000-0000-0000-0000-000000000000"
    valid_uuid = str(uuid4())
    for argv in (
        ["status", "--tenant-id", zero_uuid, "--actor-id", valid_uuid],
        ["status", "--tenant-id", valid_uuid, "--actor-id", zero_uuid],
        ["run-once", "--tenant", valid_uuid, "--actor-id", valid_uuid],
    ):
        with pytest.raises(SystemExit) as failure:
            mission_runner_cli.main(argv)
        assert failure.value.code == 2
