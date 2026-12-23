"""Synthetic-only membership policy; caller supplies authenticated scoped repository."""
from datetime import UTC, datetime, timedelta
from uuid import NAMESPACE_URL, UUID, uuid5

from application.use_cases.customer_club import MemberNotFound, MembershipConsentRequired

POLICY_VERSION = "sandbox-v1"
DELETION_REQUEST_PENDING = "pending_owner_policy"
DELETION_REQUEST_COMPLETED = "completed"
INACTIVITY_RETENTION_DAYS = 365
DELETION_EXECUTION_BUSINESS_DAYS = 7


class ConsentConflict(ValueError):
    pass


class DeletionRequestNotFound(LookupError):
    pass


def business_days_cutoff(as_of: datetime, business_days: int = DELETION_EXECUTION_BUSINESS_DAYS) -> datetime:
    """Return the UTC timestamp ``business_days`` weekdays before ``as_of``."""
    if not isinstance(as_of, datetime) or as_of.tzinfo is None:
        raise ValueError("as_of must be timezone-aware")
    if type(business_days) is not int or business_days < 0:
        raise ValueError("business_days must be a non-negative integer")
    cursor = as_of.astimezone(UTC)
    remaining = business_days
    while remaining > 0:
        cursor -= timedelta(days=1)
        if cursor.weekday() < 5:
            remaining -= 1
    return cursor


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
        after withdrawal. Explicit execution is performed separately by
        :meth:`execute_deletion` (dry-run by default).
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

    def execute_deletion(self, operation_id, actor_id, request_id, *, apply=False):
        """Execute one approved member deletion request by anonymizing identifiers.

        Implements the owner-approved retention/deletion policy in
        ``docs/L4_HUMAN_ACTIONS_FA.md``: hard-deletes ``mobile`` and
        ``first_name`` while preserving the non-identifying ``member_id`` UUID
        and aggregate activity counts for shop accounting. Appends a
        ``withdrawn`` consent record when membership is still granted, marks
        the deletion request ``completed``, and records a PII-free tenant
        audit entry. Defaults to ``apply=False`` (read-only dry-run).
        """
        if operation_id.int == 0:
            raise ConsentConflict("Invalid operation")

        def run():
            with self.repo.session.cursor() as cur:
                cur.execute(
                    """SELECT member_id, status, completed_at
                         FROM baios_tenant_club_deletion_requests
                        WHERE tenant_id=%s AND operation_id=%s
                          FOR UPDATE""",
                    (self.repo.tenant_id, operation_id),
                )
                req = cur.fetchone()
                if req is None:
                    raise DeletionRequestNotFound
                member_id = req["member_id"]
                if req["status"] == DELETION_REQUEST_COMPLETED:
                    return {
                        "operation_id": operation_id,
                        "member_id": member_id,
                        "status": DELETION_REQUEST_COMPLETED,
                        "already_completed": True,
                        "completed_at": req["completed_at"],
                        "dry_run": not apply,
                    }
                cur.execute(
                    """SELECT member_id, anonymized_at
                         FROM baios_tenant_club_members
                        WHERE tenant_id=%s AND member_id=%s
                          FOR UPDATE""",
                    (self.repo.tenant_id, member_id),
                )
                member = cur.fetchone()
                if member is None:
                    raise MemberNotFound
                if not apply:
                    return {
                        "operation_id": operation_id,
                        "member_id": member_id,
                        "status": DELETION_REQUEST_PENDING,
                        "already_completed": False,
                        "would_anonymize": member["anonymized_at"] is None,
                        "dry_run": True,
                    }

            if self._latest(member_id) == "granted":
                withdraw_op = uuid5(
                    NAMESPACE_URL,
                    f"baios:club-deletion-withdraw:{self.repo.tenant_id}:{operation_id}",
                )
                self._append(member_id, withdraw_op, "withdrawn", actor_id, request_id)

            with self.repo.session.cursor() as cur:
                cur.execute(
                    """UPDATE baios_tenant_club_members
                          SET mobile=NULL,
                              first_name=NULL,
                              anonymized_at=COALESCE(anonymized_at, clock_timestamp())
                        WHERE tenant_id=%s AND member_id=%s
                        RETURNING anonymized_at""",
                    (self.repo.tenant_id, member_id),
                )
                anonymized_at = cur.fetchone()["anonymized_at"]
                cur.execute(
                    """UPDATE baios_tenant_club_deletion_requests
                          SET status=%s,
                              completed_at=clock_timestamp(),
                              completed_by=%s
                        WHERE tenant_id=%s AND operation_id=%s
                        RETURNING completed_at""",
                    (DELETION_REQUEST_COMPLETED, actor_id, self.repo.tenant_id, operation_id),
                )
                completed_at = cur.fetchone()["completed_at"]

            self.repo.scope.record_audit(request_id, "member.deletion_executed:allowed")
            return {
                "operation_id": operation_id,
                "member_id": member_id,
                "status": DELETION_REQUEST_COMPLETED,
                "already_completed": False,
                "anonymized_at": anonymized_at,
                "completed_at": completed_at,
                "dry_run": False,
            }

        return self.club.unit_of_work.run(run)

    def retention_summary(self, *, as_of=None):
        """Return PII-free tenant retention and deletion-request counts."""
        now = datetime.now(UTC) if as_of is None else as_of.astimezone(UTC)
        if as_of is not None and as_of.tzinfo is None:
            raise ValueError("as_of must be timezone-aware")
        overdue_cutoff = business_days_cutoff(now, DELETION_EXECUTION_BUSINESS_DAYS)
        inactivity_cutoff = now - timedelta(days=INACTIVITY_RETENTION_DAYS)
        with self.repo.session.cursor() as cur:
            cur.execute(
                """
                SELECT
                    count(*) FILTER (WHERE status = %s) AS pending_deletion_requests,
                    count(*) FILTER (
                        WHERE status = %s AND recorded_at <= %s
                    ) AS overdue_deletion_requests,
                    count(*) FILTER (WHERE status = %s) AS completed_deletion_requests
                  FROM baios_tenant_club_deletion_requests
                 WHERE tenant_id = %s
                """,
                (
                    DELETION_REQUEST_PENDING,
                    DELETION_REQUEST_PENDING,
                    overdue_cutoff,
                    DELETION_REQUEST_COMPLETED,
                    self.repo.tenant_id,
                ),
            )
            request_counts = cur.fetchone()
            cur.execute(
                """
                SELECT
                    count(*) FILTER (WHERE m.anonymized_at IS NOT NULL) AS anonymized_members,
                    count(*) FILTER (
                        WHERE m.anonymized_at IS NULL
                          AND GREATEST(
                              m.joined_at,
                              COALESCE((
                                  SELECT max(a.recorded_at)
                                    FROM baios_tenant_club_activities AS a
                                   WHERE a.tenant_id = m.tenant_id
                                     AND a.member_id = m.member_id
                              ), m.joined_at)
                          ) <= %s
                    ) AS inactive_members
                  FROM baios_tenant_club_members AS m
                 WHERE m.tenant_id = %s
                """,
                (inactivity_cutoff, self.repo.tenant_id),
            )
            member_counts = cur.fetchone()
        return {
            "as_of": now,
            "pending_deletion_requests": request_counts["pending_deletion_requests"],
            "overdue_deletion_requests": request_counts["overdue_deletion_requests"],
            "completed_deletion_requests": request_counts["completed_deletion_requests"],
            "anonymized_members": member_counts["anonymized_members"],
            "inactive_members": member_counts["inactive_members"],
            "retention_days": INACTIVITY_RETENTION_DAYS,
            "deletion_sla_business_days": DELETION_EXECUTION_BUSINESS_DAYS,
        }

    def anonymize_inactive_members(
        self,
        actor_id,
        request_id,
        *,
        as_of=None,
        retention_days=INACTIVITY_RETENTION_DAYS,
        apply=False,
    ):
        """Anonymize tenant members inactive for ``retention_days`` (dry-run by default).

        Implements the owner-approved 12-month inactivity rule in
        ``docs/L4_HUMAN_ACTIONS_FA.md``: clears ``mobile`` and ``first_name``
        while preserving ``member_id`` and aggregate activity counts. Appends
        a deterministic ``withdrawn`` consent record when still granted and
        writes a single PII-free tenant audit entry when at least one member
        is anonymized.
        """
        if type(retention_days) is not int or retention_days <= 0:
            raise ValueError("retention_days must be a positive integer")
        if as_of is not None and (not isinstance(as_of, datetime) or as_of.tzinfo is None):
            raise ValueError("as_of must be timezone-aware")
        now = datetime.now(UTC) if as_of is None else as_of.astimezone(UTC)
        inactivity_cutoff = now - timedelta(days=retention_days)

        def run():
            lock_clause = " FOR UPDATE OF m" if apply else ""
            with self.repo.session.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT m.member_id
                      FROM baios_tenant_club_members AS m
                     WHERE m.tenant_id = %s
                       AND m.anonymized_at IS NULL
                       AND GREATEST(
                           m.joined_at,
                           COALESCE((
                               SELECT max(a.recorded_at)
                                 FROM baios_tenant_club_activities AS a
                                WHERE a.tenant_id = m.tenant_id
                                  AND a.member_id = m.member_id
                           ), m.joined_at)
                       ) <= %s
                     ORDER BY m.member_id{lock_clause}
                    """,
                    (self.repo.tenant_id, inactivity_cutoff),
                )
                member_ids = [row["member_id"] for row in cur.fetchall()]

            if not apply:
                return {
                    "as_of": now,
                    "cutoff": inactivity_cutoff,
                    "retention_days": retention_days,
                    "eligible_count": len(member_ids),
                    "anonymized_count": 0,
                    "dry_run": True,
                }

            for member_id in member_ids:
                if self._latest(member_id) == "granted":
                    withdraw_op = uuid5(
                        NAMESPACE_URL,
                        f"baios:club-inactivity-withdraw:{self.repo.tenant_id}:{member_id}",
                    )
                    self._append(member_id, withdraw_op, "withdrawn", actor_id, request_id)
                with self.repo.session.cursor() as cur:
                    cur.execute(
                        """UPDATE baios_tenant_club_members
                              SET mobile=NULL,
                                  first_name=NULL,
                                  anonymized_at=COALESCE(anonymized_at, clock_timestamp())
                            WHERE tenant_id=%s AND member_id=%s""",
                        (self.repo.tenant_id, member_id),
                    )

            if member_ids:
                self.repo.scope.record_audit(request_id, "member.inactivity_anonymized:allowed")

            return {
                "as_of": now,
                "cutoff": inactivity_cutoff,
                "retention_days": retention_days,
                "eligible_count": len(member_ids),
                "anonymized_count": len(member_ids),
                "dry_run": False,
            }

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
