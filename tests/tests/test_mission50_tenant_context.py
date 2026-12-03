from uuid import UUID, uuid4
from dataclasses import FrozenInstanceError
import pytest
from shared.tenant_context import TenantContext


def test_same_tenant_allowed():
    tenant = uuid4()
    assert TenantContext(tenant, uuid4()).require_tenant(tenant) is None


@pytest.mark.parametrize('resource', [None, 'invalid', UUID(int=0), uuid4()])
def test_cross_tenant_denied(resource):
    with pytest.raises(PermissionError):
        TenantContext(uuid4(), uuid4()).require_tenant(resource)


@pytest.mark.parametrize('invalid', [None, 'invalid', UUID(int=0)])
def test_missing_identity_denied(invalid):
    with pytest.raises(ValueError):
        TenantContext(invalid, uuid4())
    with pytest.raises(ValueError):
        TenantContext(uuid4(), invalid)


def test_scope_immutable():
    scope = TenantContext(uuid4(), uuid4())
    with pytest.raises(FrozenInstanceError):
        scope.tenant_id = uuid4()
