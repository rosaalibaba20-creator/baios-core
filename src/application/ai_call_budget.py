"""Adapter for a durable AI provider-attempt cap, separate from mission executions.

No model, secret, token price, external request or billing is created here.
A call is charged before invoking a provider, including a failed attempt.
"""

from uuid import UUID, uuid4

from application.budget_ledger import (
    AI_CALL_SCOPE,
    STATUS_RESERVED,
    BudgetLedger,
    BudgetLedgerUnavailable,
)


class DurableAICallGuard:
    def __init__(self, ledger: BudgetLedger):
        self.ledger = ledger

    def __call__(self, tenant_id: UUID | None, request_id: UUID, limit: int, window_seconds: int) -> str | None:
        if not isinstance(tenant_id, UUID) or tenant_id.int == 0:
            return "budget_tenant_required"
        if limit <= 0:
            return "budget_exhausted"
        # Unique per attempt, not per request ID: a retried provider call really
        # does consume another slot; request_id is kept only for traceability.
        key = f"ai-call:{uuid4()}"
        try:
            reservation = self.ledger.reserve(
                tenant_id=tenant_id, scope=AI_CALL_SCOPE, idempotency_key=key,
                limit=limit, window_seconds=window_seconds, request_id=request_id,
            )
            if reservation is None or reservation.status != STATUS_RESERVED:
                return "budget_exhausted"
            if not self.ledger.commit(tenant_id=tenant_id, scope=AI_CALL_SCOPE, idempotency_key=key):
                return "budget_unavailable"
        except (BudgetLedgerUnavailable, ValueError):
            return "budget_unavailable"
        return None
