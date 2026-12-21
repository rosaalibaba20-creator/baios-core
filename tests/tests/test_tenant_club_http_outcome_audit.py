"""Scoped club requests must leave an operator-audit decision AND outcome.

Regression for the L4 API observability gap (matrix row API-4): tenant-club
routes recorded only the tenant-scoped decision in ``baios_tenant_audit``.
The request middleware records the final HTTP status only for requests whose
decision went through ``record_access``, so scoped enroll/lookup/report
requests had no recorded outcome and were invisible to ``audit-trace``.
Synthetic identities and member data only.
"""

import json
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from bootstrap.container import Container
from infrastructure.tenancy.customer_club import create_tenant_club_schema
from infrastructure.tenancy.postgres import PostgresTenantRepository, create_tenant_schema
from presentation.http_api import create_app
from presentation.tenant_club_api import LOOKUP, MEMBERS, REPORT
from shared.tenant_context import TenantContext

REPORT_DATES = {"from_date": "2020-01-01", "to_date": "2090-01-01"}


def _identity(tenant, role):
    return {"id": str(uuid4()), "kind": "user", "role": role,
            "tenant_id": str(tenant), "token": f"synthetic-{uuid4()}"}


def _headers(actor):
    return {"Authorization": f"Bearer {actor['token']}"}


@pytest.mark.postgres
def test_scoped_club_decisions_record_http_outcome(postgres_url, monkeypatch):
    container = Container(postgres_url)
    session = container.database_provider.session
    container.unit_of_work.run(lambda: create_tenant_schema(session))
    container.unit_of_work.run(lambda: create_tenant_club_schema(session))
    tenant = uuid4()
    writer, owner = _identity(tenant, "writer"), _identity(tenant, "owner")
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps([writer, owner]))
    access_audit = container.repository_provider.access_audit_repository
    tenant_audit = PostgresTenantRepository(session, TenantContext(tenant, UUID(writer["id"])))
    mobile = "۰۹۰۰۰۰۰۰۰۰۷"

    with TestClient(create_app(container, enable_tenant_club=True)) as client:
        enrolled = client.post(
            MEMBERS,
            json={"mobile": mobile, "consent": True, "policy_version": "sandbox-v1",
                  "operation_id": str(uuid4()), "first_name": "ساختگی"},
            headers=_headers(writer),
        )
        assert enrolled.status_code == 200
        # Allowed decision, but the member does not exist yet for a second
        # synthetic number: outcome must be the real 404, not the decision.
        missing = client.post(LOOKUP, json={"mobile": "۰۹۰۰۰۰۰۰۰۰۸"}, headers=_headers(writer))
        assert missing.status_code == 404
        denied_report = client.get(REPORT, params=REPORT_DATES, headers=_headers(writer))
        assert denied_report.status_code == 403
        owner_report = client.get(REPORT, params=REPORT_DATES, headers=_headers(owner))
        assert owner_report.status_code == 200

    enrolled_record = access_audit.get_by_request_id(UUID(enrolled.headers["X-Request-ID"]))
    assert enrolled_record is not None
    assert enrolled_record.action == "tenant_club_enroll"
    assert enrolled_record.decision == "allowed"
    assert enrolled_record.http_status == 200
    assert enrolled_record.actor_id == writer["id"]
    # The tenant-scoped decision evidence is unchanged.
    assert tenant_audit.get_audit(UUID(enrolled.headers["X-Request-ID"])) == {
        "actor_id": UUID(writer["id"]), "action": "member.enroll:allowed",
    }

    missing_record = access_audit.get_by_request_id(UUID(missing.headers["X-Request-ID"]))
    assert missing_record.action == "tenant_club_lookup"
    assert missing_record.decision == "allowed"
    assert missing_record.http_status == 404

    # Forbidden decisions are recorded with no outcome, matching the legacy
    # unscoped routes (record_outcome only completes allowed decisions).
    denied_record = access_audit.get_by_request_id(UUID(denied_report.headers["X-Request-ID"]))
    assert denied_record.action == "tenant_club_report"
    assert denied_record.decision == "forbidden"
    assert denied_record.http_status is None

    owner_record = access_audit.get_by_request_id(UUID(owner_report.headers["X-Request-ID"]))
    assert owner_record.action == "tenant_club_report"
    assert owner_record.decision == "allowed"
    assert owner_record.http_status == 200
    assert owner_record.actor_id == owner["id"]
