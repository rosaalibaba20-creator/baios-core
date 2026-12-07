"""Opt-in tenant-scoped PostgreSQL persistence for the Governed Mission Engine."""

from datetime import UTC
from uuid import UUID

from psycopg.errors import UniqueViolation
from psycopg.types.json import Jsonb

from domains.missions.mission import (
    Mission,
    MissionCheckpoint,
    MissionRiskLevel,
    MissionStatus,
)
from domains.missions.schedule import MissionSchedule
from infrastructure.repositories.mission_repository import MissionConflictError
from infrastructure.tenancy.postgres import PostgresTenantRepository
from shared.tenant_context import TenantContext
from shared.tenant_resource_scope import TenantResourceKey

_SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS baios_tenant_missions (
        tenant_id uuid NOT NULL CHECK (tenant_id <> '00000000-0000-0000-0000-000000000000'),
        mission_id uuid NOT NULL CHECK (mission_id <> '00000000-0000-0000-0000-000000000000'),
        mission_key text NOT NULL,
        title text NOT NULL,
        agent_level text NOT NULL CHECK (agent_level IN ('A0', 'A1', 'A2', 'A3')),
        risk_level text NOT NULL CHECK (risk_level IN ('low', 'medium', 'high', 'critical')),
        requires_approval boolean NOT NULL,
        CHECK (risk_level NOT IN ('high', 'critical') OR requires_approval = true),
        status text NOT NULL CHECK (
            status IN ('queued', 'awaiting_approval', 'approved', 'running', 'succeeded', 'failed', 'cancelled')
        ),
        requester_id uuid NOT NULL CHECK (requester_id <> '00000000-0000-0000-0000-000000000000'),
        approver_id uuid CHECK (approver_id IS NULL OR approver_id <> requester_id),
        CHECK (
            status NOT IN ('approved', 'running', 'succeeded')
            OR NOT requires_approval
            OR approver_id IS NOT NULL
        ),
        dependencies jsonb NOT NULL DEFAULT '[]'::jsonb,
        attempt_count integer NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
        max_attempts integer NOT NULL DEFAULT 3 CHECK (max_attempts BETWEEN 1 AND 100),
        lease_owner uuid,
        lease_expires_at timestamptz,
        checkpoint_ref text,
        row_version integer NOT NULL DEFAULT 1 CHECK (row_version >= 1),
        created_at timestamptz NOT NULL,
        updated_at timestamptz NOT NULL,
        PRIMARY KEY (tenant_id, mission_id),
        UNIQUE (tenant_id, mission_key)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS baios_tenant_missions_status_idx
        ON baios_tenant_missions (tenant_id, status, created_at, mission_id)
    """,
    """
    CREATE TABLE IF NOT EXISTS baios_tenant_mission_checkpoints (
        tenant_id uuid NOT NULL,
        mission_id uuid NOT NULL,
        checkpoint_seq integer NOT NULL CHECK (checkpoint_seq >= 1),
        actor_id uuid NOT NULL,
        from_status text NOT NULL,
        to_status text NOT NULL,
        note text NOT NULL,
        occurred_at timestamptz NOT NULL,
        PRIMARY KEY (tenant_id, mission_id, checkpoint_seq),
        FOREIGN KEY (tenant_id, mission_id)
            REFERENCES baios_tenant_missions (tenant_id, mission_id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS baios_tenant_mission_schedules (
        tenant_id uuid NOT NULL CHECK (tenant_id <> '00000000-0000-0000-0000-000000000000'),
        schedule_id uuid NOT NULL CHECK (schedule_id <> '00000000-0000-0000-0000-000000000000'),
        requester_id uuid NOT NULL CHECK (requester_id <> '00000000-0000-0000-0000-000000000000'),
        mission_key_prefix text NOT NULL,
        title text NOT NULL,
        agent_level text NOT NULL CHECK (agent_level IN ('A0', 'A1', 'A2', 'A3')),
        risk_level text NOT NULL CHECK (risk_level IN ('low', 'medium', 'high', 'critical')),
        interval_seconds integer NOT NULL CHECK (interval_seconds BETWEEN 60 AND 86400),
        next_run_at timestamptz NOT NULL,
        auto_approve_low_risk boolean NOT NULL DEFAULT false,
        CHECK (NOT auto_approve_low_risk OR (risk_level = 'low' AND agent_level <> 'A3')),
        enabled boolean NOT NULL DEFAULT true,
        last_dispatched_at timestamptz,
        row_version integer NOT NULL DEFAULT 1 CHECK (row_version >= 1),
        created_at timestamptz NOT NULL,
        updated_at timestamptz NOT NULL,
        PRIMARY KEY (tenant_id, schedule_id)
    )
    """,
    """
    DO $$
    BEGIN
        IF to_regclass('baios_tenant_outbox') IS NOT NULL THEN
            ALTER TABLE baios_tenant_outbox
                ADD COLUMN IF NOT EXISTS request_id uuid,
                ADD COLUMN IF NOT EXISTS payload jsonb NOT NULL DEFAULT '{}'::jsonb,
                ADD COLUMN IF NOT EXISTS created_at timestamptz;
        END IF;
    END $$;
    """,
)


def create_tenant_mission_schema(session) -> None:
    """Create opt-in Mission Engine tables without modifying baios_schema_migrations (1..9)."""
    if not session.is_active():
        raise RuntimeError("Tenant mission schema changes require an active transaction")
    with session.cursor() as cursor:
        for statement in _SCHEMA:
            cursor.execute(statement)


def _mission_from_row(row: dict) -> Mission:
    return Mission(
        tenant_id=row["tenant_id"],
        mission_id=row["mission_id"],
        mission_key=row["mission_key"],
        title=row["title"],
        agent_level=row["agent_level"],
        risk_level=MissionRiskLevel(row["risk_level"]),
        requires_approval=row["requires_approval"],
        status=MissionStatus(row["status"]),
        requester_id=row["requester_id"],
        approver_id=row["approver_id"],
        dependencies=tuple(UUID(dep) for dep in row["dependencies"]),
        attempt_count=row["attempt_count"],
        max_attempts=row["max_attempts"],
        lease_owner=row["lease_owner"],
        lease_expires_at=(
            row["lease_expires_at"].astimezone(UTC)
            if row["lease_expires_at"] is not None
            else None
        ),
        checkpoint_ref=row["checkpoint_ref"],
        row_version=row["row_version"],
        created_at=row["created_at"].astimezone(UTC),
        updated_at=row["updated_at"].astimezone(UTC),
    )


def _checkpoint_from_row(row: dict) -> MissionCheckpoint:
    return MissionCheckpoint(
        tenant_id=row["tenant_id"],
        mission_id=row["mission_id"],
        checkpoint_seq=row["checkpoint_seq"],
        actor_id=row["actor_id"],
        from_status=MissionStatus(row["from_status"]),
        to_status=MissionStatus(row["to_status"]),
        note=row["note"],
        occurred_at=row["occurred_at"].astimezone(UTC),
    )


class PostgresTenantMissionRepository:
    def __init__(self, session, context: TenantContext):
        if not isinstance(context, TenantContext):
            raise PermissionError("Tenant access denied")
        self.session = session
        self.context = context
        self.tenant_id = context.tenant_id

    def insert_mission(self, mission: Mission) -> tuple[bool, Mission]:
        self.context.require_tenant(mission.tenant_id)
        if not self.session.is_active():
            raise RuntimeError("Mission persistence requires an active transaction")
        with self.session.cursor() as cursor:
            try:
                cursor.execute(
                    """
                    INSERT INTO baios_tenant_missions (
                        tenant_id, mission_id, mission_key, title, agent_level,
                        risk_level, requires_approval, status, requester_id, approver_id,
                        dependencies, attempt_count, max_attempts, lease_owner,
                        lease_expires_at, checkpoint_ref, row_version, created_at, updated_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (tenant_id, mission_id) DO NOTHING
                    """,
                    (
                        self.tenant_id,
                        mission.mission_id,
                        mission.mission_key,
                        mission.title,
                        mission.agent_level,
                        mission.risk_level.value,
                        mission.requires_approval,
                        mission.status.value,
                        mission.requester_id,
                        mission.approver_id,
                        Jsonb([str(dep) for dep in mission.dependencies]),
                        mission.attempt_count,
                        mission.max_attempts,
                        mission.lease_owner,
                        mission.lease_expires_at,
                        mission.checkpoint_ref,
                        mission.row_version,
                        mission.created_at,
                        mission.updated_at,
                    ),
                )
            except UniqueViolation as error:
                raise MissionConflictError("Mission key already exists for tenant") from error
            if cursor.rowcount:
                return True, mission
        stored = self.get_mission(self.tenant_id, mission.mission_id)
        assert stored is not None
        return False, stored

    def get_mission(
        self, tenant_id: UUID, mission_id: UUID, *, for_update: bool = False
    ) -> Mission | None:
        self.context.require_tenant(tenant_id)
        if for_update and not self.session.is_active():
            raise RuntimeError("FOR UPDATE mission read requires an active transaction")
        clause = "FOR UPDATE" if for_update else ""
        with self.session.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT tenant_id, mission_id, mission_key, title, agent_level,
                       risk_level, requires_approval, status, requester_id, approver_id,
                       dependencies, attempt_count, max_attempts, lease_owner,
                       lease_expires_at, checkpoint_ref, row_version, created_at, updated_at
                FROM baios_tenant_missions
                WHERE tenant_id = %s AND mission_id = %s
                {clause}
                """,
                (self.tenant_id, mission_id),
            )
            row = cursor.fetchone()
        return _mission_from_row(row) if row is not None else None

    def list_missions(
        self, tenant_id: UUID, *, status: MissionStatus | None = None
    ) -> list[Mission]:
        self.context.require_tenant(tenant_id)
        with self.session.cursor() as cursor:
            if status is None:
                cursor.execute(
                    """
                    SELECT tenant_id, mission_id, mission_key, title, agent_level,
                           risk_level, requires_approval, status, requester_id, approver_id,
                           dependencies, attempt_count, max_attempts, lease_owner,
                           lease_expires_at, checkpoint_ref, row_version, created_at, updated_at
                    FROM baios_tenant_missions
                    WHERE tenant_id = %s
                    ORDER BY created_at, mission_id
                    """,
                    (self.tenant_id,),
                )
            else:
                cursor.execute(
                    """
                    SELECT tenant_id, mission_id, mission_key, title, agent_level,
                           risk_level, requires_approval, status, requester_id, approver_id,
                           dependencies, attempt_count, max_attempts, lease_owner,
                           lease_expires_at, checkpoint_ref, row_version, created_at, updated_at
                    FROM baios_tenant_missions
                    WHERE tenant_id = %s AND status = %s
                    ORDER BY created_at, mission_id
                    """,
                    (self.tenant_id, status.value),
                )
            return [_mission_from_row(row) for row in cursor.fetchall()]

    def has_running_mission(
        self, tenant_id: UUID, *, exclude_mission_id: UUID | None = None
    ) -> bool:
        self.context.require_tenant(tenant_id)
        with self.session.cursor() as cursor:
            if exclude_mission_id is None:
                cursor.execute(
                    """
                    SELECT 1 FROM baios_tenant_missions
                    WHERE tenant_id = %s AND status = 'running'
                    LIMIT 1
                    """,
                    (self.tenant_id,),
                )
            else:
                cursor.execute(
                    """
                    SELECT 1 FROM baios_tenant_missions
                    WHERE tenant_id = %s AND status = 'running' AND mission_id <> %s
                    LIMIT 1
                    """,
                    (self.tenant_id, exclude_mission_id),
                )
            return cursor.fetchone() is not None

    def lock_tenant_queue(self, tenant_id: UUID) -> None:
        self.context.require_tenant(tenant_id)
        if not self.session.is_active():
            raise RuntimeError("Tenant queue lock requires an active transaction")
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT pg_advisory_xact_lock(
                    hashtextextended('baios.missions.claim:' || %s, 0)
                )
                """,
                (str(self.tenant_id),),
            )

    def update_mission(
        self,
        mission: Mission,
        *,
        expected_version: int,
        single_running_guard: bool = False,
    ) -> Mission:
        self.context.require_tenant(mission.tenant_id)
        if not self.session.is_active():
            raise RuntimeError("Mission update requires an active transaction")
        guard_sql = (
            """
            AND NOT EXISTS (
                SELECT 1 FROM baios_tenant_missions AS other
                WHERE other.tenant_id = %s AND other.status = 'running' AND other.mission_id <> %s
            )
            """
            if single_running_guard
            else ""
        )
        params: list[object] = [
            mission.status.value,
            mission.approver_id,
            mission.attempt_count,
            mission.lease_owner,
            mission.lease_expires_at,
            mission.checkpoint_ref,
            mission.row_version,
            mission.updated_at,
            self.tenant_id,
            mission.mission_id,
            expected_version,
        ]
        if single_running_guard:
            params.extend((self.tenant_id, mission.mission_id))
        with self.session.cursor() as cursor:
            cursor.execute(
                f"""
                UPDATE baios_tenant_missions
                SET status = %s,
                    approver_id = %s,
                    attempt_count = %s,
                    lease_owner = %s,
                    lease_expires_at = %s,
                    checkpoint_ref = %s,
                    row_version = %s,
                    updated_at = %s
                WHERE tenant_id = %s AND mission_id = %s AND row_version = %s
                {guard_sql}
                """,
                tuple(params),
            )
            if cursor.rowcount != 1:
                raise MissionConflictError("Concurrent mission state update detected")
        return mission

    def append_checkpoint(self, checkpoint: MissionCheckpoint) -> MissionCheckpoint:
        self.context.require_tenant(checkpoint.tenant_id)
        if not self.session.is_active():
            raise RuntimeError("Checkpoint write requires an active transaction")
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO baios_tenant_mission_checkpoints (
                    tenant_id, mission_id, checkpoint_seq, actor_id,
                    from_status, to_status, note, occurred_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    self.tenant_id,
                    checkpoint.mission_id,
                    checkpoint.checkpoint_seq,
                    checkpoint.actor_id,
                    checkpoint.from_status.value,
                    checkpoint.to_status.value,
                    checkpoint.note,
                    checkpoint.occurred_at,
                ),
            )
        return checkpoint

    def list_checkpoints(self, tenant_id: UUID, mission_id: UUID) -> list[MissionCheckpoint]:
        self.context.require_tenant(tenant_id)
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT tenant_id, mission_id, checkpoint_seq, actor_id,
                       from_status, to_status, note, occurred_at
                FROM baios_tenant_mission_checkpoints
                WHERE tenant_id = %s AND mission_id = %s
                ORDER BY checkpoint_seq
                """,
                (self.tenant_id, mission_id),
            )
            return [_checkpoint_from_row(row) for row in cursor.fetchall()]


class TenantMissionOutbox:
    """Tenant-scoped Outbox adapter writing Mission events to baios_tenant_outbox."""

    def __init__(self, scope: PostgresTenantRepository, tenant_id: UUID) -> None:
        self.scope = scope
        self.tenant_id = tenant_id

    def save(self, message) -> None:
        key = TenantResourceKey(self.tenant_id, UUID(message.payload["mission_id"]))
        if self.scope.get_resource(key) is None:
            self.scope.insert_resource(key, {"kind": "mission"})
        self.scope.add_event_envelope(
            key,
            UUID(message.message_id),
            message.event_type,
            message.request_id,
            message.payload,
            message.created_at,
        )


def _schedule_from_row(row: dict) -> MissionSchedule:
    return MissionSchedule(
        schedule_id=row["schedule_id"],
        tenant_id=row["tenant_id"],
        requester_id=row["requester_id"],
        mission_key_prefix=row["mission_key_prefix"],
        title=row["title"],
        agent_level=row["agent_level"],
        risk_level=MissionRiskLevel(row["risk_level"]),
        interval_seconds=row["interval_seconds"],
        next_run_at=row["next_run_at"].astimezone(UTC),
        auto_approve_low_risk=row["auto_approve_low_risk"],
        enabled=row["enabled"],
        last_dispatched_at=(
            row["last_dispatched_at"].astimezone(UTC)
            if row["last_dispatched_at"] is not None
            else None
        ),
        row_version=row["row_version"],
        created_at=row["created_at"].astimezone(UTC),
        updated_at=row["updated_at"].astimezone(UTC),
    )


class PostgresTenantMissionScheduleRepository:
    """Tenant-isolated PostgreSQL persistence for recurring Mission schedules."""

    def __init__(self, session, context: TenantContext):
        if not isinstance(context, TenantContext):
            raise PermissionError("Tenant access denied")
        self.session = session
        self.context = context
        self.tenant_id = context.tenant_id

    def insert_schedule(self, schedule: MissionSchedule) -> tuple[bool, MissionSchedule]:
        self.context.require_tenant(schedule.tenant_id)
        if not self.session.is_active():
            raise RuntimeError("Schedule persistence requires an active transaction")
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO baios_tenant_mission_schedules (
                    tenant_id, schedule_id, requester_id, mission_key_prefix, title,
                    agent_level, risk_level, interval_seconds, next_run_at,
                    auto_approve_low_risk, enabled, last_dispatched_at,
                    row_version, created_at, updated_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (tenant_id, schedule_id) DO NOTHING
                """,
                (
                    self.tenant_id,
                    schedule.schedule_id,
                    schedule.requester_id,
                    schedule.mission_key_prefix,
                    schedule.title,
                    schedule.agent_level,
                    schedule.risk_level.value,
                    schedule.interval_seconds,
                    schedule.next_run_at,
                    schedule.auto_approve_low_risk,
                    schedule.enabled,
                    schedule.last_dispatched_at,
                    schedule.row_version,
                    schedule.created_at,
                    schedule.updated_at,
                ),
            )
            if cursor.rowcount:
                return True, schedule
        stored = self.get_schedule(self.tenant_id, schedule.schedule_id)
        assert stored is not None
        return False, stored

    def get_schedule(self, tenant_id: UUID, schedule_id: UUID) -> MissionSchedule | None:
        self.context.require_tenant(tenant_id)
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT tenant_id, schedule_id, requester_id, mission_key_prefix, title,
                       agent_level, risk_level, interval_seconds, next_run_at,
                       auto_approve_low_risk, enabled, last_dispatched_at,
                       row_version, created_at, updated_at
                FROM baios_tenant_mission_schedules
                WHERE tenant_id = %s AND schedule_id = %s
                """,
                (self.tenant_id, schedule_id),
            )
            row = cursor.fetchone()
        return _schedule_from_row(row) if row is not None else None

    def list_schedules(
        self, tenant_id: UUID, *, enabled_only: bool = False
    ) -> list[MissionSchedule]:
        self.context.require_tenant(tenant_id)
        where_enabled = "AND enabled = true" if enabled_only else ""
        with self.session.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT tenant_id, schedule_id, requester_id, mission_key_prefix, title,
                       agent_level, risk_level, interval_seconds, next_run_at,
                       auto_approve_low_risk, enabled, last_dispatched_at,
                       row_version, created_at, updated_at
                FROM baios_tenant_mission_schedules
                WHERE tenant_id = %s {where_enabled}
                ORDER BY created_at, schedule_id
                """,
                (self.tenant_id,),
            )
            return [_schedule_from_row(row) for row in cursor.fetchall()]

    def update_schedule(
        self, schedule: MissionSchedule, *, expected_version: int
    ) -> MissionSchedule:
        self.context.require_tenant(schedule.tenant_id)
        if not self.session.is_active():
            raise RuntimeError("Schedule update requires an active transaction")
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                UPDATE baios_tenant_mission_schedules
                SET next_run_at = %s,
                    last_dispatched_at = %s,
                    enabled = %s,
                    row_version = %s,
                    updated_at = %s
                WHERE tenant_id = %s AND schedule_id = %s AND row_version = %s
                """,
                (
                    schedule.next_run_at,
                    schedule.last_dispatched_at,
                    schedule.enabled,
                    schedule.row_version,
                    schedule.updated_at,
                    self.tenant_id,
                    schedule.schedule_id,
                    expected_version,
                ),
            )
            if cursor.rowcount != 1:
                raise MissionConflictError("Concurrent mission schedule update detected")
        return schedule
