"""PostgreSQL transactional budget ledger (dev task 001).

Each reservation is one row in ``baios_budget_ledger`` (migration 10).
``reserve`` runs inside a single transaction guarded by a transactional
advisory lock on ``(tenant_id, scope)``, so concurrent runner processes
cannot collectively exceed the cap and a process restart cannot reset the
counter. All timestamps are UTC; when the caller does not pass ``now`` the
database clock (``clock_timestamp()``) is the reference, per the spec.

Session handling follows the existing ``PostgresSession`` pattern. Every
ledger operation must own an independent transaction: joining a caller's
unit of work is rejected because a worker could otherwise start a handler
before the reservation has committed, then roll back its budget charge.
Read Committed ensures the count after the advisory lock sees the last
worker's commit even when the connection default uses a stricter snapshot.

Any database error is raised as :class:`BudgetLedgerUnavailable` so callers
fail closed and do not execute.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Protocol
from uuid import UUID, uuid4

from psycopg import Error

from application.budget_ledger import (
    STATUS_COMMITTED,
    STATUS_REFUNDED,
    STATUS_RESERVED,
    BudgetLedgerUnavailable,
    BudgetReservation,
    validate_reserve_request,
)


class _PostgresSession(Protocol):
    """Structural subset of ``infrastructure.database.postgres.PostgresSession``."""

    def is_active(self) -> bool: ...

    def begin(self) -> None: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...

    def cursor(self): ...


_SELECT_BY_KEY = """
    SELECT ledger_id, tenant_id, scope, subject_id, idempotency_key, status,
           reserved_at, expires_at, request_id
    FROM baios_budget_ledger
    WHERE tenant_id = %s AND scope = %s AND idempotency_key = %s
"""

_COUNT_ACTIVE = """
    SELECT count(*) AS active
    FROM baios_budget_ledger
    WHERE tenant_id = %s AND scope = %s
      AND status IN ('reserved', 'committed')
      AND expires_at > %s
"""

_INSERT_RESERVATION = """
    INSERT INTO baios_budget_ledger
        (ledger_id, tenant_id, scope, subject_id, idempotency_key, status,
         reserved_at, expires_at, request_id)
    VALUES (%s, %s, %s, %s, %s, 'reserved', %s, %s, %s)
    ON CONFLICT (tenant_id, scope, idempotency_key) DO NOTHING
    RETURNING ledger_id, tenant_id, scope, subject_id, idempotency_key, status,
              reserved_at, expires_at, request_id
"""

_TRANSITION = """
    UPDATE baios_budget_ledger
    SET status = %s
    WHERE tenant_id = %s AND scope = %s AND idempotency_key = %s
      AND status = 'reserved'
    RETURNING ledger_id
"""


def _to_reservation(row: dict) -> BudgetReservation:
    return BudgetReservation(
        ledger_id=row["ledger_id"],
        tenant_id=row["tenant_id"],
        scope=row["scope"],
        subject_id=row["subject_id"],
        idempotency_key=row["idempotency_key"],
        status=row["status"],
        reserved_at=row["reserved_at"],
        expires_at=row["expires_at"],
        request_id=row["request_id"],
    )


class PostgresBudgetLedger:
    """Durable budget ledger; see module docstring for transaction rules."""

    def __init__(self, session: _PostgresSession) -> None:
        self.session = session

    def reserve(
        self,
        *,
        tenant_id: UUID,
        scope: str,
        idempotency_key: str,
        limit: int,
        window_seconds: int,
        subject_id: UUID | None = None,
        request_id: UUID | None = None,
        now: datetime | None = None,
    ) -> BudgetReservation | None:
        moment = validate_reserve_request(
            tenant_id=tenant_id,
            scope=scope,
            idempotency_key=idempotency_key,
            limit=limit,
            window_seconds=window_seconds,
            now=now,
        )
        return self._run_in_transaction(
            lambda cursor: self._reserve_locked(
                cursor,
                tenant_id=tenant_id,
                scope=scope,
                idempotency_key=idempotency_key,
                limit=limit,
                window_seconds=window_seconds,
                subject_id=subject_id,
                request_id=request_id,
                moment=moment,
            )
        )

    def commit(self, *, tenant_id: UUID, scope: str, idempotency_key: str) -> bool:
        return self._transition(
            tenant_id=tenant_id,
            scope=scope,
            idempotency_key=idempotency_key,
            target=STATUS_COMMITTED,
        )

    def refund(self, *, tenant_id: UUID, scope: str, idempotency_key: str) -> bool:
        return self._transition(
            tenant_id=tenant_id,
            scope=scope,
            idempotency_key=idempotency_key,
            target=STATUS_REFUNDED,
        )

    # -- internals ---------------------------------------------------------

    def _reserve_locked(
        self,
        cursor,
        *,
        tenant_id: UUID,
        scope: str,
        idempotency_key: str,
        limit: int,
        window_seconds: int,
        subject_id: UUID | None,
        request_id: UUID | None,
        moment: datetime | None,
    ) -> BudgetReservation | None:
        # Serialize reservers for this tenant+scope across all processes.
        cursor.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
            (f"{tenant_id}:{scope}",),
        )
        if moment is None:
            cursor.execute("SELECT clock_timestamp() AS now")
            moment = cursor.fetchone()["now"]

        cursor.execute(_SELECT_BY_KEY, (tenant_id, scope, idempotency_key))
        existing = cursor.fetchone()
        if existing is not None:
            return _to_reservation(existing)

        cursor.execute(_COUNT_ACTIVE, (tenant_id, scope, moment))
        if cursor.fetchone()["active"] >= limit:
            return None

        cursor.execute(
            _INSERT_RESERVATION,
            (
                uuid4(),
                tenant_id,
                scope,
                subject_id,
                idempotency_key,
                moment,
                moment + timedelta(seconds=window_seconds),
                request_id,
            ),
        )
        inserted = cursor.fetchone()
        if inserted is not None:
            return _to_reservation(inserted)
        # Lost a race against a writer that bypassed the advisory lock;
        # return the row that won instead of consuming a second slot.
        cursor.execute(_SELECT_BY_KEY, (tenant_id, scope, idempotency_key))
        row = cursor.fetchone()
        return _to_reservation(row) if row is not None else None

    def _transition(
        self, *, tenant_id: UUID, scope: str, idempotency_key: str, target: str
    ) -> bool:
        def work(cursor) -> bool:
            cursor.execute(_TRANSITION, (target, tenant_id, scope, idempotency_key))
            if cursor.fetchone() is not None:
                return True
            cursor.execute(_SELECT_BY_KEY, (tenant_id, scope, idempotency_key))
            row = cursor.fetchone()
            # Idempotent repeat of the same transition counts as success;
            # refund-after-commit and commit-after-refund do not.
            return row is not None and row["status"] == target

        return self._run_in_transaction(work)

    def _run_in_transaction(self, work):
        """Run ``work(cursor)`` transactionally; fail closed on DB errors."""
        if self.session.is_active():
            raise BudgetLedgerUnavailable("budget ledger requires an independent transaction")
        try:
            self.session.begin()
            with self.session.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
                cursor.execute("SET LOCAL lock_timeout = '5s'")
                cursor.execute("SET LOCAL statement_timeout = '10s'")
                result = work(cursor)
            self.session.commit()
            return result
        except BaseException as exc:
            # A failed commit can leave a session active. Never reuse that
            # transaction as if the reservation had durably persisted.
            if self.session.is_active():
                try:
                    self.session.rollback()
                except Exception:
                    exc.add_note("budget ledger rollback failed")
            if isinstance(exc, Error):
                raise BudgetLedgerUnavailable("budget ledger database unavailable") from exc
            raise
