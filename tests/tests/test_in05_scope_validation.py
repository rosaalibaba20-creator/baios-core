"""Unit tests verifying OutcomeStore rejects nil tenant_id and nil actor UUIDs."""

from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from infrastructure.outcome_store import OutcomeStore

_NIL = UUID(int=0)


def test_outcome_store_rejects_nil_tenant_id():
    projection = SimpleNamespace(session=object(), tenant_id=_NIL)
    with pytest.raises(ValueError, match="tenant_id"):
        OutcomeStore(projection, uuid4(), "owner")


def test_outcome_store_rejects_nil_actor():
    projection = SimpleNamespace(session=object(), tenant_id=uuid4())
    with pytest.raises(ValueError, match="actor"):
        OutcomeStore(projection, _NIL, "owner")


def test_outcome_store_accepts_non_nil_uuids():
    tenant = uuid4()
    actor = uuid4()
    projection = SimpleNamespace(session=object(), tenant_id=tenant)
    store = OutcomeStore(projection, str(actor), "owner")
    assert store.tenant == tenant
    assert store.actor == actor


def test_outcome_projection_rejects_nil_and_accepts_valid_tenant_id():
    from infrastructure.outcome_projection import OutcomeProjection

    with pytest.raises(ValueError, match="tenant_id"):
        OutcomeProjection(object(), _NIL)

    tenant = uuid4()
    projection = OutcomeProjection(object(), str(tenant))
    assert projection.tenant_id == tenant
