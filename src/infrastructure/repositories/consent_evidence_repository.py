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

    def latest(self, member_id, purpose, policy_version):
        with self.store.table("club_consent_evidence") as records:
            return max((e for e in records.values() if
                        (e.member_id,e.purpose,e.policy_version)==(member_id,purpose,policy_version)),
                       key=lambda e:(e.recorded_at,e.evidence_id), default=None)


class PostgresConsentEvidenceRepository:
    """Requires migration 9 and the caller's active shared transaction."""
    def __init__(self, session):
        self.session = session

    def append(self, evidence: ConsentEvidence) -> None:
        if not isinstance(evidence, ConsentEvidence):
            raise TypeError("ConsentEvidence required")
        if not self.session.is_active():
            raise RuntimeError("Consent evidence requires an active transaction")
        from psycopg.errors import UniqueViolation, ForeignKeyViolation
        try:
            with self.session.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO baios_club_consent_evidence
                        (evidence_id, member_id, purpose, policy_version, decision,
                         recorded_at, actor_id, request_id)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (evidence.evidence_id, evidence.member_id, evidence.purpose,
                     evidence.policy_version, evidence.decision, evidence.recorded_at,
                     evidence.actor_id, evidence.request_id),
                )
        except UniqueViolation as error:
            raise ValueError("Duplicate evidence identifier") from error
        except ForeignKeyViolation as error:
            raise ValueError("Unknown member") from error

    def get(self, evidence_id: UUID) -> ConsentEvidence | None:
        from datetime import UTC
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT evidence_id, member_id, purpose, policy_version, decision,
                       recorded_at, actor_id, request_id
                FROM baios_club_consent_evidence WHERE evidence_id = %s
                """,
                (evidence_id,),
            )
            row = cursor.fetchone()
        if row is None:
            return None
        row["recorded_at"] = row["recorded_at"].astimezone(UTC)
        return ConsentEvidence(**row)

    def latest(self, member_id, purpose, policy_version):
        with self.session.cursor() as cursor:
            cursor.execute("""SELECT evidence_id FROM baios_club_consent_evidence
                WHERE member_id=%s AND purpose=%s AND policy_version=%s
                ORDER BY recorded_at DESC,evidence_id DESC LIMIT 1""",(member_id,purpose,policy_version))
            row=cursor.fetchone()
        return self.get(row["evidence_id"]) if row else None
