"""Transactional memory adapter for the isolated consent evidence contract."""
from uuid import UUID
from domains.customer_club.consent_evidence import ConsentEvidence


class InMemoryConsentEvidenceRepository:
    def __init__(self, store):
        self.store = store

    def append(self, evidence: ConsentEvidence) -> None:
        if not isinstance(evidence, ConsentEvidence):
            raise TypeError("ConsentEvidence required")
        if not self.store.is_active():
            raise RuntimeError("Consent evidence requires an active transaction")
        with self.store.table("club_members") as members:
            if not any(member.member_id == evidence.member_id for member in members.values()):
                raise ValueError("Unknown member")
        with self.store.table("club_consent_evidence") as records:
            if evidence.evidence_id in records:
                raise ValueError("Duplicate evidence identifier")
            records[evidence.evidence_id] = evidence

    def get(self, evidence_id: UUID) -> ConsentEvidence | None:
        with self.store.table("club_consent_evidence") as records:
            return records.get(evidence_id)
