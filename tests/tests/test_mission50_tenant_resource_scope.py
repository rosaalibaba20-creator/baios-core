from uuid import UUID, uuid4
import pytest
from shared.tenant_resource_scope import TenantResourceKey


def test_same_resource_id_in_two_tenants_is_distinct():
    resource = uuid4()
    a, b = TenantResourceKey(uuid4(), resource), TenantResourceKey(uuid4(), resource)
    assert a != b
    assert len({a: 'a', b: 'b'}) == 2
    a.require_scope(a.tenant_id)
    with pytest.raises(PermissionError):
        a.require_scope(b.tenant_id)


@pytest.mark.parametrize('invalid', [None, 'tenant', UUID(int=0)])
def test_invalid_key_rejected(invalid):
    with pytest.raises(ValueError):
        TenantResourceKey(invalid, uuid4())
    with pytest.raises(ValueError):
        TenantResourceKey(uuid4(), invalid)


@pytest.mark.parametrize('scope', [None, 'tenant', UUID(int=0), uuid4()])
def test_invalid_scope_denied(scope):
    with pytest.raises(PermissionError):
        TenantResourceKey(uuid4(), uuid4()).require_scope(scope)
