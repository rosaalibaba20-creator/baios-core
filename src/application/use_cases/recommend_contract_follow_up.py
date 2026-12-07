from dataclasses import dataclass
from datetime import date
from typing import Literal
from uuid import UUID

from core.ai_gateway import AIGateway, AIGatewayResult, AIRequest
from domains.contracts.entities.contract import Contract


FollowUp = Literal["check_dates", "prepare_start", "review_renewal", "review_expiry", "monitor"]
FollowUpReason = Literal[
    "invalid_date",
    "reversed_date_range",
    "start_in_future",
    "end_in_past",
    "within_renewal_window",
    "outside_renewal_window",
]
_RENEWAL_WINDOW_DAYS = 30


@dataclass(frozen=True)
class FollowUpDecision:
    recommendation: FollowUp
    reason: FollowUpReason
    days_until_end: int | None = None


def recommend_contract_follow_up(contract: Contract, *, as_of: date) -> FollowUp:
    return assess_contract_follow_up(contract, as_of=as_of).recommendation


def assess_contract_follow_up(contract: Contract, *, as_of: date) -> FollowUpDecision:
    """Explain a recommendation from stored contract dates without changing state."""
    start_value, end_value = str(contract.start_date), str(contract.end_date)
    try:
        start, end = date.fromisoformat(start_value), date.fromisoformat(end_value)
    except ValueError:
        return FollowUpDecision("check_dates", "invalid_date")

    if start.isoformat() != start_value or end.isoformat() != end_value:
        return FollowUpDecision("check_dates", "invalid_date")
    if end < start:
        return FollowUpDecision("check_dates", "reversed_date_range")

    days_until_end = (end - as_of).days
    if as_of < start:
        return FollowUpDecision("prepare_start", "start_in_future", days_until_end)
    if days_until_end < 0:
        return FollowUpDecision("review_expiry", "end_in_past", days_until_end)
    if days_until_end <= _RENEWAL_WINDOW_DAYS:
        return FollowUpDecision("review_renewal", "within_renewal_window", days_until_end)
    return FollowUpDecision("monitor", "outside_renewal_window", days_until_end)


def assess_contract_follow_up_via_gateway(
    contract: Contract,
    *,
    as_of: date,
    gateway: AIGateway,
    request_id: UUID,
    actor_id: str | None,
    tenant_id: UUID | None = None,
) -> AIGatewayResult[FollowUpDecision]:
    """Compute a read-only A1 contract assessment and route it through the AI Gateway."""
    decision = assess_contract_follow_up(contract, as_of=as_of)
    context = {
        "as_of": as_of.isoformat(),
        "recommendation": decision.recommendation,
        "reason": decision.reason,
        "days_until_end": decision.days_until_end,
    }
    return gateway.execute(
        AIRequest(
            task="contract_follow_up",
            request_id=request_id,
            actor_id=actor_id,
            tenant_id=tenant_id,
            context=context,
            fallback=lambda: decision,
            deterministic_explanation=decision.reason,
        )
    )
