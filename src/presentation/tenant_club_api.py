"""Opt-in Tenant Club Sandbox routes, backed by explicitly scoped PostgreSQL."""

from datetime import date
from pydantic import BaseModel, ConfigDict
from application.use_cases.tenant_consent import TenantConsent, ConsentConflict, POLICY_VERSION
from uuid import UUID

from fastapi import Depends, HTTPException, Query, Request, Response

from application.use_cases.authorize_tenant_action import authorize_tenant_action
from application.use_cases.customer_club import (
    ActivityConflict, CustomerClub, MemberNotFound, MembershipConsentRequired,
)
from application.use_cases.recommend_club_follow_up import (
    ClubFollowUpRecommendation, recommend_club_follow_up_via_gateway,
)
from infrastructure.tenancy.customer_club import PostgresTenantClubRepository, TenantClubOutbox
from presentation.customer_club_api import (
    ActivityRequest, ActivityResponse, ClubReportResponse, EnrollMemberRequest, LookupMemberRequest, MemberResponse,
    attach_ai_provenance_headers,
)

PREFIX = "/v1/sandbox/tenant-club"
MEMBERS = PREFIX + "/members"
LOOKUP = MEMBERS + "/lookup"
ACTIVITIES = MEMBERS + "/{member_id}/activities"
WITHDRAW = MEMBERS + "/{member_id}/consent/withdraw"
DELETION_REQUEST = MEMBERS + "/{member_id}/deletion-request"
REPORT = PREFIX + "/report"
RECOMMENDATION = PREFIX + "/recommendation"
TENANT_CLUB_ROUTES = frozenset((MEMBERS, LOOKUP, ACTIVITIES, REPORT, WITHDRAW, DELETION_REQUEST, RECOMMENDATION))


class TenantEnrollRequest(EnrollMemberRequest):
    policy_version: str
    operation_id: UUID

class WithdrawRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation_id: UUID

class DeletionRequestResponse(BaseModel):
    status: str

def register_tenant_club_routes(app, container, authenticate, record_access=None):
    # ``record_access`` is the operator access-audit recorder from the HTTP
    # entry point (same wiring as the IN-05 outcome routes). Recording the
    # scoped decision there is what lets the request middleware attach the
    # final HTTP outcome (status) to the same request_id; without it a
    # scoped club request has a tenant audit decision but no outcome and is
    # invisible to ``audit-trace``. It stays optional so existing callers
    # that register these routes standalone keep their previous behaviour.
    def authorize(action, audit_action=None):
        # ``audit_action`` only names the tenant-scoped audit evidence when
        # it must be distinguishable from the policy action (activity
        # history reuses the existing member.lookup read grant; see the
        # history route). It never grants anything by itself.
        audit_action = audit_action or action
        def dependency(request: Request, actor=Depends(authenticate)):
            context = actor.tenant_context
            if context is None:
                if record_access is not None:
                    record_access(request, actor, "forbidden")
                raise HTTPException(403, detail="tenant_access_denied")
            repository = PostgresTenantClubRepository(container.database_provider.session, context)
            try:
                authorize_tenant_action(
                    context, actor_kind=actor.actor_kind, role=actor.role,
                    resource_tenant=context.tenant_id, action=action,
                )
            except PermissionError:
                repository.scope.record_audit(request.state.request_id, audit_action + ":forbidden")
                if record_access is not None:
                    record_access(request, actor, "forbidden")
                raise HTTPException(403, detail="tenant_access_denied") from None
            # Operator audit first: an allowed decision that cannot be
            # recorded fails closed (503 audit_unavailable) before any
            # tenant-scoped evidence or business work is written.
            if record_access is not None:
                record_access(request, actor, "allowed")
            repository.scope.record_audit(request.state.request_id, audit_action + ":allowed")
            request.state.consent_actor_id = context.actor_id
            request.state.tenant_club_context = context
            return CustomerClub(repository, container.unit_of_work, TenantClubOutbox(repository.scope, context.tenant_id))
        return dependency

    @app.post(MEMBERS)
    def enroll(body: TenantEnrollRequest, request: Request,
               club=Depends(authorize("member.enroll"))) -> MemberResponse:
        try:
            return MemberResponse.model_validate(TenantConsent(club).enroll(**body.model_dump(), request_id=request.state.request_id, actor_id=request.state.consent_actor_id))
        except MembershipConsentRequired as error:
            raise HTTPException(422, detail="membership_consent_required") from error
        except ConsentConflict as error:
            raise HTTPException(409, detail="consent_operation_conflict") from error
        except ValueError as error:
            raise HTTPException(422, detail="invalid_mobile") from error

    @app.post(WITHDRAW, status_code=204)
    def withdraw(member_id: UUID, body: WithdrawRequest, request: Request,
                 club=Depends(authorize("consent.withdraw"))) -> None:
        try:
            TenantConsent(club).withdraw(member_id, body.operation_id, request.state.consent_actor_id, request.state.request_id)
        except MemberNotFound as error:
            raise HTTPException(404, detail="club_member_not_found") from error
        except ConsentConflict as error:
            raise HTTPException(409, detail="consent_operation_conflict") from error

    @app.post(DELETION_REQUEST, status_code=202)
    def deletion_request(member_id: UUID, body: WithdrawRequest, request: Request,
                         club=Depends(authorize(
                             "consent.withdraw",
                             audit_action="member.deletion_request",
                         ))) -> DeletionRequestResponse:
        # Intake only, reusing the existing writer grant that records a
        # consent withdrawal; no new policy grant is invented and the
        # owner/reader access boundary is unchanged. Recording a request
        # deletes nothing and decides no retention policy: execution and
        # any separate grant stay owner decisions.
        try:
            status = TenantConsent(club).request_deletion(
                member_id, body.operation_id,
                request.state.consent_actor_id, request.state.request_id,
            )
        except MemberNotFound as error:
            raise HTTPException(404, detail="club_member_not_found") from error
        except ConsentConflict as error:
            raise HTTPException(409, detail="consent_operation_conflict") from error
        return DeletionRequestResponse(status=status)

    @app.post(LOOKUP)
    def lookup(body: LookupMemberRequest, club=Depends(authorize("member.lookup"))) -> MemberResponse:
        try:
            member = club.lookup(body.mobile)
        except ValueError as error:
            raise HTTPException(422, detail="invalid_mobile") from error
        if member is None:
            raise HTTPException(404, detail="club_member_not_found")
        return MemberResponse.model_validate(member)

    @app.post(ACTIVITIES)
    def activity(member_id: UUID, body: ActivityRequest, request: Request,
                 club=Depends(authorize("activity.record"))) -> ActivityResponse:
        try:
            return ActivityResponse.model_validate(
                TenantConsent(club).activity(member_id, **body.model_dump(), request_id=request.state.request_id),
            )
        except MemberNotFound as error:
            raise HTTPException(404, detail="club_member_not_found") from error
        except MembershipConsentRequired as error:
            raise HTTPException(403, detail="membership_consent_required") from error
        except ActivityConflict as error:
            raise HTTPException(409, detail="club_activity_conflict") from error

    @app.get(ACTIVITIES)
    def history(member_id: UUID, limit: int = Query(50, ge=1, le=100),
                offset: int = Query(0, ge=0, le=2147483647),
                club=Depends(authorize("member.lookup", audit_action="activity.history"))) -> list[ActivityResponse]:
        # No new policy grant: history is a member read, so it reuses the
        # existing member.lookup grant (reader/writer; owner is denied
        # exactly as for lookup, mirroring the single-shop history route
        # behind authorize_read). Giving the owner history access, or a
        # separate history grant, is an owner policy decision.
        try:
            activities = TenantConsent(club).history(member_id, limit=limit, offset=offset)
        except MemberNotFound as error:
            raise HTTPException(404, detail="club_member_not_found") from error
        return [ActivityResponse.model_validate(activity) for activity in activities]

    @app.get(REPORT)
    def report(from_date: date, to_date: date, club=Depends(authorize("report.aggregate"))) -> ClubReportResponse:
        try:
            result = club.report(from_date, to_date)
        except ValueError as error:
            raise HTTPException(422, detail="invalid_club_report_period") from error
        return ClubReportResponse(
            from_date=from_date, to_date=to_date, new_members=result.new_members,
            purchases=result.purchases, visits=result.visits, returning_members=result.returning_members,
        )


    @app.get(RECOMMENDATION)
    def recommendation(
        from_date: date, to_date: date, request: Request, response: Response,
        club=Depends(authorize("recommendation.read")),
    ) -> ClubFollowUpRecommendation:
        context = request.state.tenant_club_context
        try:
            result = recommend_club_follow_up_via_gateway(
                club, from_date, to_date, gateway=container.ai_gateway,
                request_id=request.state.request_id, actor_id=str(context.actor_id),
                tenant_id=context.tenant_id,
            )
        except ValueError as error:
            raise HTTPException(422, detail="invalid_club_report_period") from error
        attach_ai_provenance_headers(response, result)
        return result.value
