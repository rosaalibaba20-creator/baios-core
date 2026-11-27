from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID


ActivityKind = Literal["visit", "purchase"]


@dataclass(frozen=True)
class Activity:
    activity_id: UUID
    member_id: UUID
    kind: ActivityKind
    recorded_at: datetime
