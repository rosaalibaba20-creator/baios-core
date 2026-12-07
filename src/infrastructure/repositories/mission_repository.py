"""In-memory mission repository backed by InMemoryStore with optimistic concurrency."""

from uuid import UUID

from domains.missions.mission import Mission, MissionCheckpoint, MissionStatus
from domains.missions.schedule import MissionSchedule
from infrastructure.database.memory_store import InMemoryStore


class MissionConflictError(ValueError):
    """Raised on conflicting mission IDs, keys, dependencies, or concurrent updates."""


class InMemoryMissionRepository:
    def __init__(self, store: InMemoryStore | None = None):
        self.store = store if store is not None else InMemoryStore()

    def insert_mission(self, mission: Mission) -> tuple[bool, Mission]:
        with self.store.table("missions") as missions:
            existing = missions.get((mission.tenant_id, mission.mission_id))
            if existing is not None:
                return False, existing
            for stored in missions.values():
                if stored.tenant_id == mission.tenant_id and stored.mission_key == mission.mission_key:
                    raise MissionConflictError("Mission key already exists for tenant")
            missions[(mission.tenant_id, mission.mission_id)] = mission
            return True, mission

    def get_mission(
        self, tenant_id: UUID, mission_id: UUID, *, for_update: bool = False
    ) -> Mission | None:
        del for_update
        with self.store.table("missions") as missions:
            return missions.get((tenant_id, mission_id))

    def list_missions(
        self, tenant_id: UUID, *, status: MissionStatus | None = None
    ) -> list[Mission]:
        with self.store.table("missions") as missions:
            items = [
                mission
                for mission in missions.values()
                if mission.tenant_id == tenant_id
                and (status is None or mission.status is status)
            ]
        return sorted(items, key=lambda m: (m.created_at, str(m.mission_id)))

    def has_running_mission(
        self, tenant_id: UUID, *, exclude_mission_id: UUID | None = None
    ) -> bool:
        with self.store.table("missions") as missions:
            return any(
                mission.tenant_id == tenant_id
                and mission.status is MissionStatus.RUNNING
                and mission.mission_id != exclude_mission_id
                for mission in missions.values()
            )

    def lock_tenant_queue(self, tenant_id: UUID) -> None:
        del tenant_id

    def update_mission(
        self,
        mission: Mission,
        *,
        expected_version: int,
        single_running_guard: bool = False,
    ) -> Mission:
        with self.store.table("missions") as missions:
            key = (mission.tenant_id, mission.mission_id)
            current = missions.get(key)
            if current is None or current.row_version != expected_version:
                raise MissionConflictError("Concurrent mission state update detected")
            if single_running_guard and any(
                other.tenant_id == mission.tenant_id
                and other.status is MissionStatus.RUNNING
                and other.mission_id != mission.mission_id
                for other in missions.values()
            ):
                raise MissionConflictError("Another mission is already running for this tenant")
            missions[key] = mission
            return mission

    def append_checkpoint(self, checkpoint: MissionCheckpoint) -> MissionCheckpoint:
        with self.store.table("mission_checkpoints") as checkpoints:
            key = (checkpoint.tenant_id, checkpoint.mission_id)
            checkpoints[key] = (*checkpoints.get(key, ()), checkpoint)
            return checkpoint

    def list_checkpoints(self, tenant_id: UUID, mission_id: UUID) -> list[MissionCheckpoint]:
        with self.store.table("mission_checkpoints") as checkpoints:
            return list(checkpoints.get((tenant_id, mission_id), ()))


class InMemoryMissionScheduleRepository:
    def __init__(self, store: InMemoryStore | None = None):
        self.store = store if store is not None else InMemoryStore()

    def insert_schedule(self, schedule: MissionSchedule) -> tuple[bool, MissionSchedule]:
        with self.store.table("mission_schedules") as schedules:
            key = (schedule.tenant_id, schedule.schedule_id)
            existing = schedules.get(key)
            if existing is not None:
                return False, existing
            schedules[key] = schedule
            return True, schedule

    def get_schedule(self, tenant_id: UUID, schedule_id: UUID) -> MissionSchedule | None:
        with self.store.table("mission_schedules") as schedules:
            return schedules.get((tenant_id, schedule_id))

    def list_schedules(
        self, tenant_id: UUID, *, enabled_only: bool = False
    ) -> list[MissionSchedule]:
        with self.store.table("mission_schedules") as schedules:
            items = [
                schedule
                for schedule in schedules.values()
                if schedule.tenant_id == tenant_id and (not enabled_only or schedule.enabled)
            ]
        return sorted(items, key=lambda s: (s.created_at, str(s.schedule_id)))

    def update_schedule(
        self, schedule: MissionSchedule, *, expected_version: int
    ) -> MissionSchedule:
        with self.store.table("mission_schedules") as schedules:
            key = (schedule.tenant_id, schedule.schedule_id)
            current = schedules.get(key)
            if current is None or current.row_version != expected_version:
                raise MissionConflictError("Concurrent mission schedule update detected")
            schedules[key] = schedule
            return schedule
