from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import ClassVar
from uuid import UUID


def normalize_event_version(version: int | None, *, default: int = 1) -> int:
    """Validate and normalize a positive 32-bit integer event schema version."""
    resolved = default if version is None else version
    if type(resolved) is not int or not (1 <= resolved <= 2147483647):
        raise ValueError("Event version must be a positive 32-bit integer")
    return resolved


def normalize_trace_id(value: str | UUID | None, *, field_name: str) -> str | None:
    """Normalize an optional correlation or causation identifier."""
    if value is None:
        return None
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped or "\x00" in stripped:
            raise ValueError(f"{field_name} must be a non-empty string without NUL bytes")
        return stripped
    raise TypeError(f"{field_name} must be a string, UUID, or None")


class DomainEvent(ABC):
    """Metadata and payload contract for an event produced by a domain."""

    event_type: ClassVar[str]
    event_version: ClassVar[int] = 1

    def __init__(
        self,
        *,
        event_id: str | None = None,
        occurred_at: datetime | None = None,
        version: int | None = None,
        correlation_id: str | UUID | None = None,
        causation_id: str | UUID | None = None,
    ):
        self.event_id = event_id
        self.occurred_at = occurred_at if occurred_at is not None else datetime.now(UTC)
        self.version = normalize_event_version(version, default=type(self).event_version)
        self.correlation_id = normalize_trace_id(correlation_id, field_name="correlation_id")
        self.causation_id = normalize_trace_id(causation_id, field_name="causation_id")

    def apply_envelope(
        self,
        *,
        version: int | None = None,
        correlation_id: str | UUID | None = None,
        causation_id: str | UUID | None = None,
    ) -> None:
        """Apply envelope metadata onto a reconstructed event while preserving defaults."""
        if version is not None:
            self.version = normalize_event_version(version, default=type(self).event_version)
        if correlation_id is not None:
            self.correlation_id = normalize_trace_id(correlation_id, field_name="correlation_id")
        if causation_id is not None:
            self.causation_id = normalize_trace_id(causation_id, field_name="causation_id")

    def causation_context(self) -> dict[str, str | None]:
        """Return correlation/causation metadata for a downstream event caused by this event."""
        return {
            "correlation_id": self.correlation_id or self.event_id,
            "causation_id": self.event_id,
        }

    def to_envelope(self) -> dict[str, object]:
        """Return the ADR-056 canonical event envelope without altering to_payload()."""
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "version": self.version,
            "occurred_at": self.occurred_at.isoformat(),
            "correlation_id": self.correlation_id,
            "causation_id": self.causation_id,
            "payload": self.to_payload(),
        }

    @abstractmethod
    def to_payload(self) -> dict[str, object]:
        """Return the JSON-compatible, domain-specific event fields."""
