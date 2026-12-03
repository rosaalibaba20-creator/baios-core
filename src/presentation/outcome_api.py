"""Explicit opt-in, single-organization IN-05 HTTP sandbox; no external delivery."""
from typing import Annotated
from uuid import UUID
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, StrictBool
from presentation.sandbox_identity import SandboxIdentity
from infrastructure.outcome_identity_gateway import OutcomeIdentityGateway
from infrastructure.outcome_projection import OutcomeProjection
from infrastructure.outcome_store import GovernedOutcomeStore
from uuid import uuid5, NAMESPACE_URL

class ConsentBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    allowed: StrictBool

def register_outcome_routes(app, core, identities, tenant, authenticate, record_access):
    # Validate backend and tenant at startup. No DDL or data changes here.
    gateway = OutcomeIdentityGateway(core, identities, tenant)

    def authorize(request: Request, actor: SandboxIdentity = Depends(authenticate)):
        roles = {("user","owner"):"owner", ("user","writer"):"seller",
                 ("user","reader"):"reviewer"}
        role = roles.get((actor.actor_kind,actor.role))
        route = request.scope.get("route")
        permitted = {"outcome_consent":{"owner","seller"},
                     "outcome_lock":{"owner"},
                     "outcome_simulate":{"owner"},
                     "outcome_evaluate":{"owner","reviewer"}}
        if not actor.actor_id or role not in permitted.get(getattr(route,"name",None),set()):
            record_access(request,actor,"forbidden")
            raise HTTPException(403,detail="outcome_permission_required")
        record_access(request,actor,"allowed")
        return GovernedOutcomeStore(OutcomeProjection(core.database_provider.session,gateway.tenant),
            uuid5(NAMESPACE_URL,"baios-in05:"+actor.actor_id),role)

    def run(operation, store, request, name, resource):
        def with_receipt():
            result=operation()
            store.record_http_receipt(request.state.request_id,name,resource,result)
            return result
        try:
            return core.unit_of_work.run(with_receipt)
        except PermissionError:
            raise HTTPException(403,detail="outcome_permission_required") from None
        except LookupError:
            raise HTTPException(404,detail="outcome_not_found") from None
        except ValueError:
            raise HTTPException(409,detail="outcome_conflict") from None

    @app.post("/v1/outcomes/members/{member}/consent", name="outcome_consent")
    def consent(member: UUID, body: ConsentBody, request: Request, store=Depends(authorize)):
        def operation():
            if not core.customer_club.repository.member_exists(member):
                raise LookupError("Unknown member")
            store.consent(member,body.allowed)
            return {"allowed":body.allowed}
        return run(operation,store,request,"consent",member)

    @app.post("/v1/outcomes/experiments/{exp}/lock", name="outcome_lock")
    def lock(exp: UUID, request: Request, store=Depends(authorize)):
        def operation():
            store.lock(exp)
            return {"locked":True}
        return run(operation,store,request,"lock",exp)

    @app.post("/v1/outcomes/actions/{action}/simulate", name="outcome_simulate")
    def simulate(action: UUID, request: Request, store=Depends(authorize)):
        return run(lambda:{"simulated":store.simulate(action)},store,request,"simulate",action)

    @app.get("/v1/outcomes/experiments/{exp}", name="outcome_evaluate")
    def evaluate(exp: UUID, request: Request, store=Depends(authorize)):
        def operation():
            result=store.evaluate_verified(exp)
            net=result.get("incremental_net")
            return {"status":result["status"],"incremental_net":str(net) if net is not None else None}
        return run(operation,store,request,"evaluate",exp)
