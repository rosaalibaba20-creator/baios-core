"""Isolated consent evidence contract; no persistence or enrollment wiring."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal, Protocol
from uuid import UUID
import re

_CODE = re.compile(r"[a-z][a-z0-9_-]{0,63}")
_VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_ACTOR = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}")

@dataclass(frozen=True)
class ConsentEvidence:
    evidence_id: UUID
    member_id: UUID
    purpose: str
    policy_version: str
    decision: Literal["granted", "withdrawn"]
    recorded_at: datetime
    actor_id: str
    request_id: UUID

    def __post_init__(self):
        for value in (self.evidence_id, self.member_id, self.request_id):
            if not isinstance(value, UUID) or value.int == 0:
                raise ValueError("Invalid evidence identifier")
        for value, pattern in ((self.purpose, _CODE), (self.policy_version, _VERSION),
                               (self.actor_id, _ACTOR)):
            if not isinstance(value, str) or not pattern.fullmatch(value):
                raise ValueError("Invalid evidence metadata")
        if self.decision not in ("granted", "withdrawn"):
            raise ValueError("Invalid consent decision")
        if not isinstance(self.recorded_at, datetime) or self.recorded_at.utcoffset() != timedelta(0):
            raise ValueError("Evidence timestamp must be UTC")

class ConsentEvidenceRepository(Protocol):
    """Append only; caller must establish authorization and shared transaction.

    Duplicate/idempotency policy and adapter behavior require separate review.
    No inference of consent from absent evidence.
    """
    def append(self, evidence: ConsentEvidence) -> None: ...
    def get(self, evidence_id: UUID) -> ConsentEvidence | None: ...
    def latest(self, member_id: UUID, purpose: str, policy_version: str) -> ConsentEvidence | None: ...
