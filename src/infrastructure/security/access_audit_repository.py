from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from infrastructure.database.memory_store import InMemoryStore


@dataclass(frozen=True)
class AccessDecision:
    request_id: UUID
    action: str
    actor_role: str | None
    decision: str
    occurred_at: datetime
    actor_id: str | None = None
    actor_kind: str | None = None
    http_status: int | None = None


class InMemoryAccessAuditRepository:
    def __init__(self, store=None):
        self.store = store if store is not None else InMemoryStore()

    def record(self, decision: AccessDecision) -> None:
        with self.store.table("access_audit") as records:
            records[decision.request_id] = decision

    def record_outcome(self, request_id: UUID, http_status: int) -> None:
        with self.store.table("access_audit") as records:
            record = records.get(request_id)
            if record and record.decision == "allowed" and record.http_status is None:
                records[request_id] = replace(record, http_status=http_status)

    def get_by_request_id(self, request_id: UUID) -> AccessDecision | None:
        with self.store.table("access_audit") as records:
            return records.get(request_id)


class PostgresAccessAuditRepository:
    def __init__(self, session):
        self.session = session

    def record(self, decision: AccessDecision) -> None:
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO baios_access_audit
                    (request_id, action, actor_role, decision, occurred_at, actor_id, actor_kind)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    decision.request_id,
                    decision.action,
                    decision.actor_role,
                    decision.decision,
                    decision.occurred_at,
                    decision.actor_id,
                    decision.actor_kind,
                ),
            )

    def record_outcome(self, request_id: UUID, http_status: int) -> None:
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                UPDATE baios_access_audit SET http_status = %s
                WHERE request_id = %s AND decision = 'allowed' AND http_status IS NULL
                """,
                (http_status, request_id),
            )

    def get_by_request_id(self, request_id: UUID) -> AccessDecision | None:
        open_cursor = (
            self.session.cursor if self.session.is_active() else self.session.connection.probe_cursor
        )
        with open_cursor() as cursor:
            cursor.execute(
                """
                SELECT request_id, action, actor_role, decision, occurred_at,
                       actor_id, actor_kind, http_status
                FROM baios_access_audit
                WHERE request_id = %s
                """,
                (request_id,),
            )
            row = cursor.fetchone()
        return AccessDecision(**row) if row is not None else None
