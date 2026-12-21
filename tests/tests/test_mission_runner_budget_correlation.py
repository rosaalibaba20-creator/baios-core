"""Regression tests: one execution id correlates budget reservation and claim.

Previously ``GovernedMissionRunner`` minted a fresh ``uuid4()`` for the
budget idempotency key, another for the reservation ``request_id``, and yet
others for claim and complete/fail, and the tick report returned none of
them — so a ``baios_budget_ledger`` row could not be traced to the mission
transition it paid for (or back). These tests pin the single per-tick
``execution_id`` threaded through reserve -> claim -> complete/fail and the
refund paths, using a recording fake ledger and synthetic in-memory data.
"""

import json
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from application.budget_ledger import (
    STATUS_RESERVED,
    BudgetLedgerUnavailable,
    BudgetReservation,
)
from application.use_cases.mission_engine import MissionEngineService
from application.use_cases.mission_runner import GovernedMissionRunner
from bootstrap import mission_runner_cli
from bootstrap.container import Container
from domains.missions.mission import MissionRiskLevel, MissionStatus
from infrastructure.repositories.mission_repository import (
    InMemoryMissionRepository,
    MissionConflictError,
)
from shared.tenant_context import TenantContext


class RecordingLedger:
    """Fake BudgetLedger recording every call; behaviour knobs per test."""

    def __init__(self, *, reserve_result="reserved"):
        self.reserve_result = reserve_result  # "reserved" | "exhausted" | "unavailable"
        self.reserves = []
        self.commits = []
        self.refunds = []

    def reserve(self, *, tenant_id, scope, idempotency_key, limit, window_seconds,
                subject_id=None, request_id=None, now=None):
        self.reserves.append(
            {"tenant_id": tenant_id, "scope": scope,
             "idempotency_key": idempotency_key, "request_id": request_id}
        )
        if self.reserve_result == "unavailable":
            raise BudgetLedgerUnavailable("synthetic ledger outage")
        if self.reserve_result == "exhausted":
            return None
        moment = datetime.now(UTC)
        return BudgetReservation(
            ledger_id=uuid4(),
            tenant_id=tenant_id,
            scope=scope,
            subject_id=subject_id,
            idempotency_key=idempotency_key,
            status=STATUS_RESERVED,
            reserved_at=moment,
            expires_at=moment + timedelta(seconds=window_seconds),
            request_id=request_id,
        )

    def commit(self, *, tenant_id, scope, idempotency_key):
        self.commits.append(idempotency_key)
        return True

    def refund(self, *, tenant_id, scope, idempotency_key):
        self.refunds.append(idempotency_key)
        return True


class RecordingService:
    """Delegating wrapper recording claim/complete/fail request_ids."""

    def __init__(self, inner, *, claim_conflict=False):
        self._inner = inner
        self.claim_conflict = claim_conflict
        self.request_ids = {}

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def claim_mission(self, *args, **kwargs):
        self.request_ids["claim"] = kwargs["request_id"]
        if self.claim_conflict:
            raise MissionConflictError("synthetic claim conflict")
        return self._inner.claim_mission(*args, **kwargs)

    def complete_mission(self, *args, **kwargs):
        self.request_ids["complete"] = kwargs["request_id"]
        return self._inner.complete_mission(*args, **kwargs)

    def fail_or_requeue_mission(self, *args, **kwargs):
        self.request_ids["fail"] = kwargs["request_id"]
        return self._inner.fail_or_requeue_mission(*args, **kwargs)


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
        title="Synthetic correlated mission",
        agent_level="A1",
        risk_level=MissionRiskLevel.LOW,
        requires_approval=False,
        request_id=uuid4(),
    )
    service.approve_mission(
        ctx, actor_kind="user", role="owner", mission_id=mission_id, request_id=uuid4()
    )
    return mission_id


def _assert_reservation_names_execution(ledger, execution_id):
    assert isinstance(execution_id, UUID)
    assert len(ledger.reserves) == 1
    reserve = ledger.reserves[0]
    assert reserve["request_id"] == execution_id
    assert reserve["idempotency_key"] == f"mission-execution:{execution_id}"
    return reserve["idempotency_key"]


def test_success_shares_one_execution_id_across_reserve_claim_complete_and_report():
    _container, service, ctx = _service_and_context()
    mission_id = _approved_mission(service, ctx, "SYNTH-CORR-01")
    ledger = RecordingLedger()
    recording = RecordingService(service)
    runner = GovernedMissionRunner(
        recording,
        handlers={"SYNTH-CORR": lambda mission, _ctx: "synthetic-checkpoint"},
        budget_ledger=ledger,
    )

    report = runner.run_once(ctx, actor_kind="user", role="owner")

    assert report.status == "executed_succeeded"
    assert report.mission_id == mission_id
    key = _assert_reservation_names_execution(ledger, report.execution_id)
    assert recording.request_ids == {
        "claim": report.execution_id,
        "complete": report.execution_id,
    }
    assert ledger.commits == [key]
    assert ledger.refunds == []

    stored = service.get_mission(ctx, actor_kind="user", role="reader", mission_id=mission_id)
    assert stored is not None and stored.status is MissionStatus.SUCCEEDED

    # The CLI JSON carries the same id as a string.
    payload = mission_runner_cli._serialize_report(report)
    assert payload["execution_id"] == str(report.execution_id)
    json.dumps(payload)


def test_handler_failure_shares_execution_id_across_reserve_claim_and_fail():
    _container, service, ctx = _service_and_context()
    _approved_mission(service, ctx, "SYNTH-CORR-02")
    ledger = RecordingLedger()
    recording = RecordingService(service)

    def exploding_handler(mission, _ctx):
        raise RuntimeError("synthetic handler failure")

    runner = GovernedMissionRunner(
        recording, handlers={"SYNTH-CORR": exploding_handler}, budget_ledger=ledger
    )
    report = runner.run_once(ctx, actor_kind="user", role="owner")

    assert report.status == "executed_failed"
    key = _assert_reservation_names_execution(ledger, report.execution_id)
    assert recording.request_ids == {
        "claim": report.execution_id,
        "fail": report.execution_id,
    }
    assert ledger.commits == [key]
    assert ledger.refunds == []


def test_no_candidate_refund_names_the_same_execution_id():
    _container, service, ctx = _service_and_context()
    ledger = RecordingLedger()
    recording = RecordingService(service)
    runner = GovernedMissionRunner(
        recording,
        handlers={"SYNTH-CORR": lambda mission, _ctx: "synthetic-checkpoint"},
        budget_ledger=ledger,
    )

    report = runner.run_once(ctx, actor_kind="user", role="owner")

    assert report.status == "idle"
    key = _assert_reservation_names_execution(ledger, report.execution_id)
    assert ledger.refunds == [key]
    assert ledger.commits == []
    assert recording.request_ids == {}


def test_no_handler_refund_names_the_same_execution_id():
    _container, service, ctx = _service_and_context()
    mission_id = _approved_mission(service, ctx, "SYNTH-CORR-03")
    ledger = RecordingLedger()
    runner = GovernedMissionRunner(service, handlers={}, budget_ledger=ledger)

    report = runner.run_once(ctx, actor_kind="user", role="owner")

    assert report.status == "no_handler"
    assert report.unhandled_mission_ids == (mission_id,)
    key = _assert_reservation_names_execution(ledger, report.execution_id)
    assert ledger.refunds == [key]
    assert ledger.commits == []


def test_claim_conflict_refund_names_the_same_execution_id():
    _container, service, ctx = _service_and_context()
    _approved_mission(service, ctx, "SYNTH-CORR-04")
    ledger = RecordingLedger()
    recording = RecordingService(service, claim_conflict=True)
    runner = GovernedMissionRunner(
        recording,
        handlers={"SYNTH-CORR": lambda mission, _ctx: "synthetic-checkpoint"},
        budget_ledger=ledger,
    )

    report = runner.run_once(ctx, actor_kind="user", role="owner")

    assert report.status == "busy_active_mission"
    key = _assert_reservation_names_execution(ledger, report.execution_id)
    assert recording.request_ids == {"claim": report.execution_id}
    assert ledger.refunds == [key]
    assert ledger.commits == []


def test_budget_exhausted_and_unavailable_report_the_attempted_execution_id():
    _container, service, ctx = _service_and_context()
    _approved_mission(service, ctx, "SYNTH-CORR-05")
    for reserve_result, status, error_code in (
        ("exhausted", "budget_exhausted", None),
        ("unavailable", "budget_unavailable", "budget_ledger_unavailable"),
    ):
        ledger = RecordingLedger(reserve_result=reserve_result)
        recording = RecordingService(service)
        runner = GovernedMissionRunner(
            recording,
            handlers={"SYNTH-CORR": lambda mission, _ctx: "synthetic-checkpoint"},
            budget_ledger=ledger,
        )
        report = runner.run_once(ctx, actor_kind="user", role="owner")
        assert report.status == status
        assert report.error_code == error_code
        _assert_reservation_names_execution(ledger, report.execution_id)
        assert ledger.refunds == [] and ledger.commits == []
        assert recording.request_ids == {}


def test_busy_tick_attempts_no_reservation_and_reports_no_execution_id():
    _container, service, ctx = _service_and_context()
    mission_id = _approved_mission(service, ctx, "SYNTH-CORR-06")
    service.claim_mission(
        ctx,
        actor_kind="user",
        role="owner",
        mission_id=mission_id,
        lease_seconds=300,
        enforce_single_running=True,
        request_id=uuid4(),
    )
    ledger = RecordingLedger()
    runner = GovernedMissionRunner(
        service,
        handlers={"SYNTH-CORR": lambda mission, _ctx: "synthetic-checkpoint"},
        budget_ledger=ledger,
    )

    report = runner.run_once(ctx, actor_kind="user", role="owner")

    assert report.status == "busy_active_mission"
    assert report.execution_id is None
    assert ledger.reserves == [] and ledger.refunds == [] and ledger.commits == []


def test_each_tick_mints_a_distinct_execution_id():
    _container, service, ctx = _service_and_context()
    _approved_mission(service, ctx, "SYNTH-CORR-07")
    _approved_mission(service, ctx, "SYNTH-CORR-08")
    ledger = RecordingLedger()
    runner = GovernedMissionRunner(
        service,
        handlers={"SYNTH-CORR": lambda mission, _ctx: "synthetic-checkpoint"},
        budget_ledger=ledger,
    )

    first = runner.run_once(ctx, actor_kind="user", role="owner")
    second = runner.run_once(ctx, actor_kind="user", role="owner")

    assert first.status == second.status == "executed_succeeded"
    assert first.execution_id is not None
    assert second.execution_id is not None
    assert first.execution_id != second.execution_id
    assert [r["request_id"] for r in ledger.reserves] == [
        first.execution_id,
        second.execution_id,
    ]


def test_in_memory_budget_still_correlates_claim_complete_and_report():
    _container, service, ctx = _service_and_context()
    _approved_mission(service, ctx, "SYNTH-CORR-09")
    recording = RecordingService(service)
    runner = GovernedMissionRunner(
        recording,
        handlers={"SYNTH-CORR": lambda mission, _ctx: "synthetic-checkpoint"},
    )

    report = runner.run_once(ctx, actor_kind="user", role="owner")

    assert report.status == "executed_succeeded"
    assert isinstance(report.execution_id, UUID)
    assert recording.request_ids == {
        "claim": report.execution_id,
        "complete": report.execution_id,
    }
