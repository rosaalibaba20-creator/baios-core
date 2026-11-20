"""HTTP entry point for the single-organization Contract Sandbox."""

import logging
import os
from datetime import UTC, date, datetime
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg import Error
from pydantic import BaseModel, ConfigDict, Field

from application.commands.create_contract import CreateContractCommand
from application.use_cases.create_contract import ContractCreationConflict
from application.use_cases.recommend_contract_follow_up import (
    FollowUp,
    FollowUpReason,
    assess_contract_follow_up,
)
from bootstrap.container import Container
from domains.contracts.entities.contract import ContractValidationError
from infrastructure.security.access_audit_repository import AccessDecision
from presentation.sandbox_identity import (
    SandboxIdentity,
    authenticate_token,
    configured_identities,
    credential_digest,
)
from shared.result import Failure


logger = logging.getLogger(__name__)
_RECOMMENDATION_PATH = "/v1/contracts/recommendations"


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


def create_app(
    container: Container | None = None,
    *,
    read_token: str | None = None,
    write_token: str | None = None,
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

    app = FastAPI(title="BAIOS Contract Sandbox")
    bearer = HTTPBearer(auto_error=False)

    @app.get("/health/live")
    async def liveness() -> dict[str, str]:
        return {"status": "alive"}

    @app.get("/health/ready")
    def readiness() -> JSONResponse:
        ready = container.database_provider.is_ready()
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

    @app.middleware("http")
    async def correlate_request(request: Request, call_next):
        request.state.request_id = uuid4()
        try:
            response = await call_next(request)
        except Exception:
            await record_outcome(request, 500)
            raise
        await record_outcome(request, response.status_code)
        response.headers["X-Request-ID"] = str(request.state.request_id)
        return response

    def record_access(
        request: Request, actor: SandboxIdentity | None, decision: str
    ) -> None:
        route = request.scope.get("route")
        if getattr(route, "path", None) == _RECOMMENDATION_PATH:
            action = "recommend"
        else:
            action = "create" if request.method == "POST" else "read"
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
                return identity

        record_access(request, None, "unauthenticated")
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            detail="authentication_required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    def authorize_read(
        request: Request, actor: Annotated[SandboxIdentity, Depends(authenticate)]
    ) -> SandboxIdentity:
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

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, _error: RequestValidationError):
        return JSONResponse(status_code=422, content={"detail": "invalid_request"})

    @app.exception_handler(Error)
    async def database_failure(_request: Request, _error: Error):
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
        _actor: Annotated[SandboxIdentity, Depends(authorize_read)],
    ) -> ContractFollowUpResponse:
        result = container.get_contract_use_case.lookup(contract_id)
        if isinstance(result, Failure):
            raise HTTPException(404, detail=result.error)
        contract = result.value
        as_of = datetime.now(UTC).date()
        decision = assess_contract_follow_up(contract, as_of=as_of)
        return ContractFollowUpResponse(
            as_of=as_of,
            recommendation=decision.recommendation,
            reason=decision.reason,
            days_until_end=decision.days_until_end,
        )

    return app


def _contract_response(contract) -> ContractResponse:
    return ContractResponse(
        contract_id=contract.id,
        customer_id=contract.customer,
        title=contract.title,
        start_date=str(contract.start_date),
        end_date=str(contract.end_date),
    )
