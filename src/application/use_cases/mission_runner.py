"""Governed Mission Runner worker, budget telemetry binding, and scheduled trigger service."""

from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import Event, Lock
from typing import TypeVar
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from application.budget_ledger import (
    MISSION_EXECUTION_SCOPE,
    STATUS_RESERVED,
    BudgetLedger,
    BudgetLedgerUnavailable,
)
from application.use_cases.mission_engine import MissionDependencyError, MissionEngineService
from core.ai_gateway import AIGateway, AIGatewayResult, AIRequest
from domains.missions.mission import (
    Mission,
    MissionRiskLevel,
    MissionStatus,
    validate_mission_key,
    validate_safe_text,
)
from domains.missions.policy import authorize_mission_action
from domains.missions.schedule import MissionExecutionBudget, MissionSchedule
from infrastructure.repositories.mission_repository import MissionConflictError
from shared.tenant_context import TenantContext

T = TypeVar("T")
MissionHandler = Callable[[Mission, "RunnerExecutionContext"], str]


@dataclass(frozen=True)
class RunnerTickReport:
    """Structured diagnostic outcome for a single bounded Mission Runner tick."""

    status: str
    mission_id: UUID | None
    recovered_mission_ids: tuple[UUID, ...]
    ai_calls_used: int
    ai_model_assisted: int
    ai_rule_based: int
    ai_circuit_state: str | None
    checkpoint_ref: str | None
    error_code: str | None
    outbox_delivered: int
    outbox_error_code: str | None = None
    # Approved, dependency-ready missions no registered handler resolves to.
    # Non-empty means work is waiting that this runner cannot execute; it is
    # reported explicitly instead of being folded into a misleading "idle".
    unhandled_mission_ids: tuple[UUID, ...] = ()
    # One execution id per tick, minted before the budget reservation and
    # reused as the reservation's request_id / idempotency-key suffix and as
    # the request_id (event correlation_id) of claim and complete/fail, so a
    # budget-ledger row can be traced to the mission transition it paid for
    # and back. None only when no reservation was attempted (a mission was
    # already running); on budget_exhausted / budget_unavailable it is the id
    # the attempted reservation carried.
    execution_id: UUID | None = None


class RunnerExecutionContext:
    """Budget-enforcing execution wrapper exposing AI Gateway to a claimed mission handler."""

    def __init__(
        self,
        *,
        tenant_context: TenantContext,
        mission: Mission,
        ai_gateway: AIGateway | None,
        max_ai_calls: int,
        require_live_model_disabled_dry_run: bool,
    ) -> None:
        self.tenant_context = tenant_context
        self.mission = mission
        self.ai_gateway = ai_gateway
        self.max_ai_calls = max_ai_calls
        self._require_dry_run = require_live_model_disabled_dry_run
        self._calls_used = 0
        self._model_assisted = 0
        self._rule_based = 0

    @property
    def calls_used(self) -> int:
        return self._calls_used

    @property
    def model_assisted_count(self) -> int:
        return self._model_assisted

    @property
    def rule_based_count(self) -> int:
        return self._rule_based

    def invoke_ai(self, request: AIRequest[T]) -> AIGatewayResult[T]:
        """Execute an AI Gateway request within the mission's strict call budget."""
        if self.ai_gateway is None:
            raise RuntimeError("AI Gateway is not configured for mission runner")
        if request.tenant_id is not None and request.tenant_id != self.tenant_context.tenant_id:
            raise PermissionError("Cross-tenant AI Gateway invocation denied")
        if self._calls_used >= self.max_ai_calls:
            raise PermissionError("Mission AI call budget exhausted")
        if self._require_dry_run and self.ai_gateway.policy.live_model_enabled:
            raise PermissionError("Live external AI models require explicit runner opt-in")
        scoped_request = AIRequest(
            task=request.task,
            request_id=request.request_id,
            actor_id=request.actor_id,
            context=request.context,
            fallback=request.fallback,
            tenant_id=self.tenant_context.tenant_id,
            deterministic_explanation=request.deterministic_explanation,
        )
        result = self.ai_gateway.execute(scoped_request)
        self._calls_used += 1
        if result.source == "model_assisted":
            self._model_assisted += 1
        else:
            self._rule_based += 1
        return result


class GovernedMissionRunner:
    """Bounded worker recovering stale leases, claiming one approved mission, and reporting telemetry."""

    def __init__(
        self,
        mission_service: MissionEngineService,
        handlers: Mapping[str, MissionHandler],
        *,
        outbox_processor=None,
        ai_gateway: AIGateway | None = None,
        budget_policy: MissionExecutionBudget | None = None,
        budget_ledger: BudgetLedger | None = None,
        outbox_batch_limit: int = 50,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if type(outbox_batch_limit) is not int or outbox_batch_limit <= 0:
            raise ValueError("outbox_batch_limit must be positive")
        # Fail fast on registry entries that could never resolve: a handler
        # key must be a valid mission key (exact) or mission-key prefix, and
        # the handler itself must be callable. An empty registry is legal
        # (lease recovery / outbox flushing still run) but is reported as
        # "no_handler" whenever approved work is waiting, never as "idle".
        validated_handlers: dict[str, MissionHandler] = {}
        for key_or_prefix, handler in handlers.items():
            validated_key = validate_mission_key(key_or_prefix)
            if not callable(handler):
                raise TypeError(f"handler for {validated_key!r} must be callable")
            validated_handlers[validated_key] = handler
        self.mission_service = mission_service
        self.handlers = validated_handlers
        self.outbox_processor = outbox_processor
        self.ai_gateway = ai_gateway
        self.budget_policy = budget_policy if budget_policy is not None else MissionExecutionBudget()
        self.budget_ledger = budget_ledger
        self.outbox_batch_limit = outbox_batch_limit
        self._clock = clock or (lambda: datetime.now(UTC))
        self._budget_lock = Lock()
        self._execution_timestamps: deque[datetime] = deque()

    @property
    def registered_handler_keys(self) -> tuple[str, ...]:
        """Sorted exact keys / prefixes this runner can execute."""
        return tuple(sorted(self.handlers))

    def resolves_handler(self, mission_key: str) -> bool:
        """Whether any registered handler would execute ``mission_key``."""
        return self._resolve_handler(mission_key) is not None

    def run_once(
        self,
        worker_context: TenantContext | None,
        *,
        actor_kind: str | None = "user",
        role: str | None = "owner",
    ) -> RunnerTickReport:
        """Recover expired leases, claim at most one ready mission within budget, and run it."""
        context = self._authorize(
            worker_context, actor_kind=actor_kind, role=role, action="mission.execute"
        )
        now = self._clock()
        recovered_ids = self._recover_expired_leases(
            context, actor_kind=actor_kind, role=role, now=now
        )

        # Enforce single-active-mission discipline at the runner level as well.
        running = self.mission_service.list_missions(
            context, actor_kind=actor_kind, role=role, status=MissionStatus.RUNNING
        )
        if running:
            delivered = self._flush_outbox()
            return self._build_report(
                status="busy_active_mission",
                mission_id=running[0].mission_id,
                recovered_ids=recovered_ids,
                outbox_delivered=delivered,
            )

        # Mint the tick's execution id before reserving (reservation still
        # precedes candidate selection, as before) and thread that one id
        # through reserve -> claim -> complete/fail / refund / commit.
        execution_id = uuid4()
        try:
            budget_key = self._reserve_budget_slot(context, now, execution_id)
        except BudgetLedgerUnavailable:
            return self._build_report(
                status="budget_unavailable",
                mission_id=None,
                recovered_ids=recovered_ids,
                error_code="budget_ledger_unavailable",
                execution_id=execution_id,
            )
        if budget_key is None:
            delivered = self._flush_outbox()
            return self._build_report(
                status="budget_exhausted",
                mission_id=None,
                recovered_ids=recovered_ids,
                outbox_delivered=delivered,
                execution_id=execution_id,
            )

        candidate, unhandled_ids = self._select_ready_mission(
            context, actor_kind=actor_kind, role=role
        )
        if candidate is None:
            self._refund_budget_slot(context, budget_key)
            delivered = self._flush_outbox()
            if unhandled_ids:
                # Fail closed and say so: approved work exists but no
                # registered handler can run it. The missions stay APPROVED
                # (nothing is claimed, failed, or silently dropped).
                return self._build_report(
                    status="no_handler",
                    mission_id=unhandled_ids[0],
                    recovered_ids=recovered_ids,
                    error_code="no_handler_registered",
                    outbox_delivered=delivered,
                    unhandled_ids=unhandled_ids,
                    execution_id=execution_id,
                )
            return self._build_report(
                status="recovered_only" if recovered_ids else "idle",
                mission_id=None,
                recovered_ids=recovered_ids,
                outbox_delivered=delivered,
                execution_id=execution_id,
            )

        mission, handler = candidate
        try:
            claimed = self.mission_service.claim_mission(
                context,
                actor_kind=actor_kind,
                role=role,
                mission_id=mission.mission_id,
                lease_seconds=self.budget_policy.lease_seconds,
                enforce_single_running=True,
                request_id=execution_id,
            )
        except (MissionConflictError, MissionDependencyError):
            self._refund_budget_slot(context, budget_key)
            delivered = self._flush_outbox()
            return self._build_report(
                status="busy_active_mission",
                mission_id=None,
                recovered_ids=recovered_ids,
                outbox_delivered=delivered,
                unhandled_ids=unhandled_ids,
                execution_id=execution_id,
            )

        exec_ctx = RunnerExecutionContext(
            tenant_context=context,
            mission=claimed,
            ai_gateway=self.ai_gateway,
            max_ai_calls=self.budget_policy.max_ai_calls_per_mission,
            require_live_model_disabled_dry_run=self.budget_policy.require_live_model_disabled_dry_run,
        )
        error_code: str | None
        try:
            checkpoint_ref = validate_safe_text(
                handler(claimed, exec_ctx), field_name="checkpoint_ref", max_length=160
            )
            self.mission_service.complete_mission(
                context,
                actor_kind=actor_kind,
                role=role,
                mission_id=claimed.mission_id,
                checkpoint_ref=checkpoint_ref,
                request_id=execution_id,
            )
        except Exception as exc:
            error_code = f"runner_error:{type(exc).__name__}"
            self.mission_service.fail_or_requeue_mission(
                context,
                actor_kind=actor_kind,
                role=role,
                mission_id=claimed.mission_id,
                reason=error_code,
                allow_requeue=True,
                request_id=execution_id,
            )
            status = "executed_failed"
            checkpoint_ref = None
        else:
            status = "executed_succeeded"
            error_code = None

        self._commit_budget_slot(context, budget_key)
        # Delivery is retried independently of the already committed mission transition.
        outbox_error_code = None
        try:
            delivered = self._flush_outbox()
        except Exception:
            delivered = 0
            outbox_error_code = "outbox_delivery_unavailable"
        return self._build_report(
            status=status,
            mission_id=claimed.mission_id,
            recovered_ids=recovered_ids,
            exec_ctx=exec_ctx,
            checkpoint_ref=checkpoint_ref,
            error_code=error_code,
            outbox_delivered=delivered,
            outbox_error_code=outbox_error_code,
            unhandled_ids=unhandled_ids,
            execution_id=execution_id,
        )

    def run_ticks(
        self,
        worker_context: TenantContext | None,
        *,
        max_ticks: int,
        actor_kind: str | None = "user",
        role: str | None = "owner",
        stop_event: Event | None = None,
    ) -> list[RunnerTickReport]:
        """Run a strictly bounded sequence of runner ticks until stopped or limit reached."""
        if type(max_ticks) is not int or max_ticks <= 0:
            raise ValueError("max_ticks must be positive")
        reports: list[RunnerTickReport] = []
        for _ in range(max_ticks):
            if stop_event is not None and stop_event.is_set():
                break
            reports.append(self.run_once(worker_context, actor_kind=actor_kind, role=role))
        return reports

    def _resolve_handler(self, mission_key: str) -> MissionHandler | None:
        if mission_key in self.handlers:
            return self.handlers[mission_key]
        best_prefix = ""
        best_handler: MissionHandler | None = None
        for key_or_prefix, handler in self.handlers.items():
            if mission_key.startswith(f"{key_or_prefix}-") and len(key_or_prefix) > len(best_prefix):
                best_prefix = key_or_prefix
                best_handler = handler
        return best_handler

    def _select_ready_mission(
        self, context: TenantContext, *, actor_kind: str | None, role: str | None
    ) -> tuple[tuple[Mission, MissionHandler] | None, tuple[UUID, ...]]:
        """Pick the first executable mission and list ready-but-unhandled ones.

        "Ready" means APPROVED with all dependencies SUCCEEDED. Ready
        missions whose key resolves to no handler are returned separately so
        the tick report can surface them instead of looking idle.
        """
        all_missions = self.mission_service.list_missions(context, actor_kind=actor_kind, role=role)
        succeeded_ids = {m.mission_id for m in all_missions if m.status is MissionStatus.SUCCEEDED}
        candidate: tuple[Mission, MissionHandler] | None = None
        unhandled: list[UUID] = []
        for mission in all_missions:
            if mission.status is not MissionStatus.APPROVED:
                continue
            if not all(dep_id in succeeded_ids for dep_id in mission.dependencies):
                continue
            handler = self._resolve_handler(mission.mission_key)
            if handler is None:
                unhandled.append(mission.mission_id)
            elif candidate is None:
                candidate = (mission, handler)
        return candidate, tuple(unhandled)

    def _recover_expired_leases(
        self, context: TenantContext, *, actor_kind: str | None, role: str | None, now: datetime
    ) -> tuple[UUID, ...]:
        running = self.mission_service.list_missions(
            context, actor_kind=actor_kind, role=role, status=MissionStatus.RUNNING
        )
        recovered: list[UUID] = []
        for mission in running:
            if mission.lease_expires_at is None or mission.lease_expires_at > now:
                continue
            try:
                self.mission_service.recover_expired_lease(
                    context,
                    actor_kind=actor_kind,
                    role=role,
                    mission_id=mission.mission_id,
                    request_id=uuid4(),
                )
                recovered.append(mission.mission_id)
            except (ValueError, MissionConflictError):
                continue
        return tuple(recovered)

    def _reserve_budget_slot(
        self, context: TenantContext, now: datetime, execution_id: UUID
    ) -> str | None:
        """Hold one execution slot; return its key, or None if capped/unavailable.

        The reservation carries ``execution_id`` both as its ``request_id``
        (the ledger's correlation column) and inside its idempotency key, so
        refund/commit by key and claim/complete by request_id all name the
        same execution.
        """
        if self.budget_ledger is None:
            return "" if self._consume_in_memory_slot(now) else None
        key = f"mission-execution:{execution_id}"
        # No worker wall-clock override: the durable ledger uses the DB clock.
        reservation = self.budget_ledger.reserve(
            tenant_id=context.tenant_id,
            scope=MISSION_EXECUTION_SCOPE,
            idempotency_key=key,
            limit=self.budget_policy.max_executions_per_window,
            window_seconds=self.budget_policy.window_seconds,
            request_id=execution_id,
        )
        if reservation is None or reservation.status != STATUS_RESERVED:
            return None
        return key

    def _consume_in_memory_slot(self, now: datetime) -> bool:
        cutoff = now - timedelta(seconds=self.budget_policy.window_seconds)
        with self._budget_lock:
            while self._execution_timestamps and self._execution_timestamps[0] <= cutoff:
                self._execution_timestamps.popleft()
            if len(self._execution_timestamps) >= self.budget_policy.max_executions_per_window:
                return False
            self._execution_timestamps.append(now)
            return True

    def _refund_budget_slot(self, context: TenantContext, key: str) -> None:
        if self.budget_ledger is None:
            with self._budget_lock:
                if self._execution_timestamps:
                    self._execution_timestamps.pop()
            return
        try:
            self.budget_ledger.refund(
                tenant_id=context.tenant_id,
                scope=MISSION_EXECUTION_SCOPE,
                idempotency_key=key,
            )
        except BudgetLedgerUnavailable:
            # The slot stays reserved until window expiry: fail-closed,
            # never silently over-admit.
            pass

    def _commit_budget_slot(self, context: TenantContext, key: str) -> None:
        if self.budget_ledger is None:
            return
        try:
            self.budget_ledger.commit(
                tenant_id=context.tenant_id,
                scope=MISSION_EXECUTION_SCOPE,
                idempotency_key=key,
            )
        except BudgetLedgerUnavailable:
            # A reserved slot counts exactly like a committed one until
            # expiry, so a lost commit cannot over-admit executions.
            pass

    def _flush_outbox(self) -> int:
        if self.outbox_processor is None:
            return 0
        return self.outbox_processor.process_pending(limit=self.outbox_batch_limit)

    def _build_report(
        self,
        *,
        status: str,
        mission_id: UUID | None,
        recovered_ids: tuple[UUID, ...],
        exec_ctx: RunnerExecutionContext | None = None,
        checkpoint_ref: str | None = None,
        error_code: str | None = None,
        outbox_delivered: int = 0,
        outbox_error_code: str | None = None,
        unhandled_ids: tuple[UUID, ...] = (),
        execution_id: UUID | None = None,
    ) -> RunnerTickReport:
        circuit_state = self.ai_gateway.metrics().circuit_state if self.ai_gateway is not None else None
        return RunnerTickReport(
            status=status,
            mission_id=mission_id,
            recovered_mission_ids=recovered_ids,
            ai_calls_used=exec_ctx.calls_used if exec_ctx is not None else 0,
            ai_model_assisted=exec_ctx.model_assisted_count if exec_ctx is not None else 0,
            ai_rule_based=exec_ctx.rule_based_count if exec_ctx is not None else 0,
            ai_circuit_state=circuit_state,
            checkpoint_ref=checkpoint_ref,
            error_code=error_code,
            outbox_delivered=outbox_delivered,
            outbox_error_code=outbox_error_code,
            unhandled_mission_ids=tuple(unhandled_ids),
            execution_id=execution_id,
        )

    @staticmethod
    def _authorize(
        context: TenantContext | None, *, actor_kind: str | None, role: str | None, action: str
    ) -> TenantContext:
        if not isinstance(context, TenantContext):
            raise PermissionError("Tenant access denied")
        authorize_mission_action(
            context,
            actor_kind=actor_kind,
            role=role,
            resource_tenant=context.tenant_id,
            action=action,
        )
        return context


class MissionSchedulerService:
    """Tenant-isolated recurring trigger service with idempotent slot derivation."""

    def __init__(
        self,
        schedule_repository,
        mission_service: MissionEngineService,
        unit_of_work,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.schedule_repository = schedule_repository
        self.mission_service = mission_service
        self.unit_of_work = unit_of_work
        self._clock = clock or (lambda: datetime.now(UTC))

    def register_schedule(
        self,
        context: TenantContext | None,
        *,
        actor_kind: str | None,
        role: str | None,
        schedule_id: UUID,
        mission_key_prefix: str,
        title: str,
        agent_level: str,
        risk_level: MissionRiskLevel,
        interval_seconds: int,
        next_run_at: datetime,
        auto_approve_low_risk: bool = False,
        enabled: bool = True,
    ) -> MissionSchedule:
        if not isinstance(context, TenantContext):
            raise PermissionError("Tenant access denied")
        authorize_mission_action(
            context,
            actor_kind=actor_kind,
            role=role,
            resource_tenant=context.tenant_id,
            action="mission.enqueue",
        )
        candidate = MissionSchedule.create(
            schedule_id=schedule_id,
            tenant_id=context.tenant_id,
            requester_id=context.actor_id,
            mission_key_prefix=mission_key_prefix,
            title=title,
            agent_level=agent_level,
            risk_level=risk_level,
            interval_seconds=interval_seconds,
            next_run_at=next_run_at,
            auto_approve_low_risk=auto_approve_low_risk,
            enabled=enabled,
            now=self._clock(),
        )

        def operation() -> MissionSchedule:
            inserted, stored = self.schedule_repository.insert_schedule(candidate)
            if not inserted:
                if (
                    stored.mission_key_prefix != candidate.mission_key_prefix
                    or stored.agent_level != candidate.agent_level
                    or stored.risk_level != candidate.risk_level
                    or stored.interval_seconds != candidate.interval_seconds
                ):
                    raise MissionConflictError("Schedule already exists with conflicting parameters")
                return stored
            return candidate

        return self.unit_of_work.run(operation)

    def dispatch_due_schedules(
        self,
        context: TenantContext | None,
        *,
        actor_kind: str | None = "user",
        role: str | None = "writer",
        approver_context: TenantContext | None = None,
    ) -> list[Mission]:
        """Materialize deterministic missions for any due schedules of the caller's tenant."""
        if not isinstance(context, TenantContext):
            raise PermissionError("Tenant access denied")
        authorize_mission_action(
            context,
            actor_kind=actor_kind,
            role=role,
            resource_tenant=context.tenant_id,
            action="mission.enqueue",
        )
        if approver_context is not None:
            authorize_mission_action(
                approver_context,
                actor_kind="user",
                role="owner",
                resource_tenant=context.tenant_id,
                action="mission.approve",
            )

        now = self._clock()
        schedules = self.schedule_repository.list_schedules(context.tenant_id, enabled_only=True)
        enqueued: list[Mission] = []

        for schedule in schedules:
            if not schedule.is_due(now=now):
                continue
            slot_time = schedule.next_run_at
            mission_id = schedule.slot_mission_id(slot_time)
            mission_key = schedule.slot_mission_key(slot_time)
            req_id = uuid5(
                NAMESPACE_URL,
                f"baios-schedule-req:{schedule.tenant_id}:{schedule.schedule_id}:{slot_time.isoformat()}",
            )
            mission = self.mission_service.enqueue_mission(
                context,
                actor_kind=actor_kind,
                role=role,
                mission_id=mission_id,
                mission_key=mission_key,
                title=schedule.title,
                agent_level=schedule.agent_level,
                risk_level=schedule.risk_level,
                requires_approval=schedule.requires_approval,
                request_id=req_id,
            )
            if (
                not schedule.requires_approval
                and approver_context is not None
                and mission.status is MissionStatus.QUEUED
            ):
                mission = self.mission_service.approve_mission(
                    approver_context,
                    actor_kind="user",
                    role="owner",
                    mission_id=mission.mission_id,
                    request_id=uuid5(NAMESPACE_URL, f"baios-schedule-approve:{req_id}"),
                )

            updated = schedule.mark_dispatched(slot_time=slot_time, now=now)
            self.unit_of_work.run(
                lambda s=updated, exp=schedule.row_version: self.schedule_repository.update_schedule(
                    s, expected_version=exp
                )
            )
            enqueued.append(mission)

        return enqueued
