"""Pure Mission Engine domain invariants, lifecycle state machine, and safety checks."""

from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from enum import Enum
import re
from types import MappingProxyType
from uuid import UUID

ALLOWED_AGENT_LEVELS = frozenset({"A0", "A1", "A2", "A3"})

_MISSION_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,63}$")
_PERSIAN_ARABIC_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_SECRET_OR_PII_PATTERNS = (
    re.compile(r"(?:sk-[A-Za-z0-9_-]{8,}|gh[pousr]_[A-Za-z0-9]{12,}|AIza[0-9A-Za-z_-]{12,})"),
    re.compile(r"(?:Bearer\s+[A-Za-z0-9._+/=-]{8,}|postgres(?:ql)?://\S+)", re.IGNORECASE),
    re.compile(r"(?<![\w+])(?:\+?98|0098|0)?9\d(?:[\s-]?\d){8}(?!\d)"),
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
)


class MissionStatus(Enum):
    QUEUED = "queued"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class MissionRiskLevel(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


_TRANSITIONS = MappingProxyType({
    MissionStatus.QUEUED: frozenset({
        MissionStatus.AWAITING_APPROVAL,
        MissionStatus.APPROVED,
        MissionStatus.CANCELLED,
    }),
    MissionStatus.AWAITING_APPROVAL: frozenset({
        MissionStatus.APPROVED,
        MissionStatus.CANCELLED,
    }),
    MissionStatus.APPROVED: frozenset({
        MissionStatus.RUNNING,
        MissionStatus.CANCELLED,
    }),
    MissionStatus.RUNNING: frozenset({
        MissionStatus.SUCCEEDED,
        MissionStatus.FAILED,
        MissionStatus.APPROVED,  # Bounded retry/lease recovery only via explicit guard
    }),
})


def require_nonzero_uuid(value: UUID, *, field_name: str) -> UUID:
    """Validate that an identifier is a non-zero UUID."""
    if not isinstance(value, UUID) or value.int == 0:
        raise ValueError(f"{field_name} must be a non-zero UUID")
    return value


def require_utc_datetime(value: datetime, *, field_name: str = "now") -> datetime:
    """Validate a timezone-aware datetime and normalize to UTC."""
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError(f"{field_name} must be timezone-aware")
    return value.astimezone(UTC)


def validate_safe_text(value: str, *, field_name: str, max_length: int = 240) -> str:
    """Validate non-empty text without NUL bytes, secret tokens, or raw PII."""
    if type(value) is not str:
        raise TypeError(f"{field_name} must be a string")
    cleaned = value.strip()
    if not cleaned or len(cleaned) > max_length or "\x00" in cleaned:
        raise ValueError(f"Invalid {field_name}")
    normalized = cleaned.translate(_PERSIAN_ARABIC_DIGITS)
    for pattern in _SECRET_OR_PII_PATTERNS:
        if pattern.search(normalized):
            raise ValueError(f"{field_name} must not contain secrets or raw PII")
    return cleaned


def validate_mission_key(value: str) -> str:
    """Validate a canonical mission key such as AG-BAIOS-004."""
    cleaned = validate_safe_text(value, field_name="mission_key", max_length=64)
    if not _MISSION_KEY_RE.match(cleaned):
        raise ValueError("Invalid mission_key format")
    return cleaned


def validate_agent_level(agent_level: str) -> str:
    """Enforce ADR-075 agent autonomy ceiling (A4 is forbidden)."""
    if type(agent_level) is not str:
        raise TypeError("agent_level must be a string")
    normalized = agent_level.strip().upper()
    if normalized == "A4":
        raise ValueError("A4 autonomous level is forbidden per ADR-075")
    if normalized not in ALLOWED_AGENT_LEVELS:
        raise ValueError("Unsupported agent_level")
    return normalized


def transition_mission_status(current: MissionStatus, target: MissionStatus) -> MissionStatus:
    """Validate a mission lifecycle state transition."""
    if not isinstance(current, MissionStatus) or not isinstance(target, MissionStatus):
        raise ValueError("Invalid mission status")
    if target not in _TRANSITIONS.get(current, frozenset()):
        raise ValueError(f"Mission transition denied: {current.value} -> {target.value}")
    return target


@dataclass(frozen=True)
class MissionCheckpoint:
    tenant_id: UUID
    mission_id: UUID
    checkpoint_seq: int
    actor_id: UUID
    from_status: MissionStatus
    to_status: MissionStatus
    note: str
    occurred_at: datetime


@dataclass(frozen=True)
class Mission:
    """Tenant-scoped, approval-governed mission aggregate."""

    tenant_id: UUID
    mission_id: UUID
    mission_key: str
    title: str
    agent_level: str
    risk_level: MissionRiskLevel
    requires_approval: bool
    status: MissionStatus
    requester_id: UUID
    approver_id: UUID | None
    dependencies: tuple[UUID, ...]
    attempt_count: int
    max_attempts: int
    lease_owner: UUID | None
    lease_expires_at: datetime | None
    checkpoint_ref: str | None
    row_version: int
    created_at: datetime
    updated_at: datetime

    @classmethod
    def create(
        cls,
        *,
        tenant_id: UUID,
        mission_id: UUID,
        mission_key: str,
        title: str,
        agent_level: str,
        risk_level: MissionRiskLevel,
        requires_approval: bool,
        requester_id: UUID,
        dependencies: tuple[UUID, ...] = (),
        max_attempts: int = 3,
        now: datetime,
    ) -> "Mission":
        require_nonzero_uuid(tenant_id, field_name="tenant_id")
        require_nonzero_uuid(mission_id, field_name="mission_id")
        require_nonzero_uuid(requester_id, field_name="requester_id")
        if type(requires_approval) is not bool:
            raise TypeError("requires_approval must be a bool")
        if not isinstance(risk_level, MissionRiskLevel):
            raise ValueError("Invalid risk_level")
        if risk_level in (MissionRiskLevel.HIGH, MissionRiskLevel.CRITICAL) and not requires_approval:
            raise ValueError("High or critical risk missions require explicit approval")
        if type(max_attempts) is not int or not (1 <= max_attempts <= 100):
            raise ValueError("max_attempts must be between 1 and 100")

        normalized_deps: list[UUID] = []
        seen_deps: set[UUID] = set()
        for dep in dependencies:
            require_nonzero_uuid(dep, field_name="dependency")
            if dep == mission_id:
                raise ValueError("Mission cannot depend on itself")
            if dep not in seen_deps:
                seen_deps.add(dep)
                normalized_deps.append(dep)

        utc_now = require_utc_datetime(now)
        return cls(
            tenant_id=tenant_id,
            mission_id=mission_id,
            mission_key=validate_mission_key(mission_key),
            title=validate_safe_text(title, field_name="title", max_length=160),
            agent_level=validate_agent_level(agent_level),
            risk_level=risk_level,
            requires_approval=requires_approval,
            status=MissionStatus.QUEUED,
            requester_id=requester_id,
            approver_id=None,
            dependencies=tuple(normalized_deps),
            attempt_count=0,
            max_attempts=max_attempts,
            lease_owner=None,
            lease_expires_at=None,
            checkpoint_ref=None,
            row_version=1,
            created_at=utc_now,
            updated_at=utc_now,
        )

    def spec_signature(self) -> tuple:
        """Return immutable creation fields for idempotent replay comparisons."""
        return (
            self.mission_key,
            self.title,
            self.agent_level,
            self.risk_level,
            self.requires_approval,
            self.requester_id,
            self.dependencies,
            self.max_attempts,
        )

    def submit_for_approval(self, *, actor_id: UUID, now: datetime) -> "Mission":
        if not self.requires_approval:
            raise ValueError("Mission does not require approval")
        if actor_id != self.requester_id:
            raise PermissionError("Only mission requester may submit for approval")
        utc_now = require_utc_datetime(now)
        target = transition_mission_status(self.status, MissionStatus.AWAITING_APPROVAL)
        return replace(
            self,
            status=target,
            row_version=self.row_version + 1,
            updated_at=utc_now,
        )

    def approve(self, *, approver_id: UUID, now: datetime) -> "Mission":
        require_nonzero_uuid(approver_id, field_name="approver_id")
        utc_now = require_utc_datetime(now)
        if self.requires_approval:
            if self.status is not MissionStatus.AWAITING_APPROVAL:
                raise ValueError("Approval requires mission to be awaiting_approval")
            if approver_id == self.requester_id:
                raise PermissionError("Independent approver required")
            target = transition_mission_status(self.status, MissionStatus.APPROVED)
            resolved_approver: UUID | None = approver_id
        else:
            if self.status is not MissionStatus.QUEUED:
                raise ValueError("Auto-approval requires mission to be queued")
            target = transition_mission_status(self.status, MissionStatus.APPROVED)
            resolved_approver = None if approver_id == self.requester_id else approver_id
        return replace(
            self,
            status=target,
            approver_id=resolved_approver,
            row_version=self.row_version + 1,
            updated_at=utc_now,
        )

    def claim(self, *, worker_id: UUID, lease_seconds: int, now: datetime) -> "Mission":
        require_nonzero_uuid(worker_id, field_name="worker_id")
        if type(lease_seconds) is not int or not (10 <= lease_seconds <= 86400):
            raise ValueError("lease_seconds must be between 10 and 86400")
        if self.status is not MissionStatus.APPROVED:
            raise ValueError("Only approved missions can be claimed")
        if self.attempt_count >= self.max_attempts:
            raise ValueError("Mission retry budget exhausted")
        utc_now = require_utc_datetime(now)
        target = transition_mission_status(self.status, MissionStatus.RUNNING)
        return replace(
            self,
            status=target,
            attempt_count=self.attempt_count + 1,
            lease_owner=worker_id,
            lease_expires_at=utc_now + timedelta(seconds=lease_seconds),
            row_version=self.row_version + 1,
            updated_at=utc_now,
        )

    def _require_active_lease(self, *, worker_id: UUID, action: str, utc_now: datetime) -> None:
        """Fail closed unless ``worker_id`` holds a lease that is still live.

        Ownership alone is not enough: once ``lease_expires_at`` passes, the
        mission may already have been recovered and re-claimed by another
        worker, so a stale worker must not complete, fail, or requeue it.
        The expiry instant itself counts as expired, matching
        :meth:`recover_stale_lease`.
        """
        if self.lease_owner != worker_id:
            raise PermissionError(f"Active lease owner required to {action} mission")
        if self.lease_expires_at is None or self.lease_expires_at <= utc_now:
            raise PermissionError(
                f"Mission lease has expired; recover the stale lease before trying to {action} it"
            )

    def complete(self, *, worker_id: UUID, checkpoint_ref: str, now: datetime) -> "Mission":
        if self.status is not MissionStatus.RUNNING:
            raise ValueError("Only running missions can be completed")
        utc_now = require_utc_datetime(now)
        self._require_active_lease(worker_id=worker_id, action="complete", utc_now=utc_now)
        safe_ref = validate_safe_text(checkpoint_ref, field_name="checkpoint_ref", max_length=160)
        target = transition_mission_status(self.status, MissionStatus.SUCCEEDED)
        return replace(
            self,
            status=target,
            lease_owner=None,
            lease_expires_at=None,
            checkpoint_ref=safe_ref,
            row_version=self.row_version + 1,
            updated_at=utc_now,
        )

    def fail_or_requeue(
        self,
        *,
        actor_id: UUID,
        reason: str,
        allow_requeue: bool,
        now: datetime,
    ) -> "Mission":
        if self.status is not MissionStatus.RUNNING:
            raise ValueError("Only running missions can fail or requeue")
        require_nonzero_uuid(actor_id, field_name="actor_id")
        utc_now = require_utc_datetime(now)
        self._require_active_lease(
            worker_id=actor_id, action="fail or requeue", utc_now=utc_now
        )
        validate_safe_text(reason, field_name="reason", max_length=200)
        can_retry = allow_requeue and self.attempt_count < self.max_attempts
        target = MissionStatus.APPROVED if can_retry else MissionStatus.FAILED
        transition_mission_status(self.status, target)
        return replace(
            self,
            status=target,
            lease_owner=None,
            lease_expires_at=None,
            row_version=self.row_version + 1,
            updated_at=utc_now,
        )

    def recover_stale_lease(self, *, now: datetime) -> "Mission":
        if self.status is not MissionStatus.RUNNING:
            raise ValueError("Only running missions can recover stale leases")
        utc_now = require_utc_datetime(now)
        if self.lease_expires_at is None or self.lease_expires_at > utc_now:
            raise ValueError("Active mission lease has not expired")
        target = (
            MissionStatus.APPROVED
            if self.attempt_count < self.max_attempts
            else MissionStatus.FAILED
        )
        transition_mission_status(self.status, target)
        return replace(
            self,
            status=target,
            lease_owner=None,
            lease_expires_at=None,
            row_version=self.row_version + 1,
            updated_at=utc_now,
        )

    def cancel(self, *, now: datetime) -> "Mission":
        utc_now = require_utc_datetime(now)
        target = transition_mission_status(self.status, MissionStatus.CANCELLED)
        return replace(
            self,
            status=target,
            lease_owner=None,
            lease_expires_at=None,
            row_version=self.row_version + 1,
            updated_at=utc_now,
        )
