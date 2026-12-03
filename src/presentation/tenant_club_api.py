"""Opt-in Tenant Club Sandbox routes, backed by explicitly scoped PostgreSQL."""

from datetime import date
from uuid import UUID

from fastapi import Depends, HTTPException, Request

from application.use_cases.authorize_tenant_action import authorize_tenant_action
from application.use_cases.customer_club import (
    ActivityConflict, CustomerClub, MemberNotFound, MembershipConsentRequired,
)
from infrastructure.tenancy.customer_club import PostgresTenantClubRepository, TenantClubOutbox
from presentation.customer_club_api import (
    ActivityRequest, ActivityResponse, ClubReportResponse, EnrollMemberRequest, LookupMemberRequest, MemberResponse,
)

PREFIX = "/v1/sandbox/tenant-club"
MEMBERS = PREFIX + "/members"
LOOKUP = MEMBERS + "/lookup"
ACTIVITIES = MEMBERS + "/{member_id}/activities"
REPORT = PREFIX + "/report"
TENANT_CLUB_ROUTES = frozenset((MEMBERS, LOOKUP, ACTIVITIES, REPORT))


def register_tenant_club_routes(app, container, authenticate):
    def authorize(action):
        def dependency(request: Request, actor=Depends(authenticate)):
            context = actor.tenant_context
            if context is None:
                raise HTTPException(403, detail="tenant_access_denied")
            repository = PostgresTenantClubRepository(container.database_provider.session, context)
            try:
                authorize_tenant_action(
                    context, actor_kind=actor.actor_kind, role=actor.role,
                    resource_tenant=context.tenant_id, action=action,
                )
            except PermissionError:
                repository.scope.record_audit(request.state.request_id, action + ":forbidden")
                raise HTTPException(403, detail="tenant_access_denied") from None
            repository.scope.record_audit(request.state.request_id, action + ":allowed")
            return CustomerClub(repository, container.unit_of_work, TenantClubOutbox(repository.scope, context.tenant_id))
        return dependency

    @app.post(MEMBERS)
    def enroll(body: EnrollMemberRequest, request: Request,
               club=Depends(authorize("member.enroll"))) -> MemberResponse:
        try:
            return MemberResponse.model_validate(club.enroll(**body.model_dump(), request_id=request.state.request_id))
        except MembershipConsentRequired as error:
            raise HTTPException(422, detail="membership_consent_required") from error
        except ValueError as error:
            raise HTTPException(422, detail="invalid_mobile") from error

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
                club.record_activity(member_id, **body.model_dump(), request_id=request.state.request_id),
            )
        except MemberNotFound as error:
            raise HTTPException(404, detail="club_member_not_found") from error
        except ActivityConflict as error:
            raise HTTPException(409, detail="club_activity_conflict") from error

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
