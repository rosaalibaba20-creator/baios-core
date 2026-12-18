from datetime import date, datetime
from uuid import UUID

from fastapi import Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator

from application.use_cases.customer_club import ActivityConflict, MemberNotFound, MembershipConsentRequired
from application.use_cases.recommend_club_follow_up import (
    ClubFollowUpRecommendation,
    recommend_club_follow_up,
    recommend_club_follow_up_via_gateway,
)
from domains.customer_club.activity import ActivityKind
from application.use_cases.single_consent import SingleConsent
from application.use_cases.tenant_consent import ConsentConflict


MEMBERS_PATH = "/v1/customer-club/members"
LOOKUP_PATH = MEMBERS_PATH + "/lookup"
ACTIVITIES_PATH = MEMBERS_PATH + "/{member_id}/activities"
WITHDRAW_PATH = MEMBERS_PATH + "/{member_id}/consent/withdraw"
REPORT_PATH = "/v1/customer-club/report"
RECOMMENDATION_PATH = "/v1/customer-club/recommendation"


class LookupMemberRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mobile: str = Field(max_length=32)


class EnrollMemberRequest(LookupMemberRequest):
    first_name: str | None = Field(default=None, max_length=80)
    consent: StrictBool

    @field_validator("first_name")
    @classmethod
    def validate_name(cls, value):
        if value is not None and "\x00" in value:
            raise ValueError("Invalid name")
        return value


class ExplicitEnrollRequest(EnrollMemberRequest):
    policy_version: str
    operation_id: UUID

class WithdrawConsentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation_id: UUID

class MemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    member_id: UUID
    first_name: str | None
    joined_at: datetime


class ActivityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    activity_id: UUID
    kind: ActivityKind


class ActivityResponse(ActivityRequest):
    model_config = ConfigDict(from_attributes=True)

    member_id: UUID
    recorded_at: datetime


class ClubReportResponse(BaseModel):
    from_date: date
    to_date: date
    new_members: int
    purchases: int
    visits: int
    returning_members: int


def attach_ai_provenance_headers(response: Response, gateway_result) -> None:
    """Attach non-breaking AI Gateway provenance headers to A1 HTTP responses."""
    response.headers["X-AI-Source"] = gateway_result.source
    if gateway_result.fallback_reason:
        response.headers["X-AI-Fallback-Reason"] = gateway_result.fallback_reason


def register_customer_club_routes(app, club, authorize_write, authorize_read, authorize_owner, ai_gateway=None):
    lifecycle = SingleConsent(club)
    @app.post(MEMBERS_PATH)
    def enroll_member(body: ExplicitEnrollRequest, request: Request, _actor=Depends(authorize_write)) -> MemberResponse:
        try:
            return MemberResponse.model_validate(
                lifecycle.enroll(**body.model_dump(), request_id=request.state.request_id, actor_id=_actor.actor_id or 'sandbox-writer'),
            )
        except MembershipConsentRequired as error:
            raise HTTPException(422, detail="membership_consent_required") from error
        except ConsentConflict as error:
            raise HTTPException(409, detail="consent_operation_conflict") from error
        except ValueError as error:
            raise HTTPException(422, detail="invalid_mobile") from error

    @app.post(WITHDRAW_PATH, status_code=204)
    def withdraw(member_id: UUID, body: WithdrawConsentRequest, request: Request, _actor=Depends(authorize_write)) -> None:
        try:
            lifecycle.withdraw(member_id, body.operation_id, _actor.actor_id or "sandbox-writer", request.state.request_id)
        except MemberNotFound as error:
            raise HTTPException(404, detail="club_member_not_found") from error
        except ConsentConflict as error:
            raise HTTPException(409, detail="consent_operation_conflict") from error

    @app.post(LOOKUP_PATH)
    def lookup_member(body: LookupMemberRequest, _actor=Depends(authorize_read)) -> MemberResponse:
        try:
            member = lifecycle.lookup(body.mobile)
        except ValueError as error:
            raise HTTPException(422, detail="invalid_mobile") from error
        if member is None:
            raise HTTPException(404, detail="club_member_not_found")
        return MemberResponse.model_validate(member)

    @app.post(ACTIVITIES_PATH)
    def record_activity(
        member_id: UUID, body: ActivityRequest, request: Request, _actor=Depends(authorize_write),
    ) -> ActivityResponse:
        try:
            activity = lifecycle.activity(
                member_id, **body.model_dump(), request_id=request.state.request_id,
            )
        except MemberNotFound as error:
            raise HTTPException(404, detail="club_member_not_found") from error
        except MembershipConsentRequired as error:
            raise HTTPException(403, detail="membership_consent_required") from error
        except ActivityConflict as error:
            raise HTTPException(409, detail="club_activity_conflict") from error
        return ActivityResponse.model_validate(activity)

    @app.get(ACTIVITIES_PATH)
    def list_activities(
        member_id: UUID, limit: int = Query(50, ge=1, le=100),
        offset: int = Query(0, ge=0, le=2147483647), _actor=Depends(authorize_read),
    ) -> list[ActivityResponse]:
        try:
            activities = lifecycle.history(member_id, limit=limit, offset=offset)
        except MemberNotFound as error:
            raise HTTPException(404, detail="club_member_not_found") from error
        return [ActivityResponse.model_validate(activity) for activity in activities]

    @app.get(REPORT_PATH)
    def report(from_date: date, to_date: date, _actor=Depends(authorize_owner)) -> ClubReportResponse:
        try:
            summary = club.report(from_date, to_date)
        except ValueError as error:
            raise HTTPException(422, detail="invalid_club_report_period") from error
        return ClubReportResponse(
            from_date=from_date,
            to_date=to_date,
            new_members=summary.new_members,
            purchases=summary.purchases,
            visits=summary.visits,
            returning_members=summary.returning_members,
        )


    @app.get(RECOMMENDATION_PATH)
    def recommendation(
        from_date: date,
        to_date: date,
        request: Request,
        response: Response,
        actor=Depends(authorize_owner),
    ) -> ClubFollowUpRecommendation:
        try:
            if ai_gateway is None:
                return recommend_club_follow_up(club, from_date, to_date)
            actor_id = getattr(actor, "actor_id", None) or f"role:{getattr(actor, 'role', 'owner')}"
            gateway_result = recommend_club_follow_up_via_gateway(
                club,
                from_date,
                to_date,
                gateway=ai_gateway,
                request_id=request.state.request_id,
                actor_id=actor_id,
            )
        except ValueError as error:
            raise HTTPException(422, detail="invalid_club_report_period") from error
        attach_ai_provenance_headers(response, gateway_result)
        return gateway_result.value
