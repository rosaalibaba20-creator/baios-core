"""IN-05 experimental projection. Explicit opt-in, not a production migration.

Consumes existing CustomerClub activities using Core's active PostgreSQL UoW.
A purchase activity is NOT a monetary transaction. Money is unknown until an
authorized source supplies it. Tenant context must be provided by trusted
server configuration, never from the event payload or a client claim.
"""
from uuid import UUID


class OutcomeProjection:
    def __init__(self, session, tenant_id):
        tenant = UUID(str(tenant_id))
        if tenant.int == 0:
            raise ValueError("tenant_id must be a non-zero UUID")
        self.session = session
        self.tenant_id = tenant

    def _require_transaction(self):
        if not self.session.is_active():
            raise RuntimeError("IN-05 requires the active Core PostgreSQL transaction")

    def initialize_sandbox(self):
        self._require_transaction()
        with self.session.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS in05_activity (
                    tenant_id uuid NOT NULL, activity_id uuid NOT NULL,
                    event_id text NOT NULL, member_id uuid NOT NULL,
                    kind text NOT NULL CHECK (kind IN ('purchase','visit')),
                    occurred_at timestamptz NOT NULL,
                    PRIMARY KEY (tenant_id, activity_id),
                    UNIQUE (tenant_id, event_id)
                )
            """)

    def consume(self, event):
        self._require_transaction()
        if event.event_type != "ClubActivityRecorded":
            raise ValueError("Unexpected event type")
        if event.kind not in ("purchase", "visit") or not event.event_id:
            raise ValueError("Invalid activity")
        if event.occurred_at.tzinfo is None or event.occurred_at.utcoffset() is None:
            raise ValueError("Expected aware timestamp")
        member = UUID(str(event.member_id))
        activity = UUID(str(event.activity_id))
        if getattr(self,"require_registered_fixture",False):
            from os import environ
            if environ.get("BAIOS_IN05_SYNTHETIC_ONLY")!="1":
                raise PermissionError("Explicit synthetic sandbox mode required")
            with self.session.cursor() as cur:
                cur.execute("SELECT 1 FROM in05_fixture_member WHERE tenant=%s AND member=%s",
                            (self.tenant_id,member))
                if not cur.fetchone():
                    return False
        with self.session.cursor() as cur:
            cur.execute("""
                INSERT INTO in05_activity
                    (tenant_id,activity_id,event_id,member_id,kind,occurred_at)
                VALUES (%s,%s,%s,%s,%s,%s)
                ON CONFLICT DO NOTHING RETURNING activity_id
            """, (self.tenant_id, activity, event.event_id, member, event.kind, event.occurred_at))
            if cur.fetchone() is not None:
                return True
            cur.execute("""
                SELECT activity_id,event_id,member_id,kind,occurred_at
                FROM in05_activity WHERE tenant_id=%s AND
                (activity_id=%s OR event_id=%s)
            """, (self.tenant_id, activity, event.event_id))
            rows = cur.fetchall()
            if len(rows) != 1 or tuple(rows[0][k] for k in
                    ("activity_id","event_id","member_id","kind","occurred_at")) != (
                    activity,event.event_id,member,event.kind,event.occurred_at):
                raise ValueError("Conflicting activity replay")
            return False

    def coverage(self):
        with self.session.cursor() as cur:
            cur.execute("""
                SELECT count(*) AS activities,
                    count(*) FILTER (WHERE kind='purchase') AS purchases
                FROM in05_activity WHERE tenant_id=%s
            """, (self.tenant_id,))
            row = cur.fetchone()
        return {"activities": row["activities"], "purchases": row["purchases"],
                "economic_status": "INCONCLUSIVE",
                "incremental_net_profit": None}
