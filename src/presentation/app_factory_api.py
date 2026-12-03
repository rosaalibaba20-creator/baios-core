"""Opt-in, read-only App Factory preview using server-configured Sandbox identity."""
from dataclasses import asdict, dataclass
from types import MappingProxyType
from uuid import UUID, uuid4

from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from application.use_cases.authorize_tenant_action import authorize_tenant_action
from domains.app_factory.manifest import AppManifest, ManifestError

PREVIEW_PATH = "/v1/sandbox/app-factory/preview"


@dataclass(frozen=True, slots=True)
class AppFactoryEntitlement:
    domain_pack: str
    capabilities: frozenset[str]
    plan: str = "free"

    def __post_init__(self):
        if type(self.capabilities) is not frozenset:
            raise ValueError("Immutable entitlement capabilities required")
        # Validate the complete server grant against the versioned domain catalog.
        AppManifest(uuid4(), uuid4(), self.domain_pack, "grant", "#000000",
                    tuple(self.capabilities), plan=self.plan)


class PreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    brand_name: str = Field(min_length=1, max_length=100)
    brand_color: str = Field(min_length=7, max_length=7)
    capabilities: list[str] = Field(min_length=1, max_length=8)
    publisher_opt_in: StrictBool = False
    ad_slots: list[str] = Field(default_factory=list, max_length=2)


def register_app_factory_routes(app, authenticate, record_access, entitlements):
    grants = dict(entitlements)
    if any(not isinstance(k, UUID) or not k.int
           or not isinstance(v, AppFactoryEntitlement) for k, v in grants.items()):
        raise ValueError("Invalid App Factory entitlement configuration")
    grants = MappingProxyType(grants)

    def authorize(request: Request, actor=Depends(authenticate)):
        context = actor.tenant_context
        try:
            if context is None:
                raise PermissionError("Tenant required")
            authorize_tenant_action(context, actor_kind=actor.actor_kind,
                                    role=actor.role, resource_tenant=context.tenant_id,
                                    action="app_factory.preview")
            grant = grants.get(context.tenant_id)
            if grant is None:
                raise PermissionError("Entitlement required")
        except PermissionError:
            record_access(request, actor, "forbidden")
            raise HTTPException(403, detail="app_factory_access_denied") from None
        record_access(request, actor, "allowed")
        return context, grant

    @app.post(PREVIEW_PATH)
    def preview(body: PreviewRequest, scope=Depends(authorize)):
        context, grant = scope
        try:
            manifest = AppManifest(
                app_id=uuid4(), tenant_id=context.tenant_id,
                domain_pack=grant.domain_pack, plan=grant.plan,
                brand_name=body.brand_name, brand_color=body.brand_color,
                capabilities=tuple(body.capabilities),
                publisher_opt_in=body.publisher_opt_in, ad_slots=tuple(body.ad_slots),
            )
            manifest.validate_scope(authorized_tenant_id=context.tenant_id,
                                    authorized_capabilities=grant.capabilities)
        except ManifestError:
            raise HTTPException(422, detail="invalid_app_manifest") from None
        # Draft ID is ephemeral; no database record, ad activation, or release is created.
        return {"status": "preview_only", "manifest": asdict(manifest)}
