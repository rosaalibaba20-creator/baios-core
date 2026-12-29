from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from application.use_cases.customer_club import CustomerClub
from core.ai_gateway import AIGateway, AIGatewayResult, AIRequest


ClubRecommendationReason = Literal[
    "insufficient_activity", "fewer_returning_members", "no_decline_in_returning_members",
]

# Small-count suppression at the external model boundary. Exact aggregate
# counts of 1..4 returning members can be attributable to identifiable
# people in a small shop, so they never enter the AI Gateway context (the
# only surface that can reach an external provider or its audit trail).
# Zero identifies nobody and counts at or above the threshold stay exact.
# Owner-facing surfaces (club report, recommendation API/UI, mission
# checkpoint) keep exact counts: that is the owner's own tenant data.
# The threshold of 5 is the owner-confirmed official policy recorded in
# docs/L4_HUMAN_ACTIONS_FA.md (2026-12-23); the coarse reason is still
# derived from exact counts internally and reveals no exact small count.
SMALL_COUNT_THRESHOLD = 5
SUPPRESSED_SMALL_COUNT = "suppressed_small_count"


def suppress_small_count(value: int) -> int | str:
    """Return ``value`` exact, or a suppression marker for small counts."""
    if type(value) is not int or value < 0:
        raise ValueError("Invalid aggregate count")
    if 0 < value < SMALL_COUNT_THRESHOLD:
        return SUPPRESSED_SMALL_COUNT
    return value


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
    current, previous = club.reports((from_date, to_date), (previous_from, previous_to))
    reason: ClubRecommendationReason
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
        "returning_members": suppress_small_count(recommendation.returning_members),
        "previous_returning_members": suppress_small_count(
            recommendation.previous_returning_members
        ),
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
