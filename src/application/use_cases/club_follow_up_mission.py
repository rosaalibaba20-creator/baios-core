"""First production mission type: read-only club follow-up recommendation.

Contract (v1) — deliberately minimal because ``Mission`` carries no
execution payload field today:

- Mission key: ``CLUB-FOLLOW-UP-YYYYMMDD-YYYYMMDD`` with an optional
  ``-R2``..``-R9`` rerun suffix. The two dates are the inclusive report
  window (Asia/Tehran report days, as in ``CustomerClub.report``); the
  preceding window of equal length is the comparison period. The
  registry key is the ``CLUB-FOLLOW-UP`` prefix, resolved by
  ``GovernedMissionRunner._resolve_handler``. Because
  ``(tenant_id, mission_key)`` is unique, one window runs at most once
  per tenant unless the owner explicitly enqueues a rerun suffix.
- The window is at most 31 days and must not end in the future.
- Guards fail closed before any club data is read: the mission tenant
  must equal the runner tenant, ``agent_level`` must be ``A1``, risk
  must be ``LOW``, and the mission must carry an independent human
  approval (``requires_approval`` with an approver other than the
  requester). Auto-approved or schedule-dispatched missions therefore
  cannot execute this type.
- Execution is the existing deterministic, rule-based
  ``recommend_club_follow_up`` over aggregate counts only. No AI
  Gateway call is made (live model stays off and unused), no message
  is sent, and nothing is written to customer data; the only output
  is the mission checkpoint string, which states that owner action is
  required. Acting on the recommendation remains a human decision.
"""

import re
from collections.abc import Callable
from datetime import date, datetime
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from application.use_cases.recommend_club_follow_up import recommend_club_follow_up
from domains.missions.mission import Mission, MissionRiskLevel
from shared.tenant_context import TenantContext

if TYPE_CHECKING:
    from application.use_cases.customer_club import CustomerClub
    from application.use_cases.mission_runner import MissionHandler, RunnerExecutionContext

CLUB_FOLLOW_UP_MISSION_KEY_PREFIX = "CLUB-FOLLOW-UP"
_MAX_WINDOW_DAYS = 31
_KEY_RE = re.compile(r"^CLUB-FOLLOW-UP-(\d{8})-(\d{8})(?:-R[2-9])?$")
_REPORT_TIME_ZONE = ZoneInfo("Asia/Tehran")


def parse_club_follow_up_window(mission_key: str, *, today: date) -> tuple[date, date]:
    """Parse and validate the report window encoded in the mission key."""
    match = _KEY_RE.match(mission_key) if type(mission_key) is str else None
    if match is None:
        raise ValueError("Invalid club follow-up mission key")
    try:
        from_date = datetime.strptime(match.group(1), "%Y%m%d").date()
        to_date = datetime.strptime(match.group(2), "%Y%m%d").date()
    except ValueError:
        raise ValueError("Invalid club follow-up mission window") from None
    window_days = (to_date - from_date).days + 1
    if not 1 <= window_days <= _MAX_WINDOW_DAYS or to_date > today:
        raise ValueError("Invalid club follow-up mission window")
    return from_date, to_date


def make_club_follow_up_handler(
    club_factory: Callable[[TenantContext], "CustomerClub"],
    *,
    today: Callable[[], date] | None = None,
) -> "MissionHandler":
    """Build the handler around a tenant-scoped club factory.

    ``club_factory`` must return a ``CustomerClub`` whose repository is
    scoped to the given tenant context (as the tenant-club API wiring
    does); it is called only after every guard has passed.
    """
    if not callable(club_factory):
        raise TypeError("club_factory must be callable")
    resolve_today = today or (lambda: datetime.now(_REPORT_TIME_ZONE).date())

    def handler(mission: Mission, exec_ctx: "RunnerExecutionContext") -> str:
        context = exec_ctx.tenant_context
        if mission.tenant_id != context.tenant_id:
            raise PermissionError("Cross-tenant club follow-up mission denied")
        if (
            mission.agent_level != "A1"
            or mission.risk_level is not MissionRiskLevel.LOW
            or not mission.requires_approval
            or mission.approver_id is None
            or mission.approver_id == mission.requester_id
        ):
            raise PermissionError(
                "Club follow-up mission requires A1, low risk and independent approval"
            )
        from_date, to_date = parse_club_follow_up_window(
            mission.mission_key, today=resolve_today()
        )
        recommendation = recommend_club_follow_up(
            club_factory(context), from_date, to_date
        )
        return (
            f"club-follow-up:v1:{recommendation.from_date.isoformat()}"
            f"..{recommendation.to_date.isoformat()}"
            f":reason={recommendation.reason}"
            f":returning={recommendation.returning_members}"
            f":previous={recommendation.previous_returning_members}"
            f":owner-action-required"
        )

    return handler
