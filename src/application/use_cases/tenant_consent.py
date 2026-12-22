"""Synthetic-only membership policy; caller supplies authenticated scoped repository."""
from uuid import UUID, uuid4

from application.use_cases.customer_club import MemberNotFound, MembershipConsentRequired

POLICY_VERSION = "sandbox-v1"
DELETION_REQUEST_PENDING = "pending_owner_policy"

class ConsentConflict(ValueError):
    pass

class TenantConsent:
    def __init__(self, club):
        self.club = club
        self.repo = club.repository

    def _lock(self, member_id):
        if not self.club.unit_of_work.is_active():
            raise RuntimeError("Consent requires active transaction")
        with self.repo.session.cursor() as cur:
            cur.execute("SELECT member_id FROM baios_tenant_club_members WHERE tenant_id=%s AND member_id=%s FOR UPDATE",
                        (self.repo.tenant_id, member_id))
            if cur.fetchone() is None:
                raise MemberNotFound

    def _latest(self, member_id):
        with self.repo.session.cursor() as cur:
            cur.execute("""SELECT decision FROM baios_tenant_club_consent
                WHERE tenant_id=%s AND member_id=%s AND policy_version=%s
                ORDER BY sequence DESC LIMIT 1""", (self.repo.tenant_id, member_id, POLICY_VERSION))
            row = cur.fetchone()
            return row["decision"] if row else None

    def _append(self, member_id, operation_id, decision, actor_id, request_id):
        if operation_id.int == 0:
            raise ConsentConflict("Invalid operation")
        with self.repo.session.cursor() as cur:
            cur.execute("""INSERT INTO baios_tenant_club_consent
                (tenant_id,operation_id,member_id,actor_id,request_id,purpose,policy_version,decision)
                VALUES (%s,%s,%s,%s,%s,'club_membership',%s,%s)
                ON CONFLICT (tenant_id,operation_id) DO NOTHING""",
                (self.repo.tenant_id,operation_id,member_id,actor_id,request_id,POLICY_VERSION,decision))
            if cur.rowcount:
                return
            cur.execute("""SELECT member_id,actor_id,decision,policy_version FROM baios_tenant_club_consent
                WHERE tenant_id=%s AND operation_id=%s""",(self.repo.tenant_id,operation_id))
            row=cur.fetchone()
            if not row or (row["member_id"],row["actor_id"],row["decision"],row["policy_version"]) != (member_id,actor_id,decision,POLICY_VERSION):
                raise ConsentConflict("Operation conflict")

    def enroll(self, mobile, first_name, *, consent, request_id, actor_id, policy_version, operation_id):
        if consent is not True or policy_version != POLICY_VERSION or operation_id is None:
            raise MembershipConsentRequired
        def run():
            member=self.club.enroll_in_transaction(mobile,first_name,consent=True,request_id=request_id)
            self._lock(member.member_id)
            self._append(member.member_id,operation_id,"granted",actor_id,request_id)
            # A replay after withdrawal cannot return the original personal data.
            if self._latest(member.member_id) != "granted":
                raise ConsentConflict("Operation conflict")
            return member
        return self.club.unit_of_work.run(run)

    def withdraw(self, member_id, operation_id, actor_id, request_id):
        def run():
            self._lock(member_id)
            self._append(member_id,operation_id,"withdrawn",actor_id,request_id)
        self.club.unit_of_work.run(run)

    def request_deletion(self, member_id, operation_id, actor_id, request_id):
        """Record a member deletion request; never execute the deletion.

        Intake only: the request is stored tenant-scoped and idempotently
        with status ``pending_owner_policy``. Member rows, activities and
        consent history are left untouched, and consent is neither granted
        nor withdrawn by this call, so a request can be recorded before or
        after withdrawal. Retention period, anonymization versus hard
        deletion, and audit/outbox handling stay owner-policy decisions;
        nothing here decides or performs them.
        """
        if operation_id.int == 0:
            raise ConsentConflict("Invalid operation")
        def run():
            self._lock(member_id)
            with self.repo.session.cursor() as cur:
                # Operation ids are unique across club operations (B01):
                # an id already spent on enrollment or withdrawal in the
                # consent ledger cannot be replayed as a deletion request.
                cur.execute("""SELECT operation_id FROM baios_tenant_club_consent
                    WHERE tenant_id=%s AND operation_id=%s""",
                    (self.repo.tenant_id, operation_id))
                if cur.fetchone() is not None:
                    raise ConsentConflict("Operation conflict")
                cur.execute("""INSERT INTO baios_tenant_club_deletion_requests
                    (tenant_id,operation_id,member_id,actor_id,request_id,status)
                    VALUES (%s,%s,%s,%s,%s,%s)
                    ON CONFLICT (tenant_id,operation_id) DO NOTHING""",
                    (self.repo.tenant_id,operation_id,member_id,actor_id,request_id,
                     DELETION_REQUEST_PENDING))
                if cur.rowcount:
                    return DELETION_REQUEST_PENDING
                cur.execute("""SELECT member_id,actor_id,status
                    FROM baios_tenant_club_deletion_requests
                    WHERE tenant_id=%s AND operation_id=%s""",
                    (self.repo.tenant_id,operation_id))
                row=cur.fetchone()
            if not row or (row["member_id"],row["actor_id"],row["status"]) != (
                    member_id,actor_id,DELETION_REQUEST_PENDING):
                raise ConsentConflict("Operation conflict")
            return DELETION_REQUEST_PENDING
        return self.club.unit_of_work.run(run)

    def activity(self, member_id, activity_id, kind, request_id):
        def run():
            self._lock(member_id)
            if self._latest(member_id) != "granted":
                raise MembershipConsentRequired
            stored,_=self.club.record_activity_in_transaction(member_id,activity_id,kind,request_id=request_id)
            return stored
        return self.club.unit_of_work.run(run)

    def history(self, member_id, *, limit, offset):
        # Mirror SingleConsent.history (D02): after withdrawal the member
        # and their activity history are hidden as not-found, exactly like
        # the tenant-scoped lookup. The repository list query also filters
        # on the current granted decision, so a concurrent withdrawal
        # cannot leak rows between this check and the read.
        def run():
            self._lock(member_id)
            if self._latest(member_id) != "granted":
                raise MemberNotFound
            return self.club.history(member_id, limit=limit, offset=offset)
        return self.club.unit_of_work.run(run)
