from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import ClassVar


class DomainEvent(ABC):
    """Metadata and payload contract for an event produced by a domain."""

    event_type: ClassVar[str]

    def __init__(
        self, *, event_id: str | None = None, occurred_at: datetime | None = None
    ):
        self.event_id = event_id
        self.occurred_at = occurred_at if occurred_at is not None else datetime.now(UTC)

    @abstractmethod
    def to_payload(self) -> dict[str, object]:
        """Return the JSON-compatible, domain-specific event fields."""
