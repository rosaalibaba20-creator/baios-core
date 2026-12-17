"""Transactional budget ledger port for governed execution caps.

The ledger replaces process-local counters (for example the deque in
``GovernedMissionRunner``) with durable reservations. Semantics are
fail-closed: a caller must treat ``None`` from :meth:`BudgetLedger.reserve`
and any :class:`BudgetLedgerUnavailable` as "do not execute".

Lifecycle of a reservation:

- ``reserve`` holds one slot inside the counting window.
- ``commit`` marks the slot as spent; it keeps counting until expiry.
- ``refund`` releases a slot that was never actually used (for example
  when no mission was ready); it stops counting immediately.
- A reservation stops counting once ``expires_at`` passes, whatever its
  status. Abandoned reservations therefore heal themselves at window end.

Idempotency: reserving again with the same ``(tenant_id, scope,
idempotency_key)`` returns the existing reservation instead of creating a
second record or consuming a second slot. Callers that refunded a slot and
want a fresh one must use a new idempotency key.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from threading import Lock
from typing import Protocol
from uuid import UUID, uuid4

_SCOPE_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_KEY_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")

STATUS_RESERVED = "reserved"
STATUS_COMMITTED = "committed"
STATUS_REFUNDED = "refunded"
_ACTIVE_STATUSES = (STATUS_RESERVED, STATUS_COMMITTED)

MISSION_EXECUTION_SCOPE = "mission_execution"
AI_CALL_SCOPE = "ai_call"


class BudgetLedgerUnavailable(RuntimeError):
    """The ledger backend could not be reached; callers must not execute."""


@dataclass(frozen=True)
class BudgetReservation:
    """One durable budget slot held inside a counting window."""

    ledger_id: UUID
    tenant_id: UUID
    scope: str
    subject_id: UUID | None
    idempotency_key: str
    status: str
    reserved_at: datetime
    expires_at: datetime
    request_id: UUID | None

    @property
    def is_active(self) -> bool:
        """Whether this reservation currently holds a slot."""
        return self.status in _ACTIVE_STATUSES


class BudgetLedger(Protocol):
    """Port for durable, tenant-scoped budget reservations."""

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
        """Hold one slot, or return ``None`` when the window cap is reached.

        Raises :class:`BudgetLedgerUnavailable` when the backend cannot be
        reached; the caller must not execute in that case either.
        """
        ...

    def commit(self, *, tenant_id: UUID, scope: str, idempotency_key: str) -> bool:
        """Mark a reserved slot as spent. Returns False if not committable."""
        ...

    def refund(self, *, tenant_id: UUID, scope: str, idempotency_key: str) -> bool:
        """Release an unused reserved slot. Returns False if not refundable."""
        ...


def validate_reserve_request(
    *,
    tenant_id: UUID,
    scope: str,
    idempotency_key: str,
    limit: int,
    window_seconds: int,
    now: datetime | None,
) -> datetime | None:
    """Validate shared reserve inputs; return ``now`` normalized to UTC."""
    if not isinstance(tenant_id, UUID) or tenant_id.int == 0:
        raise ValueError("tenant_id must be a nonzero UUID")
    if not isinstance(scope, str) or not _SCOPE_PATTERN.match(scope):
        raise ValueError("scope must match ^[a-z][a-z0-9_]{0,63}$")
    if not isinstance(idempotency_key, str) or not _KEY_PATTERN.match(idempotency_key):
        raise ValueError("idempotency_key must be 1-128 safe characters")
    if type(limit) is not int or limit < 1:
        raise ValueError("limit must be a positive int")
    if type(window_seconds) is not int or not (1 <= window_seconds <= 86400):
        raise ValueError("window_seconds must be between 1 and 86400")
    if now is None:
        return None
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    return now.astimezone(UTC)


class InMemoryBudgetLedger:
    """Thread-safe in-memory ledger for unit tests and the memory backend.

    It implements the same semantics as the PostgreSQL ledger but is not
    durable: a process restart forgets every reservation. Production paths
    must use the transactional implementation.
    """

    def __init__(self) -> None:
        self._lock = Lock()
        self._records: dict[tuple[UUID, str, str], BudgetReservation] = {}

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
        ) or datetime.now(UTC)
        key = (tenant_id, scope, idempotency_key)
        with self._lock:
            existing = self._records.get(key)
            if existing is not None:
                return existing
            active = sum(
                1
                for record in self._records.values()
                if record.tenant_id == tenant_id
                and record.scope == scope
                and record.is_active
                and record.expires_at > moment
            )
            if active >= limit:
                return None
            reservation = BudgetReservation(
                ledger_id=uuid4(),
                tenant_id=tenant_id,
                scope=scope,
                subject_id=subject_id,
                idempotency_key=idempotency_key,
                status=STATUS_RESERVED,
                reserved_at=moment,
                expires_at=moment + timedelta(seconds=window_seconds),
                request_id=request_id,
            )
            self._records[key] = reservation
            return reservation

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

    def _transition(
        self, *, tenant_id: UUID, scope: str, idempotency_key: str, target: str
    ) -> bool:
        key = (tenant_id, scope, idempotency_key)
        with self._lock:
            record = self._records.get(key)
            if record is None:
                return False
            if record.status == target:
                return True
            if record.status != STATUS_RESERVED:
                return False
            self._records[key] = replace(record, status=target)
            return True
