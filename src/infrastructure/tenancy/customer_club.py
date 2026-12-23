"""PostgreSQL backing for the opt-in tenant Customer Club Sandbox."""

from datetime import UTC
from uuid import UUID

from psycopg import sql

from domains.customer_club.membership import Member
from domains.customer_club.report import ClubReport
from infrastructure.repositories.customer_club_repository import _activity_from_row
from infrastructure.tenancy.postgres import PostgresTenantRepository
from shared.tenant_resource_scope import TenantResourceKey


_SCHEMA = (
    """
    CREATE TABLE baios_tenant_club_members (
        tenant_id uuid NOT NULL,
        member_id uuid NOT NULL,
        mobile text CHECK (mobile ~ '^[+]989[0-9]{9}$'),
        first_name text,
        joined_at timestamptz NOT NULL,
        anonymized_at timestamptz,
        PRIMARY KEY (tenant_id, member_id),
        UNIQUE (tenant_id, mobile)
    )
    """,
    """
    CREATE TABLE baios_tenant_club_activities (
        tenant_id uuid NOT NULL,
        activity_id uuid NOT NULL,
        member_id uuid NOT NULL,
        kind text NOT NULL CHECK (kind IN ('purchase', 'visit')),
        recorded_at timestamptz NOT NULL,
        PRIMARY KEY (tenant_id, activity_id),
        FOREIGN KEY (tenant_id, member_id)
            REFERENCES baios_tenant_club_members (tenant_id, member_id)
    )
    """,
    """
    CREATE INDEX baios_tenant_club_history_idx
        ON baios_tenant_club_activities (tenant_id, member_id, recorded_at DESC, activity_id DESC)
    """,
    """
    CREATE INDEX baios_tenant_club_reporting_idx
        ON baios_tenant_club_activities (tenant_id, recorded_at)
    """,
    """
    CREATE TABLE baios_tenant_club_consent (
        tenant_id uuid NOT NULL,
        operation_id uuid NOT NULL,
        member_id uuid NOT NULL,
        actor_id uuid NOT NULL,
        request_id uuid NOT NULL,
        purpose text NOT NULL CHECK (purpose = 'club_membership'),
        policy_version text NOT NULL CHECK (policy_version = 'sandbox-v1'),
        decision text NOT NULL CHECK (decision IN ('granted', 'withdrawn')),
        sequence bigint GENERATED ALWAYS AS IDENTITY,
        recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY (tenant_id, operation_id),
        FOREIGN KEY (tenant_id, member_id)
            REFERENCES baios_tenant_club_members (tenant_id, member_id)
    )
    """,
    """
    CREATE INDEX baios_tenant_club_consent_latest
        ON baios_tenant_club_consent (tenant_id, member_id, sequence DESC)
    """,
    """
    CREATE TABLE baios_tenant_club_deletion_requests (
        tenant_id uuid NOT NULL,
        operation_id uuid NOT NULL,
        member_id uuid NOT NULL,
        actor_id uuid NOT NULL,
        request_id uuid NOT NULL,
        status text NOT NULL CHECK (status IN ('pending_owner_policy', 'completed')),
        recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        completed_at timestamptz,
        completed_by uuid,
        PRIMARY KEY (tenant_id, operation_id),
        FOREIGN KEY (tenant_id, member_id)
            REFERENCES baios_tenant_club_members (tenant_id, member_id)
    )
    """,
    """
    CREATE INDEX baios_tenant_club_deletion_requests_member_idx
        ON baios_tenant_club_deletion_requests (tenant_id, member_id, recorded_at DESC)
    """,
    """
    ALTER TABLE baios_tenant_outbox
        ADD COLUMN request_id uuid,
        ADD COLUMN payload jsonb NOT NULL DEFAULT '{}'::jsonb,
        ADD COLUMN created_at timestamptz
    """,
)


def tenant_club_schema_is_ready(cursor) -> bool:
    """Resolve required scoped relations without reading business rows."""
    cursor.execute(
        """
        SELECT r.tenant_id, r.resource_id, r.payload,
               o.tenant_id, o.message_id, o.resource_id, o.event_type,
               o.request_id, o.payload, o.created_at,
               a.tenant_id, a.request_id, a.actor_id, a.action, a.recorded_at,
               m.tenant_id, m.member_id, m.mobile, m.first_name, m.joined_at, m.anonymized_at,
               act.tenant_id, act.activity_id, act.member_id, act.kind, act.recorded_at,
               c.tenant_id, c.operation_id, c.member_id, c.actor_id, c.request_id,
               c.purpose, c.policy_version, c.decision, c.sequence, c.recorded_at,
               d.tenant_id, d.operation_id, d.member_id, d.actor_id, d.request_id,
               d.status, d.recorded_at, d.completed_at, d.completed_by
          FROM baios_tenant_resources AS r
          CROSS JOIN baios_tenant_outbox AS o
          CROSS JOIN baios_tenant_audit AS a
          CROSS JOIN baios_tenant_club_members AS m
          CROSS JOIN baios_tenant_club_activities AS act
          CROSS JOIN baios_tenant_club_consent AS c
          CROSS JOIN baios_tenant_club_deletion_requests AS d
         LIMIT 0
        """
    )
    # PostgreSQL wire type OIDs for built-in types, in projection order.
    types = {"uuid": 2950, "jsonb": 3802, "text": 25, "timestamptz": 1184, "bigint": 20}
    expected = (
        "uuid", "uuid", "jsonb",  # resources
        "uuid", "uuid", "uuid", "text", "uuid", "jsonb", "timestamptz",  # outbox
        "uuid", "uuid", "uuid", "text", "timestamptz",  # audit
        "uuid", "uuid", "text", "text", "timestamptz", "timestamptz",  # members
        "uuid", "uuid", "uuid", "text", "timestamptz",  # activities
        "uuid", "uuid", "uuid", "uuid", "uuid", "text", "text", "text", "bigint", "timestamptz",  # consent
        "uuid", "uuid", "uuid", "uuid", "uuid", "text", "timestamptz", "timestamptz", "uuid",  # deletion requests
    )
    return tuple(column.type_code for column in cursor.description) == tuple(types[k] for k in expected)


def create_tenant_club_schema(session):
    if not session.is_active():
        raise RuntimeError("Tenant Club migrations require an active transaction")
    with session.cursor() as cursor:
        for statement in _SCHEMA:
            cursor.execute(statement)


def upgrade_tenant_club_schema(session):
    """Upgrade known legacy tenant schema under caller-owned migration lock.

    Adds the consent ledger and deletion-request register when missing, and
    idempotently adds anonymization/completion columns without modifying or
    deleting existing member rows or inferring consent.
    """
    if not session.is_active():
        raise RuntimeError("Active migration transaction required")
    additions = (
        ("baios_tenant_club_consent", (
            "CREATE TABLE baios_tenant_club_consent",
            "CREATE INDEX baios_tenant_club_consent_latest",
        )),
        ("baios_tenant_club_deletion_requests", (
            "CREATE TABLE baios_tenant_club_deletion_requests",
            "CREATE INDEX baios_tenant_club_deletion_requests_member_idx",
        )),
    )
    with session.cursor() as cursor:
        cursor.execute("LOCK TABLE baios_tenant_club_members IN ACCESS EXCLUSIVE MODE")
        for table, markers in additions:
            cursor.execute(
                "SELECT to_regclass(format('%%I.%%I', current_schema(), %s::text)) AS relation",
                (table,),
            )
            if cursor.fetchone()["relation"] is None:
                for statement in _SCHEMA:
                    if any(marker in statement for marker in markers):
                        cursor.execute(statement)
        cursor.execute(
            "ALTER TABLE baios_tenant_club_members ALTER COLUMN mobile DROP NOT NULL"
        )
        cursor.execute(
            "ALTER TABLE baios_tenant_club_members ADD COLUMN IF NOT EXISTS anonymized_at timestamptz"
        )
        cursor.execute(
            "ALTER TABLE baios_tenant_club_deletion_requests ADD COLUMN IF NOT EXISTS completed_at timestamptz"
        )
        cursor.execute(
            "ALTER TABLE baios_tenant_club_deletion_requests ADD COLUMN IF NOT EXISTS completed_by uuid"
        )
        cursor.execute(
            """
            SELECT con.conname AS name, pg_get_constraintdef(con.oid) AS definition
              FROM pg_constraint AS con
             WHERE con.conrelid = to_regclass(format('%I.baios_tenant_club_deletion_requests', current_schema()))
               AND con.contype = 'c'
               AND pg_get_constraintdef(con.oid) LIKE '%status%'
            """
        )
        constraints = cursor.fetchall()
        has_completed_check = any("'completed'" in row["definition"] for row in constraints)
        if not has_completed_check:
            for row in constraints:
                cursor.execute(
                    sql.SQL("ALTER TABLE baios_tenant_club_deletion_requests DROP CONSTRAINT {}").format(
                        sql.Identifier(row["name"])
                    )
                )
            cursor.execute(
                """
                ALTER TABLE baios_tenant_club_deletion_requests
                    ADD CONSTRAINT baios_tenant_club_deletion_requests_status_check
                    CHECK (status IN ('pending_owner_policy', 'completed'))
                """
            )


def upgrade_tenant_consent_schema(session):
    """Backward-compatible name for :func:`upgrade_tenant_club_schema`."""
    upgrade_tenant_club_schema(session)


# Read the decision and the protected row within the same SQL snapshot.
# A missing decision (legacy membership) is not permission to disclose.
_CURRENT_MEMBERSHIP = """
    AND (
        SELECT c.decision FROM baios_tenant_club_consent AS c
        WHERE c.tenant_id = item.tenant_id AND c.member_id = item.member_id
          AND c.purpose = 'club_membership' AND c.policy_version = 'sandbox-v1'
        ORDER BY c.sequence DESC LIMIT 1
    ) = 'granted'
"""


class PostgresTenantClubRepository:
    def __init__(self, session, context):
        self.session = session
        self.scope = PostgresTenantRepository(session, context)
        self.tenant_id = context.tenant_id

    def insert_member(self, member):
        if not self.session.is_active():
            raise RuntimeError("Tenant enrollment requires an active transaction")
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO baios_tenant_club_members (tenant_id, member_id, mobile, first_name, joined_at)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (tenant_id, mobile) DO NOTHING
                """,
                (self.tenant_id, member.member_id, member.mobile, member.first_name, member.joined_at),
            )
            if cursor.rowcount:
                self.scope.insert_resource(TenantResourceKey(self.tenant_id, member.member_id), {"kind": "club_member"})
                return member
        # Re-enrollment must find the original member before a fresh grant.
        return self._find_member(member.mobile, enrolling=True)

    def get_by_mobile(self, mobile):
        return self._find_member(mobile, enrolling=False)

    def _find_member(self, mobile, *, enrolling):
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT member_id, mobile, first_name, joined_at
                FROM baios_tenant_club_members AS item WHERE tenant_id = %s AND mobile = %s
                """ + ("" if enrolling else _CURRENT_MEMBERSHIP),
                (self.tenant_id, mobile),
            )
            row = cursor.fetchone()
        if row is None:
            return None
        row["joined_at"] = row["joined_at"].astimezone(UTC)
        return Member(**row)

    def member_exists(self, member_id):
        with self.session.cursor() as cursor:
            cursor.execute(
                "SELECT 1 FROM baios_tenant_club_members WHERE tenant_id = %s AND member_id = %s",
                (self.tenant_id, member_id),
            )
            return cursor.fetchone() is not None

    def insert_activity(self, activity):
        if not self.session.is_active():
            raise RuntimeError("Tenant activity requires an active transaction")
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO baios_tenant_club_activities (tenant_id, activity_id, member_id, kind, recorded_at)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (tenant_id, activity_id) DO NOTHING
                """,
                (self.tenant_id, activity.activity_id, activity.member_id, activity.kind, activity.recorded_at),
            )
            if cursor.rowcount:
                return True, activity
            cursor.execute(
                """
                SELECT activity_id, member_id, kind, recorded_at
                FROM baios_tenant_club_activities WHERE tenant_id = %s AND activity_id = %s
                """,
                (self.tenant_id, activity.activity_id),
            )
            return False, _activity_from_row(cursor.fetchone())

    def list_activities(self, member_id, *, limit, offset):
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT activity_id, member_id, kind, recorded_at
                FROM baios_tenant_club_activities AS item WHERE tenant_id = %s AND member_id = %s
                """ + _CURRENT_MEMBERSHIP + """
                ORDER BY recorded_at DESC, activity_id DESC
                LIMIT %s OFFSET %s
                """,
                (self.tenant_id, member_id, limit, offset),
            )
            return [_activity_from_row(row) for row in cursor]


    def report(self, starts_at, ends_at):
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    (SELECT count(*) FROM baios_tenant_club_members
                     WHERE tenant_id = %(tenant)s AND joined_at >= %(start)s AND joined_at < %(end)s) AS new_members,
                    count(*) FILTER (WHERE activity.kind = 'purchase') AS purchases,
                    count(*) FILTER (WHERE activity.kind = 'visit') AS visits,
                    count(DISTINCT activity.member_id) FILTER (WHERE EXISTS (
                        SELECT 1 FROM baios_tenant_club_activities AS earlier
                        WHERE earlier.tenant_id = activity.tenant_id AND earlier.member_id = activity.member_id
                          AND earlier.recorded_at < date_trunc('day', activity.recorded_at, 'Asia/Tehran')
                    )) AS returning_members
                FROM baios_tenant_club_activities AS activity
                WHERE activity.tenant_id = %(tenant)s AND activity.recorded_at >= %(start)s
                  AND activity.recorded_at < %(end)s
                """,
                {"tenant": self.tenant_id, "start": starts_at, "end": ends_at},
            )
            return ClubReport(**cursor.fetchone())

    def reports(self, *periods):
        if not periods:
            return []
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT summary.*
                FROM unnest(%s::timestamptz[], %s::timestamptz[])
                    WITH ORDINALITY AS period(starts_at, ends_at, period_number)
                CROSS JOIN LATERAL (
                    SELECT
                        (SELECT count(*) FROM baios_tenant_club_members
                         WHERE tenant_id = %s AND joined_at >= period.starts_at AND joined_at < period.ends_at) AS new_members,
                        count(*) FILTER (WHERE activity.kind = 'purchase') AS purchases,
                        count(*) FILTER (WHERE activity.kind = 'visit') AS visits,
                        count(DISTINCT activity.member_id) FILTER (WHERE EXISTS (
                            SELECT 1 FROM baios_tenant_club_activities AS earlier
                            WHERE earlier.tenant_id = activity.tenant_id AND earlier.member_id = activity.member_id
                              AND earlier.recorded_at < date_trunc('day', activity.recorded_at, 'Asia/Tehran')
                        )) AS returning_members
                    FROM baios_tenant_club_activities AS activity
                    WHERE activity.tenant_id = %s AND activity.recorded_at >= period.starts_at
                      AND activity.recorded_at < period.ends_at
                ) AS summary
                ORDER BY period.period_number
                """,
                (
                    [start for start, _ in periods],
                    [end for _, end in periods],
                    self.tenant_id,
                    self.tenant_id,
                ),
            )
            return [ClubReport(**row) for row in cursor]


class TenantClubOutbox:
    def __init__(self, scope, tenant_id):
        self.scope = scope
        self.tenant_id = tenant_id

    def save(self, message):
        self.scope.add_event_envelope(
            TenantResourceKey(self.tenant_id, UUID(message.payload["member_id"])),
            UUID(message.message_id), message.event_type, message.request_id, message.payload, message.created_at,
        )
