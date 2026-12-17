"""Unit tests for the budget ledger port semantics (dev task 001).

These cover the in-memory implementation, which must mirror the
PostgreSQL ledger's semantics. Durability, restart survival, and
multi-process concurrency can only be proven against real PostgreSQL
in CI (marker: postgres) and are listed in the PR acceptance checklist.
"""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from application.budget_ledger import (
    MISSION_EXECUTION_SCOPE,
    STATUS_REFUNDED,
    STATUS_RESERVED,
    InMemoryBudgetLedger,
)

NOW = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
TENANT = uuid4()
OTHER_TENANT = uuid4()


def reserve(ledger, *, key, tenant=TENANT, limit=2, window=3600, now=NOW):
    return ledger.reserve(
        tenant_id=tenant,
        scope=MISSION_EXECUTION_SCOPE,
        idempotency_key=key,
        limit=limit,
        window_seconds=window,
        now=now,
    )


def test_reserve_holds_slot_until_window_cap():
    ledger = InMemoryBudgetLedger()
    first = reserve(ledger, key="exec-1")
    second = reserve(ledger, key="exec-2")
    third = reserve(ledger, key="exec-3")

    assert first is not None and first.status == STATUS_RESERVED
    assert second is not None
    assert third is None


def test_refund_frees_slot():
    ledger = InMemoryBudgetLedger()
    reserve(ledger, key="exec-1", limit=1)
    assert reserve(ledger, key="exec-2", limit=1) is None

    assert ledger.refund(
        tenant_id=TENANT, scope=MISSION_EXECUTION_SCOPE, idempotency_key="exec-1"
    )
    assert reserve(ledger, key="exec-2", limit=1) is not None


def test_commit_does_not_free_slot():
    ledger = InMemoryBudgetLedger()
    reserve(ledger, key="exec-1", limit=1)

    assert ledger.commit(
        tenant_id=TENANT, scope=MISSION_EXECUTION_SCOPE, idempotency_key="exec-1"
    )
    assert reserve(ledger, key="exec-2", limit=1) is None
    # Refund after commit must not release the spent slot.
    assert not ledger.refund(
        tenant_id=TENANT, scope=MISSION_EXECUTION_SCOPE, idempotency_key="exec-1"
    )
    assert reserve(ledger, key="exec-2", limit=1) is None


def test_idempotent_reserve_returns_same_reservation():
    ledger = InMemoryBudgetLedger()
    first = reserve(ledger, key="exec-1", limit=1)
    again = reserve(ledger, key="exec-1", limit=1)

    assert again is not None
    assert again.ledger_id == first.ledger_id
    # The retry did not consume a second slot.
    assert reserve(ledger, key="exec-2", limit=1) is None


def test_tenant_isolation():
    ledger = InMemoryBudgetLedger()
    reserve(ledger, key="exec-1", limit=1)

    assert reserve(ledger, key="exec-1", tenant=OTHER_TENANT, limit=1) is not None
    assert reserve(ledger, key="exec-2", limit=1) is None


def test_scope_isolation():
    ledger = InMemoryBudgetLedger()
    reserve(ledger, key="exec-1", limit=1)

    other_scope = ledger.reserve(
        tenant_id=TENANT,
        scope="ai_call",
        idempotency_key="exec-1",
        limit=1,
        window_seconds=3600,
        now=NOW,
    )
    assert other_scope is not None


def test_expired_reservation_stops_counting():
    ledger = InMemoryBudgetLedger()
    reserve(ledger, key="exec-1", limit=1, window=60)
    later = NOW + timedelta(seconds=61)

    assert reserve(ledger, key="exec-2", limit=1, window=60, now=later) is not None


def test_commit_and_refund_are_idempotent_and_report_unknown_keys():
    ledger = InMemoryBudgetLedger()
    reserve(ledger, key="exec-1")

    assert ledger.commit(
        tenant_id=TENANT, scope=MISSION_EXECUTION_SCOPE, idempotency_key="exec-1"
    )
    assert ledger.commit(
        tenant_id=TENANT, scope=MISSION_EXECUTION_SCOPE, idempotency_key="exec-1"
    )
    assert not ledger.refund(
        tenant_id=TENANT, scope=MISSION_EXECUTION_SCOPE, idempotency_key="missing"
    )


def test_refunded_reservation_keeps_status_on_idempotent_retry():
    ledger = InMemoryBudgetLedger()
    reserve(ledger, key="exec-1", limit=1)
    ledger.refund(
        tenant_id=TENANT, scope=MISSION_EXECUTION_SCOPE, idempotency_key="exec-1"
    )

    again = reserve(ledger, key="exec-1", limit=1)
    assert again is not None and again.status == STATUS_REFUNDED
    assert not again.is_active


def test_invalid_inputs_are_rejected():
    ledger = InMemoryBudgetLedger()
    with pytest.raises(ValueError):
        reserve(ledger, key="exec-1", limit=0)
    with pytest.raises(ValueError):
        ledger.reserve(
            tenant_id=TENANT,
            scope="Bad Scope",
            idempotency_key="exec-1",
            limit=1,
            window_seconds=60,
            now=NOW,
        )
    with pytest.raises(ValueError):
        ledger.reserve(
            tenant_id=TENANT,
            scope=MISSION_EXECUTION_SCOPE,
            idempotency_key="exec-1",
            limit=1,
            window_seconds=60,
            now=datetime(2026, 12, 17, 12, 0),  # naive datetime
        )
