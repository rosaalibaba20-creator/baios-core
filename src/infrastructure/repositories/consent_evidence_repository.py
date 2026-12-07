"""Transactional memory adapter for the isolated consent evidence contract."""
from uuid import UUID
from domains.customer_club.consent_evidence import ConsentEvidence


class InMemoryConsentEvidenceRepository:
    def __init__(self, store):
        self.store = store

    def append(self, evidence: ConsentEvidence) -> None:
        inserted, _ = self._save(evidence, raise_on_duplicate=True)
        assert inserted

    def append_idempotent(self, evidence: ConsentEvidence) -> tuple[bool, ConsentEvidence]:
        return self._save(evidence, raise_on_duplicate=False)

    def _save(
        self, evidence: ConsentEvidence, *, raise_on_duplicate: bool
    ) -> tuple[bool, ConsentEvidence]:
        if not isinstance(evidence, ConsentEvidence):
            raise TypeError("ConsentEvidence required")
        if not self.store.is_active():
            raise RuntimeError("Consent evidence requires an active transaction")
        with self.store.table("club_members") as members:
            if not any(member.member_id == evidence.member_id for member in members.values()):
                raise ValueError("Unknown member")
        with self.store.table("club_consent_evidence") as records:
            existing = records.get(evidence.evidence_id)
            if existing is not None:
                if raise_on_duplicate:
                    raise ValueError("Duplicate evidence identifier")
                return False, existing
            records[evidence.evidence_id] = evidence
            return True, evidence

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
        inserted, _ = self._insert(evidence, on_conflict_do_nothing=False)
        assert inserted

    def append_idempotent(self, evidence: ConsentEvidence) -> tuple[bool, ConsentEvidence]:
        return self._insert(evidence, on_conflict_do_nothing=True)

    def _insert(
        self, evidence: ConsentEvidence, *, on_conflict_do_nothing: bool
    ) -> tuple[bool, ConsentEvidence]:
        if not isinstance(evidence, ConsentEvidence):
            raise TypeError("ConsentEvidence required")
        if not self.session.is_active():
            raise RuntimeError("Consent evidence requires an active transaction")
        from psycopg.errors import UniqueViolation, ForeignKeyViolation
        conflict_clause = "ON CONFLICT (evidence_id) DO NOTHING" if on_conflict_do_nothing else ""
        try:
            with self.session.cursor() as cursor:
                cursor.execute(
                    f"""
                    INSERT INTO baios_club_consent_evidence
                        (evidence_id, member_id, purpose, policy_version, decision,
                         recorded_at, actor_id, request_id)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    {conflict_clause}
                    """,
                    (evidence.evidence_id, evidence.member_id, evidence.purpose,
                     evidence.policy_version, evidence.decision, evidence.recorded_at,
                     evidence.actor_id, evidence.request_id),
                )
                inserted = bool(cursor.rowcount)
        except UniqueViolation as error:
            raise ValueError("Duplicate evidence identifier") from error
        except ForeignKeyViolation as error:
            raise ValueError("Unknown member") from error
        if inserted:
            return True, evidence
        stored = self.get(evidence.evidence_id)
        assert stored is not None
        return False, stored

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
