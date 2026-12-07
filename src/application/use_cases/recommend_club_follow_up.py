from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from application.use_cases.customer_club import CustomerClub
from core.ai_gateway import AIGateway, AIGatewayResult, AIRequest


ClubRecommendationReason = Literal[
    "insufficient_activity", "fewer_returning_members", "no_decline_in_returning_members",
]


@dataclass(frozen=True)
class ClubFollowUpRecommendation:
    from_date: date
    to_date: date
    previous_from_date: date
    previous_to_date: date
    returning_members: int
    previous_returning_members: int
    reason: ClubRecommendationReason


def recommend_club_follow_up(
    club: CustomerClub, from_date: date, to_date: date,
) -> ClubFollowUpRecommendation:
    days = (to_date - from_date).days + 1
    if days < 1 or days >= from_date.toordinal() or to_date == date.max:
        raise ValueError("Invalid report comparison dates")

    previous_from = from_date - timedelta(days=days)
    previous_to = from_date - timedelta(days=1)
    current = club.report(from_date, to_date)
    previous = club.report(previous_from, previous_to)
    if current.purchases + current.visits == 0 or previous.purchases + previous.visits == 0:
        reason = "insufficient_activity"
    elif current.returning_members < previous.returning_members:
        reason = "fewer_returning_members"
    else:
        reason = "no_decline_in_returning_members"
    return ClubFollowUpRecommendation(
        from_date, to_date, previous_from, previous_to,
        current.returning_members, previous.returning_members, reason,
    )


def recommend_club_follow_up_via_gateway(
    club: CustomerClub,
    from_date: date,
    to_date: date,
    *,
    gateway: AIGateway,
    request_id: UUID,
    actor_id: str | None,
    tenant_id: UUID | None = None,
) -> AIGatewayResult[ClubFollowUpRecommendation]:
    """Compute a read-only A1 club recommendation and route it through the AI Gateway."""
    recommendation = recommend_club_follow_up(club, from_date, to_date)
    context = {
        "from_date": recommendation.from_date.isoformat(),
        "to_date": recommendation.to_date.isoformat(),
        "previous_from_date": recommendation.previous_from_date.isoformat(),
        "previous_to_date": recommendation.previous_to_date.isoformat(),
        "returning_members": recommendation.returning_members,
        "previous_returning_members": recommendation.previous_returning_members,
        "reason": recommendation.reason,
    }
    return gateway.execute(
        AIRequest(
            task="club_follow_up",
            request_id=request_id,
            actor_id=actor_id,
            tenant_id=tenant_id,
            context=context,
            fallback=lambda: recommendation,
            deterministic_explanation=recommendation.reason,
        )
    )
