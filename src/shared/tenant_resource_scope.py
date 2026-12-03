"""Composite resource keys for tenant-scoped adapters; not a persistence adapter."""
from dataclasses import dataclass
from uuid import UUID


def _validate(value: UUID) -> None:
    if not isinstance(value, UUID) or value.int == 0:
        raise ValueError('Nonzero UUID required')


@dataclass(frozen=True, slots=True)
class TenantResourceKey:
    tenant_id: UUID
    resource_id: UUID

    def __post_init__(self):
        _validate(self.tenant_id)
        _validate(self.resource_id)

    def require_scope(self, authenticated_tenant: UUID) -> None:
        if not isinstance(authenticated_tenant, UUID) or authenticated_tenant != self.tenant_id:
            raise PermissionError('Resource unavailable')
