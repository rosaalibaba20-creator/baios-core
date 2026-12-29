"""HTTP entry point for the single-organization Contract Sandbox."""

import logging
import os
from datetime import UTC, date, datetime
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, HTTPException, Path, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg import Error
from pydantic import BaseModel, ConfigDict, Field, field_validator

from application.commands.create_contract import CreateContractCommand
from application.use_cases.create_contract import ContractCreationConflict
from application.use_cases.insurance_renewals import InvalidRenewalMetricsPeriod, PolicyConflict
from application.use_cases.recommend_contract_follow_up import (
    FollowUp,
    FollowUpReason,
    assess_contract_follow_up_via_gateway,
)
from application.use_cases.authorize_tenant_action import authorize_tenant_action
from bootstrap.container import Container
from core.ai_gateway import AIRequest, CircuitState
from domains.contracts.entities.contract import ContractValidationError
from domains.insurance.policy import Policy, RenewalNotEligible
from infrastructure.security.access_audit_repository import AccessDecision
from infrastructure.tenancy.customer_club import tenant_club_schema_is_ready
from presentation.customer_club_api import (
    ACTIVITIES_PATH, LOOKUP_PATH, MEMBERS_PATH, RECOMMENDATION_PATH, REPORT_PATH, WITHDRAW_PATH,
    attach_ai_provenance_headers, register_customer_club_routes,
)
from presentation.customer_club_ui import register_customer_club_ui, register_tenant_club_ui
from presentation.sandbox_identity import (
    SandboxIdentity,
    authenticate_token,
    configured_identities,
    credential_digest,
)
from presentation.tenant_club_api import (
    ACTIVITIES as TENANT_CLUB_ACTIVITIES_PATH,
    DELETION_REQUEST as TENANT_CLUB_DELETION_REQUEST_PATH,
    LOOKUP as TENANT_CLUB_LOOKUP_PATH,
    MEMBERS as TENANT_CLUB_MEMBERS_PATH,
    RECOMMENDATION as TENANT_CLUB_RECOMMENDATION_PATH,
    REPORT as TENANT_CLUB_REPORT_PATH,
    TENANT_CLUB_ROUTES,
    WITHDRAW as TENANT_CLUB_WITHDRAW_PATH,
    register_tenant_club_routes,
)
from shared.result import Failure


logger = logging.getLogger(__name__)
_RECOMMENDATION_PATH = "/v1/contracts/recommendations"
_POLICIES_PATH = "/v1/insurance/policies"
_RENEWALS_PATH = "/v1/insurance/renewals"
_RENEWAL_METRICS_PATH = _RENEWALS_PATH + "/metrics"
_CONFIRM_PATH = _RENEWALS_PATH + "/{policy_id}/follow-up"
_AI_GATEWAY_METRICS_PATH = "/v1/ai-gateway/metrics"
_TENANT_PERMISSION_PATH = "/v1/sandbox/tenants/{resource_tenant}/permissions/{action}"
_ROUTE_ACTIONS: dict[str | tuple[str, str], str] = {
    _TENANT_PERMISSION_PATH: "tenant_authorize",
    _AI_GATEWAY_METRICS_PATH: "ai_gateway_metrics",
    MEMBERS_PATH: "club_enroll",
    WITHDRAW_PATH: "club_consent_withdraw",
    LOOKUP_PATH: "club_lookup",
    REPORT_PATH: "club_report",
    RECOMMENDATION_PATH: "club_recommendation",
    (ACTIVITIES_PATH, "POST"): "club_record_activity",
    (ACTIVITIES_PATH, "GET"): "club_activity_history",
    _RECOMMENDATION_PATH: "recommend",
    _POLICIES_PATH: "policy_register",
    _RENEWALS_PATH: "renewals_list",
    _RENEWAL_METRICS_PATH: "renewals_metrics",
    _CONFIRM_PATH: "renewal_confirm",
    ("/v1/outcomes/members/{member}/consent","POST"): "outcome_consent",
    ("/v1/outcomes/experiments/{exp}/lock","POST"): "outcome_lock",
    ("/v1/outcomes/actions/{action}/simulate","POST"): "outcome_simulate",
    ("/v1/outcomes/experiments/{exp}","GET"): "outcome_evaluate",
    TENANT_CLUB_MEMBERS_PATH: "tenant_club_enroll",
    TENANT_CLUB_LOOKUP_PATH: "tenant_club_lookup",
    (TENANT_CLUB_ACTIVITIES_PATH, "POST"): "tenant_club_record_activity",
    (TENANT_CLUB_ACTIVITIES_PATH, "GET"): "tenant_club_activity_history",
    TENANT_CLUB_WITHDRAW_PATH: "tenant_club_consent_withdraw",
    TENANT_CLUB_DELETION_REQUEST_PATH: "tenant_club_deletion_request",
    TENANT_CLUB_REPORT_PATH: "tenant_club_report",
    TENANT_CLUB_RECOMMENDATION_PATH: "tenant_club_recommendation",
}
_POLICY_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$"


class ContractResponse(BaseModel):
    contract_id: str
    customer_id: str
    title: str
    start_date: str
    end_date: str


class ContractFollowUpResponse(BaseModel):
    as_of: date
    recommendation: FollowUp
    reason: FollowUpReason
    days_until_end: int | None


class CreateContractRequest(ContractResponse):
    model_config = ConfigDict(extra="forbid")

    contract_id: str = Field(min_length=1)
    customer_id: str = Field(min_length=1)


class RegisterPolicyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy_id: str = Field(pattern=_POLICY_ID_PATTERN)
    start_date: date
    end_date: date

    @field_validator("start_date", "end_date", mode="before")
    @classmethod
    def iso_date(cls, value):
        if isinstance(value, str):
            parsed = date.fromisoformat(value)
            if parsed.isoformat() == value:
                return parsed
        raise ValueError("Use YYYY-MM-DD")


class PolicyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    policy_id: str
    start_date: date
    end_date: date
    followed_up_at: datetime | None
    followed_up_by: str | None


class RenewalResponse(PolicyResponse):
    days_until_expiry: int
    recommendation: FollowUp | None
    reason: FollowUpReason | None


class DailyRenewalsResponse(BaseModel):
    as_of: date
    due_count: int
    followed_up_count: int
    followed_up_percentage: float | None
    policies: list[RenewalResponse]


class RenewalMetricsResponse(BaseModel):
    from_date: date
    to_date: date
    expired_count: int
    followed_up_on_time_count: int
    followed_up_percentage: float | None


class AIGatewayMetricsResponse(BaseModel):
    live_model_enabled: bool
    total_requests: int
    model_assisted_count: int
    rule_based_count: int
    total_redactions: int
    circuit_state: CircuitState
    consecutive_failures: int
    fallback_reasons: dict[str, int]


def create_app(
    container: Container | None = None,
    *,
    read_token: str | None = None,
    write_token: str | None = None,
    outcome_tenant: str | None = None,
    enable_tenant_club: bool = False,
) -> FastAPI:
    identity_config = os.getenv("BAIOS_SANDBOX_IDENTITIES")
    if identity_config is not None:
        if read_token is not None or write_token is not None:
            raise RuntimeError("Choose either BAIOS Sandbox identities or explicit role tokens")
        identities = configured_identities(identity_config)
    else:
        read_token = os.getenv("BAIOS_SANDBOX_READ_TOKEN") if read_token is None else read_token
        write_token = os.getenv("BAIOS_SANDBOX_WRITE_TOKEN") if write_token is None else write_token
        if not read_token or not write_token:
            raise RuntimeError("Configure both BAIOS Sandbox role tokens")
        read_key, write_key = credential_digest(read_token), credential_digest(write_token)
        if read_key == write_key:
            raise RuntimeError("Use distinct BAIOS Sandbox role tokens")
        identities = {
            read_key: SandboxIdentity("reader"),
            write_key: SandboxIdentity("writer"),
        }

    if container is None:
        container = Container(backend="postgresql")

    if enable_tenant_club and container.database_provider.backend != "postgresql":
        raise ValueError("Tenant Club Sandbox requires PostgreSQL")

    tenant_paths = {_TENANT_PERMISSION_PATH}
    if enable_tenant_club:
        tenant_paths.update(TENANT_CLUB_ROUTES)
    app = FastAPI(title="BAIOS Contract Sandbox")
    bearer = HTTPBearer(auto_error=False)

    @app.get("/health/live")
    async def liveness() -> dict[str, str]:
        return {"status": "alive"}

    @app.get("/health/ready")
    def readiness() -> JSONResponse:
        ready = container.database_provider.is_ready(
            additional_schema_check=tenant_club_schema_is_ready if enable_tenant_club else None,
        )
        return JSONResponse(
            status_code=200 if ready else 503,
            content={"status": "ready" if ready else "not_ready"},
        )

    async def record_outcome(request: Request, http_status: int) -> None:
        if not getattr(request.state, "sandbox_access_recorded", False):
            return
        try:
            await run_in_threadpool(
                container.repository_provider.access_audit_repository.record_outcome,
                request.state.request_id,
                http_status,
            )
        except Error:
            logger.error(
                "Sandbox audit outcome write failed request_id=%s status=%s",
                request.state.request_id,
                http_status,
            )
            # IN-05 only: one idempotent retry of the outcome, never the business operation.
            if not request.url.path.removeprefix(request.scope.get("root_path", "")).startswith("/v1/outcomes/"):
                return
            try:
                await run_in_threadpool(
                    container.repository_provider.access_audit_repository.record_outcome,
                    request.state.request_id, http_status,
                )
            except Error:
                logger.error("IN-05 audit outcome retry failed request_id=%s", request.state.request_id)
                request.state.outcome_audit_unavailable = True

    @app.middleware("http")
    async def correlate_request(request: Request, call_next):
        request.state.request_id = uuid4()
        try:
            response = await call_next(request)
        except Exception:
            await record_outcome(request, 500)
            raise
        await record_outcome(request, response.status_code)
        if getattr(request.state, "outcome_audit_unavailable", False):
            response = JSONResponse(status_code=503, content={
                "detail": "outcome_audit_unavailable",
                "operation_may_have_committed": True,
            })
        response.headers["X-Request-ID"] = str(request.state.request_id)
        path = request.url.path.removeprefix(request.scope.get("root_path", ""))
        if path.startswith("/v1/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def record_access(
        request: Request, actor: SandboxIdentity | None, decision: str
    ) -> None:
        route = request.scope.get("route")
        default_action = "create" if request.method == "POST" else "read"
        route_path = getattr(route, "path", "") or ""
        action = _ROUTE_ACTIONS.get((route_path, request.method), _ROUTE_ACTIONS.get(route_path, default_action))
        record = AccessDecision(
            request_id=request.state.request_id,
            action=action,
            actor_role=actor.role if actor else None,
            actor_id=actor.actor_id if actor else None,
            actor_kind=actor.actor_kind if actor else None,
            decision=decision,
            occurred_at=datetime.now(UTC),
        )
        try:
            container.repository_provider.access_audit_repository.record(record)
        except Error as error:
            logger.error(
                "Sandbox audit write failed request_id=%s action=%s decision=%s",
                record.request_id,
                record.action,
                record.decision,
            )
            if decision == "allowed":
                raise HTTPException(503, detail="audit_unavailable") from error
        else:
            request.state.sandbox_access_recorded = decision == "allowed"

    def authenticate(
        request: Request,
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> SandboxIdentity:
        if credentials is not None:
            identity = authenticate_token(credentials.credentials, identities)
            if identity is not None:
                # Tenant-scoped identities must never reach legacy unscoped repositories.
                route = request.scope.get("route")
                if identity.tenant_context is not None and getattr(route, "path", None) not in tenant_paths:
                    record_access(request, identity, "forbidden")
                    raise HTTPException(403, detail="tenant_access_denied")
                return identity

        record_access(request, None, "unauthenticated")
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            detail="authentication_required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    @app.get(_TENANT_PERMISSION_PATH, status_code=204)
    def check_tenant_permission(
        request: Request,
        resource_tenant: UUID,
        action: str,
        actor: Annotated[SandboxIdentity, Depends(authenticate)],
    ) -> None:
        # The URL identifies the target; the actor's authority comes only from server configuration.
        try:
            authorize_tenant_action(
                actor.tenant_context,
                actor_kind=actor.actor_kind,
                role=actor.role,
                resource_tenant=resource_tenant,
                action=action,
            )
        except PermissionError:
            record_access(request, actor, "forbidden")
            raise HTTPException(403, detail="tenant_access_denied") from None
        record_access(request, actor, "allowed")

    def authorize_read(
        request: Request, actor: Annotated[SandboxIdentity, Depends(authenticate)]
    ) -> SandboxIdentity:
        if actor.role == "owner":
            record_access(request, actor, "forbidden")
            raise HTTPException(403, detail="read_permission_required")
        record_access(request, actor, "allowed")
        return actor

    def authorize_write(
        request: Request, actor: Annotated[SandboxIdentity, Depends(authenticate)]
    ) -> SandboxIdentity:
        if actor.role != "writer":
            record_access(request, actor, "forbidden")
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="write_permission_required")
        record_access(request, actor, "allowed")
        return actor

    def authorize_owner(
        request: Request, actor: Annotated[SandboxIdentity, Depends(authenticate)]
    ) -> SandboxIdentity:
        if actor.role != "owner":
            record_access(request, actor, "forbidden")
            raise HTTPException(403, detail="owner_permission_required")
        record_access(request, actor, "allowed")
        return actor

    def authorize_confirmation(
        request: Request, actor: Annotated[SandboxIdentity, Depends(authenticate)]
    ) -> SandboxIdentity:
        if actor.role != "writer" or actor.actor_kind != "user" or actor.actor_id is None:
            record_access(request, actor, "forbidden")
            raise HTTPException(403, detail="human_writer_required")
        record_access(request, actor, "allowed")
        return actor

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, _error: RequestValidationError):
        return JSONResponse(status_code=422, content={"detail": "invalid_request"})

    @app.exception_handler(Error)
    async def database_failure(request: Request, _error: Error):
        logger.error("Sandbox database operation failed request_id=%s", request.state.request_id)
        return JSONResponse(status_code=503, content={"detail": "database_unavailable"})

    @app.post("/v1/contracts")
    def create_contract(
        body: CreateContractRequest,
        actor: Annotated[SandboxIdentity, Depends(authorize_write)],
        request: Request,
    ) -> ContractResponse:
        try:
            contract = container.create_contract_handler.handle(
                CreateContractCommand(**body.model_dump(), request_id=request.state.request_id)
            )
        except ContractValidationError as error:
            raise HTTPException(422, detail=str(error)) from error
        except ContractCreationConflict as error:
            raise HTTPException(409, detail="contract_conflict") from error

        logger.info("Sandbox contract action=create actor=%s", actor.role)
        return _contract_response(contract)

    @app.get("/v1/contracts")
    def get_contract(
        contract_id: str,
        actor: Annotated[SandboxIdentity, Depends(authorize_read)],
    ) -> ContractResponse:
        result = container.get_contract_use_case.lookup(contract_id)
        if isinstance(result, Failure):
            raise HTTPException(404, detail=result.error)
        contract = result.value
        logger.info("Sandbox contract action=read actor=%s", actor.role)
        return _contract_response(contract)

    @app.get(_RECOMMENDATION_PATH)
    def get_contract_recommendation(
        contract_id: str,
        request: Request,
        response: Response,
        actor: Annotated[SandboxIdentity, Depends(authorize_read)],
    ) -> ContractFollowUpResponse:
        result = container.get_contract_use_case.lookup(contract_id)
        if isinstance(result, Failure):
            raise HTTPException(404, detail=result.error)
        contract = result.value
        as_of = datetime.now(UTC).date()
        actor_id = actor.actor_id or f"role:{actor.role}"
        gateway_result = assess_contract_follow_up_via_gateway(
            contract,
            as_of=as_of,
            gateway=container.ai_gateway,
            request_id=request.state.request_id,
            actor_id=actor_id,
        )
        decision = gateway_result.value
        attach_ai_provenance_headers(response, gateway_result)
        return ContractFollowUpResponse(
            as_of=as_of,
            recommendation=decision.recommendation,
            reason=decision.reason,
            days_until_end=decision.days_until_end,
        )

    @app.post(_POLICIES_PATH)
    def register_policy(
        body: RegisterPolicyRequest,
        _actor: Annotated[SandboxIdentity, Depends(authorize_write)],
    ) -> PolicyResponse:
        try:
            policy = Policy(**body.model_dump())
        except ValueError as error:
            raise HTTPException(422, detail="invalid_policy_dates") from error
        try:
            stored = container.insurance_renewals.register(policy)
        except PolicyConflict as error:
            raise HTTPException(409, detail="policy_conflict") from error
        return PolicyResponse.model_validate(stored)

    @app.get(_RENEWALS_PATH)
    def list_renewals(
        request: Request,
        response: Response,
        actor: Annotated[SandboxIdentity, Depends(authorize_read)],
    ) -> DailyRenewalsResponse:
        today, due = container.insurance_renewals.daily()
        followed_up = sum(policy.followed_up_at is not None for policy in due)
        actor_id = actor.actor_id or f"role:{actor.role}"
        gateway_result = container.ai_gateway.execute(
            AIRequest(
                task="insurance_renewal_follow_up",
                request_id=request.state.request_id,
                actor_id=actor_id,
                context={
                    "as_of": today.isoformat(),
                    "due_count": len(due),
                    "followed_up_count": followed_up,
                    "pending_count": len(due) - followed_up,
                },
                fallback=lambda: [
                    RenewalResponse(
                        **PolicyResponse.model_validate(policy).model_dump(),
                        days_until_expiry=(policy.end_date - today).days,
                        recommendation="review_renewal" if policy.followed_up_at is None else None,
                        reason="within_renewal_window" if policy.followed_up_at is None else None,
                    )
                    for policy in due
                ],
            )
        )
        attach_ai_provenance_headers(response, gateway_result)
        return DailyRenewalsResponse(
            as_of=today,
            due_count=len(due),
            followed_up_count=followed_up,
            followed_up_percentage=round(100 * followed_up / len(due), 2) if due else None,
            policies=gateway_result.value,
        )

    @app.get(_AI_GATEWAY_METRICS_PATH)
    def ai_gateway_metrics(
        _actor: Annotated[SandboxIdentity, Depends(authorize_owner)],
    ) -> AIGatewayMetricsResponse:
        metrics = container.ai_gateway.metrics()
        return AIGatewayMetricsResponse(
            live_model_enabled=metrics.live_model_enabled,
            total_requests=metrics.total_requests,
            model_assisted_count=metrics.model_assisted_count,
            rule_based_count=metrics.rule_based_count,
            total_redactions=metrics.total_redactions,
            circuit_state=metrics.circuit_state,
            consecutive_failures=metrics.consecutive_failures,
            fallback_reasons=metrics.fallback_reasons,
        )

    @app.get(_RENEWAL_METRICS_PATH)
    def renewal_metrics(
        from_date: date,
        to_date: date,
        _actor: Annotated[SandboxIdentity, Depends(authorize_read)],
    ) -> RenewalMetricsResponse:
        try:
            report = container.insurance_renewals.metrics(from_date, to_date)
        except InvalidRenewalMetricsPeriod as error:
            raise HTTPException(422, detail="invalid_renewal_metrics_period") from error
        return RenewalMetricsResponse(
            from_date=from_date,
            to_date=to_date,
            expired_count=report.expired_count,
            followed_up_on_time_count=report.followed_up_on_time_count,
            followed_up_percentage=report.followed_up_percentage,
        )

    @app.post(_CONFIRM_PATH)
    def confirm_renewal(
        policy_id: Annotated[str, Path(pattern=_POLICY_ID_PATTERN)],
        actor: Annotated[SandboxIdentity, Depends(authorize_confirmation)],
        request: Request,
    ) -> PolicyResponse:
        try:
            policy = container.insurance_renewals.confirm(
                policy_id, actor_id=actor.actor_id, request_id=request.state.request_id,
            )
        except RenewalNotEligible as error:
            raise HTTPException(409, detail="renewal_not_due") from error
        if policy is None:
            raise HTTPException(404, detail="policy_not_found")
        return PolicyResponse.model_validate(policy)

    register_customer_club_routes(
        app, container.customer_club, authorize_write, authorize_read, authorize_owner,
        ai_gateway=container.ai_gateway,
    )
    register_customer_club_ui(app)
    if outcome_tenant is not None:
        from presentation.outcome_api import register_outcome_routes
        register_outcome_routes(app, container, identities, outcome_tenant, authenticate, record_access)
    if enable_tenant_club:
        # record_access wires scoped decisions into the operator access
        # audit so the middleware records the final HTTP outcome for them,
        # exactly as it already does for the IN-05 outcome routes.
        register_tenant_club_routes(app, container, authenticate, record_access)
        register_tenant_club_ui(app)
    return app


def _contract_response(contract) -> ContractResponse:
    return ContractResponse(
        contract_id=contract.id,
        customer_id=contract.customer,
        title=contract.title,
        start_date=str(contract.start_date),
        end_date=str(contract.end_date),
    )
