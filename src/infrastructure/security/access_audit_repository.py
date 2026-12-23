from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from uuid import UUID

from infrastructure.database.memory_store import InMemoryStore

AUDIT_RETENTION_DAYS = 365


def _retention_cutoff(retention_days: int, as_of: datetime | None) -> datetime:
    if type(retention_days) is not int or retention_days < 1:
        raise ValueError("retention_days must be a positive integer")
    if as_of is not None:
        if not isinstance(as_of, datetime) or as_of.tzinfo is None:
            raise ValueError("as_of must be timezone-aware")
        now = as_of.astimezone(UTC)
    else:
        now = datetime.now(UTC)
    return now - timedelta(days=retention_days)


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

    def purge_expired(
        self,
        *,
        retention_days: int = AUDIT_RETENTION_DAYS,
        as_of: datetime | None = None,
        apply: bool = False,
    ) -> dict[str, object]:
        cutoff = _retention_cutoff(retention_days, as_of)
        with self.store.table("access_audit") as records:
            expired_keys = [
                key for key, record in records.items() if record.occurred_at < cutoff
            ]
            if apply:
                for key in expired_keys:
                    del records[key]
                deleted = len(expired_keys)
            else:
                deleted = 0
        return {
            "cutoff": cutoff,
            "retention_days": retention_days,
            "expired_count": len(expired_keys),
            "deleted_count": deleted,
            "dry_run": not apply,
        }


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

    def purge_expired(
        self,
        *,
        retention_days: int = AUDIT_RETENTION_DAYS,
        as_of: datetime | None = None,
        apply: bool = False,
    ) -> dict[str, object]:
        """Count or delete access-audit rows older than ``retention_days``.

        Defaults to ``apply=False`` (read-only dry-run). Returns aggregate
        counts only (never request IDs, actor IDs, or action names).
        """
        cutoff = _retention_cutoff(retention_days, as_of)
        if not apply:
            open_cursor = (
                self.session.cursor
                if self.session.is_active()
                else self.session.connection.probe_cursor
            )
            with open_cursor() as cursor:
                cursor.execute(
                    "SELECT count(*) AS total FROM baios_access_audit WHERE occurred_at < %s",
                    (cutoff,),
                )
                expired = cursor.fetchone()["total"]
            return {
                "cutoff": cutoff,
                "retention_days": retention_days,
                "expired_count": expired,
                "deleted_count": 0,
                "dry_run": True,
            }
        with self.session.cursor() as cursor:
            cursor.execute(
                "DELETE FROM baios_access_audit WHERE occurred_at < %s",
                (cutoff,),
            )
            deleted = cursor.rowcount
        return {
            "cutoff": cutoff,
            "retention_days": retention_days,
            "expired_count": deleted,
            "deleted_count": deleted,
            "dry_run": False,
        }
