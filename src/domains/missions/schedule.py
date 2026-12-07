"""Pure domain models for governed Mission scheduling and execution budget bounds."""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from uuid import NAMESPACE_URL, UUID, uuid5

from domains.missions.mission import (
    MissionRiskLevel,
    require_nonzero_uuid,
    require_utc_datetime,
    validate_agent_level,
    validate_mission_key,
    validate_safe_text,
)


@dataclass(frozen=True)
class MissionExecutionBudget:
    """Fail-closed rate and AI call budget bounds for the Mission Runner."""

    max_executions_per_window: int = 10
    window_seconds: int = 3600
    max_ai_calls_per_mission: int = 4
    lease_seconds: int = 300
    require_live_model_disabled_dry_run: bool = True

    def __post_init__(self) -> None:
        if type(self.max_executions_per_window) is not int or not (
            1 <= self.max_executions_per_window <= 1000
        ):
            raise ValueError("max_executions_per_window must be between 1 and 1000")
        if type(self.window_seconds) is not int or not (1 <= self.window_seconds <= 86400):
            raise ValueError("window_seconds must be between 1 and 86400")
        if type(self.max_ai_calls_per_mission) is not int or not (
            0 <= self.max_ai_calls_per_mission <= 100
        ):
            raise ValueError("max_ai_calls_per_mission must be between 0 and 100")
        if type(self.lease_seconds) is not int or not (10 <= self.lease_seconds <= 86400):
            raise ValueError("lease_seconds must be between 10 and 86400")
        if type(self.require_live_model_disabled_dry_run) is not bool:
            raise TypeError("require_live_model_disabled_dry_run must be a bool")


@dataclass(frozen=True)
class MissionSchedule:
    """Tenant-scoped recurring trigger specification with idempotent slot derivation."""

    schedule_id: UUID
    tenant_id: UUID
    requester_id: UUID
    mission_key_prefix: str
    title: str
    agent_level: str
    risk_level: MissionRiskLevel
    interval_seconds: int
    next_run_at: datetime
    auto_approve_low_risk: bool
    enabled: bool
    last_dispatched_at: datetime | None
    row_version: int
    created_at: datetime
    updated_at: datetime

    @classmethod
    def create(
        cls,
        *,
        schedule_id: UUID,
        tenant_id: UUID,
        requester_id: UUID,
        mission_key_prefix: str,
        title: str,
        agent_level: str,
        risk_level: MissionRiskLevel,
        interval_seconds: int,
        next_run_at: datetime,
        auto_approve_low_risk: bool = False,
        enabled: bool = True,
        now: datetime,
    ) -> "MissionSchedule":
        require_nonzero_uuid(schedule_id, field_name="schedule_id")
        require_nonzero_uuid(tenant_id, field_name="tenant_id")
        require_nonzero_uuid(requester_id, field_name="requester_id")
        if not isinstance(risk_level, MissionRiskLevel):
            raise ValueError("Invalid risk_level")
        if type(auto_approve_low_risk) is not bool:
            raise TypeError("auto_approve_low_risk must be a bool")
        if type(enabled) is not bool:
            raise TypeError("enabled must be a bool")
        if type(interval_seconds) is not int or not (60 <= interval_seconds <= 86400):
            raise ValueError("interval_seconds must be between 60 and 86400")

        normalized_prefix = validate_mission_key(mission_key_prefix)
        if len(normalized_prefix) > 40:
            raise ValueError("mission_key_prefix must be at most 40 characters")
        normalized_level = validate_agent_level(agent_level)
        if auto_approve_low_risk and (
            risk_level is not MissionRiskLevel.LOW or normalized_level == "A3"
        ):
            raise ValueError(
                "auto_approve_low_risk is only permitted for low-risk A0-A2 schedules"
            )

        utc_now = require_utc_datetime(now)
        utc_next = require_utc_datetime(next_run_at, field_name="next_run_at")
        return cls(
            schedule_id=schedule_id,
            tenant_id=tenant_id,
            requester_id=requester_id,
            mission_key_prefix=normalized_prefix,
            title=validate_safe_text(title, field_name="title", max_length=160),
            agent_level=normalized_level,
            risk_level=risk_level,
            interval_seconds=interval_seconds,
            next_run_at=utc_next,
            auto_approve_low_risk=auto_approve_low_risk,
            enabled=enabled,
            last_dispatched_at=None,
            row_version=1,
            created_at=utc_now,
            updated_at=utc_now,
        )

    @property
    def requires_approval(self) -> bool:
        """High, critical, medium, and A3 schedules always require explicit approval."""
        if self.risk_level is not MissionRiskLevel.LOW or self.agent_level == "A3":
            return True
        return not self.auto_approve_low_risk

    def is_due(self, *, now: datetime) -> bool:
        utc_now = require_utc_datetime(now)
        return self.enabled and self.next_run_at <= utc_now

    def slot_mission_id(self, slot_time: datetime) -> UUID:
        utc_slot = require_utc_datetime(slot_time, field_name="slot_time")
        return uuid5(
            NAMESPACE_URL,
            f"baios-mission-schedule:{self.tenant_id}:{self.schedule_id}:{utc_slot.strftime('%Y%m%dT%H%M%SZ')}",
        )

    def slot_mission_key(self, slot_time: datetime) -> str:
        utc_slot = require_utc_datetime(slot_time, field_name="slot_time")
        return f"{self.mission_key_prefix}-{utc_slot.strftime('%Y%m%dT%H%M%SZ')}"

    def mark_dispatched(self, *, slot_time: datetime, now: datetime) -> "MissionSchedule":
        utc_slot = require_utc_datetime(slot_time, field_name="slot_time")
        utc_now = require_utc_datetime(now)
        step = timedelta(seconds=self.interval_seconds)
        candidate_next = utc_slot + step
        # Coalesce skipped downtime intervals into a single next slot to prevent backlog floods.
        if candidate_next <= utc_now:
            elapsed = (utc_now - utc_slot).total_seconds()
            jumps = int(elapsed // self.interval_seconds) + 1
            candidate_next = utc_slot + (step * jumps)
        return replace(
            self,
            last_dispatched_at=utc_slot,
            next_run_at=candidate_next,
            row_version=self.row_version + 1,
            updated_at=utc_now,
        )
