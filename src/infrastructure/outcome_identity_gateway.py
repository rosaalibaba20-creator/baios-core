"""Authenticate with existing Core bearer registry; tenant is server configuration."""
from uuid import UUID, uuid5, NAMESPACE_URL
from presentation.sandbox_identity import authenticate_token
from infrastructure.outcome_projection import OutcomeProjection
from infrastructure.outcome_store import GovernedOutcomeStore

class OutcomeIdentityGateway:
    def __init__(self, core, identities, tenant):
        from os import environ
        if environ.get("BAIOS_IN05_SYNTHETIC_ONLY")!="1":
            raise ValueError("Explicit synthetic sandbox mode required")
        if core.database_provider.backend!="postgresql":
            raise ValueError("PostgreSQL required")
        self.core=core
        self.identities=dict(identities)
        self.tenant=UUID(str(tenant))
        if self.tenant.int == 0:
            raise ValueError("Nonzero tenant required")

    def resolve(self, token):
        identity=authenticate_token(token,self.identities)
        if not identity or not identity.actor_id:
            raise PermissionError("Authentication required")
        if identity.tenant_context is not None:
            raise PermissionError("Scoped identity requires a scoped Outcome adapter")
        roles={("user","owner"):"owner",("user","writer"):"seller",
               ("user","reader"):"reviewer",("service","reader"):"agent"}
        role=roles.get((identity.actor_kind,identity.role))
        if role is None:
            raise PermissionError("Denied")
        actor=uuid5(NAMESPACE_URL,"baios-in05:"+identity.actor_id)
        return GovernedOutcomeStore(OutcomeProjection(self.core.database_provider.session,self.tenant),actor,role)
