"""Transactional single-organization Sandbox consent lifecycle."""
from datetime import UTC, datetime, timedelta
from application.use_cases.customer_club import MemberNotFound, MembershipConsentRequired
from application.use_cases.tenant_consent import ConsentConflict, POLICY_VERSION
from domains.customer_club.consent_evidence import ConsentEvidence
from infrastructure.repositories.consent_evidence_repository import (
    InMemoryConsentEvidenceRepository, PostgresConsentEvidenceRepository,
)

class SingleConsent:
    def __init__(self, club):
        self.club = club
        repo = club.repository
        self.evidence = (PostgresConsentEvidenceRepository(repo.session)
                         if hasattr(repo, "session") else InMemoryConsentEvidenceRepository(repo.store))

    def _lock(self, member_id):
        repo = self.club.repository
        if not self.club.unit_of_work.is_active():
            raise RuntimeError("Active transaction required")
        if hasattr(repo, "session"):
            with repo.session.cursor() as cur:
                cur.execute("SELECT member_id FROM baios_club_members WHERE member_id=%s FOR UPDATE", (member_id,))
                if cur.fetchone() is None:
                    raise MemberNotFound
        elif not repo.member_exists(member_id):
            raise MemberNotFound

    def _latest(self, member_id):
        return self.evidence.latest(member_id, "club_membership", POLICY_VERSION)

    def _append(self, member_id, operation_id, decision, actor_id, request_id):
        if operation_id.int == 0:
            raise ConsentConflict("Invalid operation")
        latest = self._latest(member_id)
        now = datetime.now(UTC)
        if latest and now <= latest.recorded_at:
            now = latest.recorded_at + timedelta(microseconds=1)
        candidate = ConsentEvidence(
            operation_id,
            member_id,
            "club_membership",
            POLICY_VERSION,
            decision,
            now,
            actor_id,
            request_id,
        )
        inserted, prior = self.evidence.append_idempotent(candidate)
        if not inserted and (
            prior.member_id,
            prior.decision,
            prior.actor_id,
            prior.purpose,
            prior.policy_version,
        ) != (member_id, decision, actor_id, "club_membership", POLICY_VERSION):
            raise ConsentConflict("Operation conflict")

    def enroll(self, mobile, first_name, *, consent, policy_version, operation_id, actor_id, request_id):
        if consent is not True or policy_version != POLICY_VERSION:
            raise MembershipConsentRequired
        if operation_id.int == 0:
            raise ConsentConflict("Invalid operation")
        def run():
            member = self.club.enroll_in_transaction(mobile, first_name, consent=True, request_id=request_id)
            self._lock(member.member_id)
            self._append(member.member_id, operation_id, "granted", actor_id, request_id)
            if not self._granted(member.member_id):
                raise ConsentConflict("Enrollment superseded by withdrawal")
            return member
        return self.club.unit_of_work.run(run)

    def _granted(self, member_id):
        latest = self._latest(member_id)
        return latest is not None and latest.decision == "granted"

    def lookup(self, mobile):
        def run():
            member = self.club.lookup(mobile)
            if member is None:
                return None
            self._lock(member.member_id)
            return member if self._granted(member.member_id) else None
        return self.club.unit_of_work.run(run)

    def history(self, member_id, *, limit, offset):
        def run():
            self._lock(member_id)
            if not self._granted(member_id):
                raise MemberNotFound
            return self.club.history(member_id, limit=limit, offset=offset)
        return self.club.unit_of_work.run(run)

    def withdraw(self, member_id, operation_id, actor_id, request_id):
        if operation_id.int == 0:
            raise ConsentConflict("Invalid operation")
        def run():
            self._lock(member_id)
            self._append(member_id, operation_id, "withdrawn", actor_id, request_id)
        self.club.unit_of_work.run(run)

    def activity(self, member_id, activity_id, kind, request_id):
        def run():
            self._lock(member_id)
            if not self._granted(member_id):
                raise MembershipConsentRequired
            return self.club.record_activity_in_transaction(member_id, activity_id, kind, request_id=request_id)[0]
        return self.club.unit_of_work.run(run)
