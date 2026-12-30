"""Application orchestration for the tenant-scoped, approval-gated Mission Engine."""

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID, uuid4

from domains.missions.events import (
    MissionApprovalRequested,
    MissionApproved,
    MissionCancelled,
    MissionCompleted,
    MissionEnqueued,
    MissionStarted,
)
from domains.missions.mission import (
    Mission,
    MissionCheckpoint,
    MissionRiskLevel,
    MissionStatus,
    require_nonzero_uuid,
    validate_safe_text,
)
from domains.missions.policy import authorize_mission_action
from infrastructure.outbox.outbox_message import OutboxMessage
from infrastructure.repositories.mission_repository import MissionConflictError
from shared.events.domain_event import DomainEvent
from shared.tenant_context import TenantContext


class MissionNotFoundError(LookupError):
    """Raised when a mission does not exist within the caller's tenant scope."""


class MissionDependencyError(ValueError):
    """Raised when one or more mission dependencies are missing or incomplete."""


class MissionEngineService:
    """Coordinate Mission lifecycle, single-active-mission guard, checkpoints, and Outbox."""

    def __init__(
        self,
        repository,
        unit_of_work,
        outbox_repository,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.repository = repository
        self.unit_of_work = unit_of_work
        self.outbox_repository = outbox_repository
        self._clock = clock or (lambda: datetime.now(UTC))

    def enqueue_mission(
        self,
        context: TenantContext | None,
        *,
        actor_kind: str | None,
        role: str | None,
        mission_id: UUID,
        mission_key: str,
        title: str,
        agent_level: str,
        risk_level: MissionRiskLevel,
        requires_approval: bool,
        dependencies: tuple[UUID, ...] = (),
        max_attempts: int = 3,
        request_id: UUID,
    ) -> Mission:
        context = self._authorize(
            context, actor_kind=actor_kind, role=role, action="mission.enqueue"
        )
        require_nonzero_uuid(request_id, field_name="request_id")
        now = self._clock()
        candidate = Mission.create(
            tenant_id=context.tenant_id,
            mission_id=mission_id,
            mission_key=mission_key,
            title=title,
            agent_level=agent_level,
            risk_level=risk_level,
            requires_approval=requires_approval,
            requester_id=context.actor_id,
            dependencies=dependencies,
            max_attempts=max_attempts,
            now=now,
        )

        def operation() -> Mission:
            for dep_id in candidate.dependencies:
                if self.repository.get_mission(context.tenant_id, dep_id) is None:
                    raise MissionDependencyError("Mission dependency not found in tenant scope")
            inserted, stored = self.repository.insert_mission(candidate)
            if not inserted:
                if stored.spec_signature() != candidate.spec_signature():
                    raise MissionConflictError("Mission already exists with conflicting details")
                return stored
            self.repository.append_checkpoint(
                MissionCheckpoint(
                    tenant_id=context.tenant_id,
                    mission_id=candidate.mission_id,
                    checkpoint_seq=1,
                    actor_id=context.actor_id,
                    from_status=MissionStatus.QUEUED,
                    to_status=MissionStatus.QUEUED,
                    note="Mission enqueued",
                    occurred_at=now,
                )
            )
            event = MissionEnqueued(
                context.tenant_id,
                candidate.mission_id,
                candidate.mission_key,
                candidate.agent_level,
                candidate.risk_level.value,
                event_id=str(uuid4()),
                occurred_at=now,
                correlation_id=request_id,
            )
            self.outbox_repository.save(OutboxMessage.from_event(event, request_id=request_id))
            return candidate

        return self.unit_of_work.run(operation)

    def submit_for_approval(
        self,
        context: TenantContext | None,
        *,
        actor_kind: str | None,
        role: str | None,
        mission_id: UUID,
        request_id: UUID,
    ) -> Mission:
        return self._transition_mission(
            context,
            actor_kind=actor_kind,
            role=role,
            mission_id=mission_id,
            action="mission.submit_approval",
            request_id=request_id,
            note="Submitted for independent approval",
            mutator=lambda current, actor_id, now: current.submit_for_approval(
                actor_id=actor_id, now=now
            ),
            event_factory=lambda updated, now, _actor_id: MissionApprovalRequested(
                updated.tenant_id,
                updated.mission_id,
                updated.requester_id,
                event_id=str(uuid4()),
                occurred_at=now,
                correlation_id=request_id,
            ),
        )

    def approve_mission(
        self,
        context: TenantContext | None,
        *,
        actor_kind: str | None,
        role: str | None,
        mission_id: UUID,
        request_id: UUID,
    ) -> Mission:
        return self._transition_mission(
            context,
            actor_kind=actor_kind,
            role=role,
            mission_id=mission_id,
            action="mission.approve",
            request_id=request_id,
            note="Mission approved",
            mutator=lambda current, actor_id, now: current.approve(
                approver_id=actor_id, now=now
            ),
            event_factory=lambda updated, now, _actor_id: MissionApproved(
                updated.tenant_id,
                updated.mission_id,
                updated.approver_id,
                event_id=str(uuid4()),
                occurred_at=now,
                correlation_id=request_id,
            ),
        )

    def claim_mission(
        self,
        context: TenantContext | None,
        *,
        actor_kind: str | None,
        role: str | None,
        mission_id: UUID,
        lease_seconds: int = 300,
        enforce_single_running: bool = True,
        request_id: UUID,
    ) -> Mission:
        def mutator(current: Mission, actor_id: UUID, now: datetime) -> Mission:
            for dep_id in current.dependencies:
                dep = self.repository.get_mission(current.tenant_id, dep_id)
                if dep is None or dep.status is not MissionStatus.SUCCEEDED:
                    raise MissionDependencyError("Mission dependencies are not yet succeeded")
            if enforce_single_running and self.repository.has_running_mission(
                current.tenant_id, exclude_mission_id=current.mission_id
            ):
                raise MissionConflictError("Another mission is already running for this tenant")
            return current.claim(worker_id=actor_id, lease_seconds=lease_seconds, now=now)

        return self._transition_mission(
            context,
            actor_kind=actor_kind,
            role=role,
            mission_id=mission_id,
            action="mission.execute",
            request_id=request_id,
            note="Mission lease claimed",
            mutator=mutator,
            single_running_guard=enforce_single_running,
            event_factory=lambda updated, now, actor_id: MissionStarted(
                updated.tenant_id,
                updated.mission_id,
                updated.lease_owner or actor_id,
                updated.attempt_count,
                event_id=str(uuid4()),
                occurred_at=now,
                correlation_id=request_id,
            ),
        )

    def complete_mission(
        self,
        context: TenantContext | None,
        *,
        actor_kind: str | None,
        role: str | None,
        mission_id: UUID,
        checkpoint_ref: str,
        request_id: UUID,
    ) -> Mission:
        return self._transition_mission(
            context,
            actor_kind=actor_kind,
            role=role,
            mission_id=mission_id,
            action="mission.complete",
            request_id=request_id,
            note=f"Completed at checkpoint {validate_safe_text(checkpoint_ref, field_name='checkpoint_ref', max_length=160)}",
            mutator=lambda current, actor_id, now: current.complete(
                worker_id=actor_id, checkpoint_ref=checkpoint_ref, now=now
            ),
            event_factory=lambda updated, now, _actor_id: MissionCompleted(
                updated.tenant_id,
                updated.mission_id,
                updated.status.value,
                updated.checkpoint_ref,
                event_id=str(uuid4()),
                occurred_at=now,
                correlation_id=request_id,
            ),
        )

    def fail_or_requeue_mission(
        self,
        context: TenantContext | None,
        *,
        actor_kind: str | None,
        role: str | None,
        mission_id: UUID,
        reason: str,
        allow_requeue: bool = True,
        request_id: UUID,
    ) -> Mission:
        safe_reason = validate_safe_text(reason, field_name="reason", max_length=200)
        return self._transition_mission(
            context,
            actor_kind=actor_kind,
            role=role,
            mission_id=mission_id,
            action="mission.fail",
            request_id=request_id,
            note=safe_reason,
            mutator=lambda current, actor_id, now: current.fail_or_requeue(
                actor_id=actor_id, reason=safe_reason, allow_requeue=allow_requeue, now=now
            ),
            event_factory=lambda updated, now, _actor_id: MissionCompleted(
                updated.tenant_id,
                updated.mission_id,
                updated.status.value,
                updated.checkpoint_ref,
                event_id=str(uuid4()),
                occurred_at=now,
                correlation_id=request_id,
            ),
        )

    def recover_expired_lease(
        self,
        context: TenantContext | None,
        *,
        actor_kind: str | None,
        role: str | None,
        mission_id: UUID,
        request_id: UUID,
    ) -> Mission:
        return self._transition_mission(
            context,
            actor_kind=actor_kind,
            role=role,
            mission_id=mission_id,
            action="mission.recover",
            request_id=request_id,
            note="Recovered expired mission lease",
            mutator=lambda current, _actor_id, now: current.recover_stale_lease(now=now),
            event_factory=lambda updated, now, _actor_id: MissionCompleted(
                updated.tenant_id,
                updated.mission_id,
                updated.status.value,
                updated.checkpoint_ref,
                event_id=str(uuid4()),
                occurred_at=now,
                correlation_id=request_id,
            ),
        )

    def cancel_mission(
        self,
        context: TenantContext | None,
        *,
        actor_kind: str | None,
        role: str | None,
        mission_id: UUID,
        request_id: UUID,
    ) -> Mission:
        return self._transition_mission(
            context,
            actor_kind=actor_kind,
            role=role,
            mission_id=mission_id,
            action="mission.cancel",
            request_id=request_id,
            note="Mission cancelled",
            mutator=lambda current, _actor_id, now: current.cancel(now=now),
            event_factory=lambda updated, now, actor_id: MissionCancelled(
                updated.tenant_id,
                updated.mission_id,
                actor_id,
                event_id=str(uuid4()),
                occurred_at=now,
                correlation_id=request_id,
            ),
        )

    def get_mission(
        self,
        context: TenantContext | None,
        *,
        actor_kind: str | None,
        role: str | None,
        mission_id: UUID,
    ) -> Mission | None:
        context = self._authorize(context, actor_kind=actor_kind, role=role, action="mission.read")
        return self.repository.get_mission(context.tenant_id, mission_id)

    def list_missions(
        self,
        context: TenantContext | None,
        *,
        actor_kind: str | None,
        role: str | None,
        status: MissionStatus | None = None,
    ) -> list[Mission]:
        context = self._authorize(context, actor_kind=actor_kind, role=role, action="mission.read")
        return self.repository.list_missions(context.tenant_id, status=status)

    def list_checkpoints(
        self,
        context: TenantContext | None,
        *,
        actor_kind: str | None,
        role: str | None,
        mission_id: UUID,
    ) -> list[MissionCheckpoint]:
        context = self._authorize(context, actor_kind=actor_kind, role=role, action="mission.read")
        return self.repository.list_checkpoints(context.tenant_id, mission_id)

    @staticmethod
    def _authorize(
        context: TenantContext | None,
        *,
        actor_kind: str | None,
        role: str | None,
        action: str,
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

    def _transition_mission(
        self,
        context: TenantContext | None,
        *,
        actor_kind: str | None,
        role: str | None,
        mission_id: UUID,
        action: str,
        request_id: UUID,
        note: str,
        mutator: Callable[[Mission, UUID, datetime], Mission],
        event_factory: Callable[[Mission, datetime, UUID], DomainEvent],
        single_running_guard: bool = False,
    ) -> Mission:
        context = self._authorize(context, actor_kind=actor_kind, role=role, action=action)
        require_nonzero_uuid(mission_id, field_name="mission_id")
        require_nonzero_uuid(request_id, field_name="request_id")

        def operation() -> Mission:
            current = self.repository.get_mission(context.tenant_id, mission_id, for_update=True)
            if current is None:
                raise MissionNotFoundError("Mission not found")
            if single_running_guard:
                self.repository.lock_tenant_queue(current.tenant_id)
            # Lock waits must not extend an expired lease or shorten a fresh one.
            now = self._clock()
            updated = mutator(current, context.actor_id, now)
            self.repository.update_mission(
                updated,
                expected_version=current.row_version,
                single_running_guard=single_running_guard,
            )
            self.repository.append_checkpoint(
                MissionCheckpoint(
                    tenant_id=context.tenant_id,
                    mission_id=updated.mission_id,
                    checkpoint_seq=updated.row_version,
                    actor_id=context.actor_id,
                    from_status=current.status,
                    to_status=updated.status,
                    note=note,
                    occurred_at=now,
                )
            )
            event = event_factory(updated, now, context.actor_id)
            self.outbox_repository.save(OutboxMessage.from_event(event, request_id=request_id))
            return updated

        return self.unit_of_work.run(operation)
