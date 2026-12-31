import json
import logging
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from psycopg import Error, sql

from bootstrap.container import Container
from domains.contracts.entities.contract import Contract
from domains.contracts.events.contract_created import ContractCreated
from presentation.http_api import create_app


READ_TOKEN = "sandbox-reader-for-tests"
WRITE_TOKEN = "sandbox-writer-for-tests"
READER = {"Authorization": f"Bearer {READ_TOKEN}"}
WRITER = {"Authorization": f"Bearer {WRITE_TOKEN}"}

CONTRACT = {
    "contract_id": "C/HTTP",
    "customer_id": "CU-TEST",
    "title": "قرارداد آزمایشی",
    "start_date": "2026-11-01",
    "end_date": "2027-11-01",
}


LOOKUP = {"contract_id": CONTRACT["contract_id"]}


@pytest.mark.parametrize("backend", ["memory", pytest.param("postgres", marks=pytest.mark.postgres)])
def test_a1_recommendation_uses_read_access_and_does_not_mutate_contract(backend, request):
    url = request.getfixturevalue("postgres_url") if backend == "postgres" else None
    container = Container(url) if url else Container(backend="memory")
    today = datetime.now(UTC).date()
    contract = {
        **CONTRACT,
        "start_date": (today - timedelta(days=5)).isoformat(),
        "end_date": (today + timedelta(days=5)).isoformat(),
    }
    path = "/v1/contracts/recommendations"
    with client_for(container) as client:
        assert client.post("/v1/contracts", json=contract, headers=WRITER).status_code == 200
        before = vars(container.get_contract_use_case.execute(contract["contract_id"])).copy()
        events = [vars(event).copy() for event in container.outbox_repository.get_unprocessed()]
        rejected = client.get(path, params=LOOKUP)
        missing = client.get(path, params={"contract_id": "missing"}, headers=READER)
        result = client.get(path, params=LOOKUP, headers=READER)
        read = client.get("/v1/contracts", params=LOOKUP, headers=READER)

    assert rejected.status_code == 401
    assert missing.status_code == 404
    assert result.status_code == 200
    assert read.status_code == 200
    body = result.json()
    assert set(body) == {"as_of", "recommendation", "reason", "days_until_end"}
    as_of = date.fromisoformat(body["as_of"])
    assert today <= as_of <= datetime.now(UTC).date()
    assert body["recommendation"] == "review_renewal"
    assert body["reason"] == "within_renewal_window"
    assert body["days_until_end"] == (date.fromisoformat(contract["end_date"]) - as_of).days
    after = container.get_contract_use_case.execute(contract["contract_id"])
    assert vars(after) == before
    assert [vars(event) for event in container.outbox_repository.get_unprocessed()] == events
    fresh = Container(url) if url else container
    audit = fresh.repository_provider.access_audit_repository
    expected = (
        (rejected, "recommend", None, "unauthenticated", None),
        (missing, "recommend", "reader", "allowed", 404),
        (result, "recommend", "reader", "allowed", 200),
        (read, "read", "reader", "allowed", 200),
    )
    for response, action, role, decision, code in expected:
        entry = audit.get_by_request_id(UUID(response.headers["X-Request-ID"]))
        assert (entry.action, entry.actor_role, entry.decision, entry.http_status) == (
            action, role, decision, code,
        )


@pytest.mark.postgres
def test_a1_legacy_invalid_dates_return_manual_review_without_echo(postgres_url):
    container = Container(postgres_url)
    invalid_date = "synthetic-invalid-date"
    now = datetime.now(UTC)
    stored = Contract.from_storage(
        contract_id=CONTRACT["contract_id"],
        title=CONTRACT["title"],
        start_date=CONTRACT["start_date"],
        end_date=invalid_date,
        customer=CONTRACT["customer_id"],
        created_at=now,
        updated_at=now,
    )
    container.contract_repository.save(stored)
    with client_for(container) as client:
        response = client.get("/v1/contracts/recommendations", params=LOOKUP, headers=READER)

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"as_of", "recommendation", "reason", "days_until_end"}
    assert (body["recommendation"], body["reason"], body["days_until_end"]) == (
        "check_dates", "invalid_date", None,
    )
    assert invalid_date not in response.text
    fresh = Container(postgres_url)
    assert vars(fresh.contract_repository.get_by_id(stored.id)) == vars(stored)
    assert fresh.outbox_repository.get_unprocessed() == []
    entry = fresh.repository_provider.access_audit_repository.get_by_request_id(
        UUID(response.headers["X-Request-ID"])
    )
    assert (entry.action, entry.decision, entry.http_status) == ("recommend", "allowed", 200)


def test_a1_does_not_read_contract_when_access_audit_fails(monkeypatch, caplog):
    container = Container(backend="memory")

    def audit_failed(_record):
        raise Error("synthetic database detail")

    def unexpected_read(_contract_id):
        pytest.fail("Recommendation read a contract before recording authorization")

    monkeypatch.setattr(container.repository_provider.access_audit_repository, "record", audit_failed)
    monkeypatch.setattr(container.get_contract_use_case, "execute", unexpected_read)
    with client_for(container) as client:
        response = client.get("/v1/contracts/recommendations", params=LOOKUP, headers=READER)

    assert response.status_code == 503
    assert response.json() == {"detail": "audit_unavailable"}
    assert response.headers["X-Request-ID"] in caplog.text
    assert "synthetic database detail" not in caplog.text


def client_for(container):
    return TestClient(
        create_app(container, read_token=READ_TOKEN, write_token=WRITE_TOKEN)
    )


def test_http_factory_requires_both_distinct_tokens(monkeypatch):
    monkeypatch.delenv("BAIOS_SANDBOX_READ_TOKEN", raising=False)
    monkeypatch.delenv("BAIOS_SANDBOX_WRITE_TOKEN", raising=False)
    container = Container(backend="memory")

    with pytest.raises(RuntimeError, match="Configure both"):
        create_app(container, read_token=READ_TOKEN)

    with pytest.raises(RuntimeError, match="distinct"):
        create_app(container, read_token=READ_TOKEN, write_token=READ_TOKEN)


def test_http_routes_enforce_authentication_and_write_permission():
    container = Container(backend="memory")
    with client_for(container) as client:
        read = client.get("/v1/contracts", params=LOOKUP)
        assert read.status_code == 401
        assert read.headers["WWW-Authenticate"] == "Bearer"
        unauthorized = client.post(
            "/v1/contracts", json=CONTRACT, headers={"Authorization": "Bearer invalid"}
        )
        assert unauthorized.status_code == 401
        forbidden = client.post("/v1/contracts", json=CONTRACT, headers=READER)
        assert forbidden.status_code == 403
        assert client.get("/v1/contracts", params=LOOKUP, headers=READER).status_code == 404


def test_business_responses_are_not_cacheable():
    with client_for(Container(backend="memory")) as client:
        responses = (
            (client.post("/v1/contracts", json=CONTRACT, headers=WRITER), 200),
            (client.get("/v1/contracts", params=LOOKUP, headers=READER), 200),
            (client.get("/v1/contracts", params=LOOKUP), 401),
            (client.get("/v1/insurance/renewals", headers=READER), 200),
            (client.get("/v1/insurance/renewals/metrics", headers=READER), 422),
        )
        health = client.get("/health/live")

    for response, status_code in responses:
        assert response.status_code == status_code
        assert response.headers.get("Cache-Control") == "no-store"
    assert health.status_code == 200
    assert "Cache-Control" not in health.headers


def test_http_create_read_and_error_mapping(caplog):
    caplog.set_level(logging.INFO, logger="presentation.http_api")
    with client_for(Container(backend="memory")) as client:
        invalid_shape = client.post(
            "/v1/contracts", json={**CONTRACT, "unexpected": "private"}, headers=WRITER
        )
        assert invalid_shape.status_code == 422
        assert invalid_shape.json() == {"detail": "invalid_request"}

        invalid_domain = client.post(
            "/v1/contracts", json={**CONTRACT, "end_date": "2027-02-30"}, headers=WRITER
        )
        assert invalid_domain.status_code == 422
        assert "end_date" in invalid_domain.json()["detail"]

        created = client.post("/v1/contracts", json=CONTRACT, headers=WRITER)
        assert created.status_code == 200
        assert created.json() == CONTRACT
        assert client.get("/v1/contracts", params=LOOKUP, headers=READER).json() == CONTRACT
        conflict = client.post(
            "/v1/contracts", json={**CONTRACT, "title": "متفاوت"}, headers=WRITER
        )
        assert conflict.status_code == 409
        assert conflict.json() == {"detail": "contract_conflict"}

    assert "action=create actor=writer" in caplog.text
    assert "action=read actor=reader" in caplog.text
    assert WRITE_TOKEN not in caplog.text
    assert CONTRACT["contract_id"] not in caplog.text


@pytest.mark.postgres
def test_postgres_sandbox_identity_audit_and_outbox_recovery(postgres_url, monkeypatch, caplog):
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps([USER, WRITING_SERVICE]))
    user_headers = {"Authorization": "Bearer " + USER["token"]}
    service_headers = {"Authorization": "Bearer " + WRITING_SERVICE["token"]}
    with TestClient(create_app(Container(postgres_url))) as client:
        rejected = client.post("/v1/contracts", json=CONTRACT, headers=user_headers)
        assert rejected.status_code == 403
        assert Container(postgres_url).outbox_repository.get_status_counts()["pending"] == 0
        created = client.post(
            "/v1/contracts", json=CONTRACT,
            headers={**service_headers, "X-Request-ID": "not-a-trusted-id"},
        )
        repeated = client.post("/v1/contracts", json=CONTRACT, headers=service_headers)
        for response in (created, repeated):
            assert response.status_code == 200
            assert response.json() == CONTRACT

    worker = Container(postgres_url)
    pending, = worker.outbox_repository.get_unprocessed()
    assert pending.payload == {"contract_id": CONTRACT["contract_id"]}
    originating_request = UUID(created.headers["X-Request-ID"])
    assert pending.request_id == originating_request
    assert pending.request_id != UUID(repeated.headers["X-Request-ID"])
    assert worker.outbox_repository.get_status_counts()["pending"] == 1

    def temporarily_unavailable(_event):
        raise Error("synthetic consumer outage")

    worker.bus.subscribe(ContractCreated, temporarily_unavailable)
    assert worker.outbox_processor.process_pending() == 0
    restarted = Container(postgres_url)
    assert restarted.outbox_repository.get_status_counts()["retry"] == 1
    assert restarted.outbox_repository.get_by_id(pending.message_id).request_id == originating_request
    observed = []
    restarted.bus.subscribe(ContractCreated, observed.append)
    assert restarted.outbox_processor.process_pending() == 1
    assert [(event.event_id, event.occurred_at) for event in observed] == [
        (pending.message_id, pending.created_at)
    ]

    fresh = Container(postgres_url)
    with TestClient(create_app(fresh)) as client:
        read = client.get("/v1/contracts", params=LOOKUP, headers=user_headers)
    assert read.status_code == 200
    assert read.json() == CONTRACT
    assert fresh.outbox_processor.process_pending() == 0
    assert fresh.outbox_repository.get_status_counts() == {
        "pending": 0,
        "retry": 0,
        "processed": 1,
        "dead_letter": 0,
        "stalled": 0,
    }
    assert fresh.processed_event_repository.exists(pending.message_id)
    delivered = fresh.outbox_repository.get_by_id(pending.message_id)
    assert delivered.attempt_count == 2
    assert delivered.request_id == originating_request
    audit = fresh.repository_provider.access_audit_repository
    expected = (
        (rejected, USER, "forbidden", None),
        (created, WRITING_SERVICE, "allowed", 200),
        (repeated, WRITING_SERVICE, "allowed", 200),
        (read, USER, "allowed", 200),
    )
    request_ids = {UUID(response.headers["X-Request-ID"]) for response, *_ in expected}
    assert len(request_ids) == len(expected)
    for response, actor, decision, code in expected:
        record = audit.get_by_request_id(UUID(response.headers["X-Request-ID"]))
        assert (record.actor_id, record.actor_kind, record.decision, record.http_status) == (
            actor["id"], actor["kind"], decision, code,
        )
        assert actor["token"] not in repr(record)
        assert actor["token"] not in caplog.text


@pytest.mark.postgres
@pytest.mark.parametrize(
    ("path", "action", "params", "table"),
    [
        ("/v1/contracts", "read", LOOKUP, "baios_contracts"),
        ("/v1/contracts/recommendations", "recommend", LOOKUP, "baios_contracts"),
        (
            "/v1/insurance/renewals/metrics",
            "renewals_metrics",
            {"from_date": "2020-01-01", "to_date": "2020-01-31"},
            "baios_insurance_policies",
        ),
    ],
)
def test_http_database_failure_has_no_private_details(postgres_url, path, action, params, table, caplog):
    container = Container(postgres_url)
    with container.database_provider.session.cursor() as cursor:
        cursor.execute(sql.SQL("DROP TABLE {}").format(sql.Identifier(table)))
    with client_for(container) as client:
        response = client.get(path, params=params, headers=READER)
    assert response.status_code == 503
    assert response.json() == {"detail": "database_unavailable"}
    request_id = response.headers["X-Request-ID"]
    assert caplog.messages == [f"Sandbox database operation failed request_id={request_id}"]
    record = Container(postgres_url).repository_provider.access_audit_repository.get_by_request_id(
        UUID(request_id)
    )
    assert (record.action, record.decision, record.http_status) == (action, "allowed", 503)


def test_http_audit_failure_denies_new_business_actions(monkeypatch, caplog):
    container = Container(backend="memory")

    def unavailable(_decision):
        raise Error("private database detail")

    monkeypatch.setattr(
        container.repository_provider.access_audit_repository, "record", unavailable
    )
    with client_for(container) as client:
        writer = client.post("/v1/contracts", json=CONTRACT, headers=WRITER)
        assert writer.status_code == 503
        assert writer.json() == {"detail": "audit_unavailable"}
        assert client.post("/v1/contracts", json=CONTRACT, headers=READER).status_code == 403
        assert client.get("/v1/contracts", params=LOOKUP).status_code == 401

    assert container.get_contract_use_case.execute(CONTRACT["contract_id"]) is None
    assert "Sandbox audit write failed" in caplog.text
    assert writer.headers["X-Request-ID"] in caplog.text
    assert "private database detail" not in caplog.text


@pytest.mark.postgres
def test_postgres_audit_failure_blocks_create_until_recovery(postgres_url, caplog):
    container = Container(postgres_url)
    session = container.database_provider.session
    with session.cursor() as cursor:
        cursor.execute(
            "ALTER TABLE baios_access_audit ADD CONSTRAINT synthetic_audit_outage "
            "CHECK (action <> 'create')"
        )

    with client_for(container) as client:
        blocked = client.post("/v1/contracts", json=CONTRACT, headers=WRITER)
        assert blocked.status_code == 503
        assert blocked.json() == {"detail": "audit_unavailable"}
        assert blocked.headers["X-Request-ID"] in caplog.text
        assert "synthetic_audit_outage" not in caplog.text
        assert container.get_contract_use_case.execute(CONTRACT["contract_id"]) is None
        assert container.outbox_repository.get_unprocessed() == []
        audit = container.repository_provider.access_audit_repository
        assert audit.get_by_request_id(UUID(blocked.headers["X-Request-ID"])) is None

        with session.cursor() as cursor:
            cursor.execute("ALTER TABLE baios_access_audit DROP CONSTRAINT synthetic_audit_outage")
        created = client.post("/v1/contracts", json=CONTRACT, headers=WRITER)
        repeated = client.post("/v1/contracts", json=CONTRACT, headers=WRITER)
        assert created.status_code == repeated.status_code == 200
        assert created.json() == repeated.json() == CONTRACT

    fresh = Container(postgres_url)
    event, = fresh.outbox_repository.get_unprocessed()
    assert event.payload == {"contract_id": CONTRACT["contract_id"]}
    audit = fresh.repository_provider.access_audit_repository
    for response in (created, repeated):
        entry = audit.get_by_request_id(UUID(response.headers["X-Request-ID"]))
        assert (entry.action, entry.decision, entry.http_status) == ("create", "allowed", 200)


@pytest.mark.postgres
def test_http_access_decisions_are_retrievable_from_a_fresh_container(postgres_url):
    with client_for(Container(postgres_url)) as client:
        rejected = client.get(
            "/v1/contracts", params=LOOKUP, headers={"X-Request-ID": "client-chosen"}
        )
        forbidden = client.post("/v1/contracts", json=CONTRACT, headers=READER)
        created = client.post("/v1/contracts", json=CONTRACT, headers=WRITER)
        read = client.get("/v1/contracts", params=LOOKUP, headers=READER)

    expected = (
        (rejected, 401, "read", None, "unauthenticated"),
        (forbidden, 403, "create", "reader", "forbidden"),
        (created, 200, "create", "writer", "allowed"),
        (read, 200, "read", "reader", "allowed"),
    )
    repository = Container(postgres_url).repository_provider.access_audit_repository
    request_ids = set()
    for response, code, action, actor, decision in expected:
        assert response.status_code == code
        request_id = UUID(response.headers["X-Request-ID"])
        request_ids.add(request_id)
        record = repository.get_by_request_id(request_id)
        assert vars(record) == {
            "request_id": request_id,
            "action": action,
            "actor_role": actor,
            "decision": decision,
            "occurred_at": record.occurred_at,
            "actor_id": None,
            "actor_kind": None,
            "http_status": code if decision == "allowed" else None,
        }
        assert record.occurred_at.utcoffset() is not None
    assert len(request_ids) == len(expected)


USER = {"id": "test-user", "kind": "user", "role": "reader", "token": "synthetic-user-key"}
SERVICE = {
    "id": "test-service", "kind": "service", "role": "reader", "token": "synthetic-service-key"
}
WRITING_SERVICE = {**SERVICE, "role": "writer"}


@pytest.mark.parametrize("backend", ["memory", pytest.param("postgres", marks=pytest.mark.postgres)])
def test_independent_identities_and_revocation(backend, request, monkeypatch, caplog):
    url = request.getfixturevalue("postgres_url") if backend == "postgres" else None
    container = Container(url) if url else Container(backend="memory")
    def configure(*entries):
        monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps(entries))
        return TestClient(create_app(container))

    def headers(identity):
        return {"Authorization": "Bearer " + identity["token"], "X-Actor-ID": "forged-id"}

    monkeypatch.setenv("BAIOS_SANDBOX_READ_TOKEN", READ_TOKEN)
    caplog.set_level(logging.INFO, logger="presentation.http_api")
    with configure(WRITING_SERVICE) as client:
        created = client.post("/v1/contracts", json=CONTRACT, headers=headers(WRITING_SERVICE))

    with configure(USER, SERVICE) as client:
        user = client.get("/v1/contracts", params=LOOKUP, headers=headers(USER))
        service = client.get("/v1/contracts", params=LOOKUP, headers=headers(SERVICE))
        forbidden = client.post("/v1/contracts", json=CONTRACT, headers=headers(USER))
        legacy = client.get("/v1/contracts", params=LOOKUP, headers=READER)

    with configure(SERVICE) as client:
        revoked = client.get("/v1/contracts", params=LOOKUP, headers=headers(USER))
        unaffected = client.get("/v1/contracts", params=LOOKUP, headers=headers(SERVICE))

    fresh = Container(url) if url else container
    repository = fresh.repository_provider.access_audit_repository
    expected = (
        (created, 200, WRITING_SERVICE, "allowed"),
        (user, 200, USER, "allowed"),
        (service, 200, SERVICE, "allowed"),
        (forbidden, 403, USER, "forbidden"),
        (legacy, 401, None, "unauthenticated"),
        (revoked, 401, None, "unauthenticated"),
        (unaffected, 200, SERVICE, "allowed"),
    )
    for response, code, identity, decision in expected:
        assert response.status_code == code
        record = repository.get_by_request_id(UUID(response.headers["X-Request-ID"]))
        assert (record.actor_id, record.actor_kind, record.actor_role, record.decision) == (
            identity["id"] if identity else None,
            identity["kind"] if identity else None,
            identity["role"] if identity else None,
            decision,
        )
        for token in (USER["token"], SERVICE["token"], READ_TOKEN):
            assert token not in repr(record)
            assert token not in response.text
            assert token not in caplog.text


@pytest.mark.parametrize(
    "entries",
    [
        [],
        [USER, {**SERVICE, "id": USER["id"]}],
        [USER, {**SERVICE, "token": USER["token"]}],
        [{**USER, "role": "admin"}],
        [{**USER, "token": "contains spaces"}],
    ],
)
def test_invalid_identity_configuration_fails_closed(entries, monkeypatch):
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps(entries))
    monkeypatch.setenv("BAIOS_SANDBOX_READ_TOKEN", READ_TOKEN)
    monkeypatch.setenv("BAIOS_SANDBOX_WRITE_TOKEN", WRITE_TOKEN)
    with pytest.raises(RuntimeError) as error:
        create_app(Container(backend="memory"))
    assert USER["token"] not in str(error.value)


@pytest.mark.parametrize("backend", ["memory", pytest.param("postgres", marks=pytest.mark.postgres)])
def test_audit_keeps_authorization_and_operation_outcome(backend, request):
    url = request.getfixturevalue("postgres_url") if backend == "postgres" else None
    container = Container(url) if url else Container(backend="memory")
    with client_for(container) as client:
        created = client.post("/v1/contracts", json=CONTRACT, headers=WRITER)
        conflicted = client.post("/v1/contracts", json={**CONTRACT, "title": "Changed"}, headers=WRITER)
        missing = client.get("/v1/contracts", params={"contract_id": "MISSING"}, headers=READER)
        invalid = client.post("/v1/contracts", json={**CONTRACT, "unexpected": "private"}, headers=WRITER)
        forbidden = client.post("/v1/contracts", json=CONTRACT, headers=READER)

    fresh = Container(url) if url else container
    audit = fresh.repository_provider.access_audit_repository
    for response, code in ((created, 200), (conflicted, 409), (missing, 404), (invalid, 422)):
        assert response.status_code == code
        request_id = UUID(response.headers["X-Request-ID"])
        audit.record_outcome(request_id, 500)
        entry = audit.get_by_request_id(request_id)
        assert (entry.decision, entry.http_status) == ("allowed", code)

    assert forbidden.status_code == 403
    request_id = UUID(forbidden.headers["X-Request-ID"])
    audit.record_outcome(request_id, 500)
    entry = audit.get_by_request_id(request_id)
    assert (entry.decision, entry.http_status) == ("forbidden", None)


def test_failed_audit_outcome_keeps_business_result(monkeypatch, caplog):
    container = Container(backend="memory")
    audit = container.repository_provider.access_audit_repository

    def unavailable(_request_id, _http_status):
        raise Error("private database detail")

    monkeypatch.setattr(audit, "record_outcome", unavailable)
    with client_for(container) as client:
        response = client.post("/v1/contracts", json=CONTRACT, headers=WRITER)

    assert response.status_code == 200
    assert response.json() == CONTRACT
    assert container.get_contract_use_case.execute(CONTRACT["contract_id"]) is not None
    request_id = UUID(response.headers["X-Request-ID"])
    record = audit.get_by_request_id(request_id)
    assert (record.decision, record.http_status) == ("allowed", None)
    assert f"Sandbox audit outcome write failed request_id={request_id} status=200" in caplog.text
    assert "private database detail" not in caplog.text
    assert WRITE_TOKEN not in caplog.text
    assert CONTRACT["contract_id"] not in caplog.text


@pytest.mark.postgres
def test_postgres_audit_outcome_failure_keeps_commit_and_replay_safe(postgres_url, caplog):
    container = Container(postgres_url)
    session = container.database_provider.session
    with session.cursor() as cursor:
        cursor.execute(
            "ALTER TABLE baios_access_audit ADD CONSTRAINT synthetic_outcome_outage "
            "CHECK (http_status IS NULL)"
        )

    with client_for(container) as client:
        created = client.post("/v1/contracts", json=CONTRACT, headers=WRITER)
        assert created.status_code == 200
        assert created.json() == CONTRACT
        request_id = UUID(created.headers["X-Request-ID"])
        assert f"Sandbox audit outcome write failed request_id={request_id} status=200" in caplog.text
        assert "synthetic_outcome_outage" not in caplog.text

        fresh = Container(postgres_url)
        audit = fresh.repository_provider.access_audit_repository
        entry = audit.get_by_request_id(request_id)
        assert (entry.action, entry.decision, entry.http_status) == ("create", "allowed", None)
        assert fresh.get_contract_use_case.execute(CONTRACT["contract_id"]).id == CONTRACT["contract_id"]
        pending, = fresh.outbox_repository.get_unprocessed()
        assert pending.payload == {"contract_id": CONTRACT["contract_id"]}

        with session.cursor() as cursor:
            cursor.execute("ALTER TABLE baios_access_audit DROP CONSTRAINT synthetic_outcome_outage")
        repeated = client.post("/v1/contracts", json=CONTRACT, headers=WRITER)

    assert repeated.status_code == 200
    assert repeated.json() == CONTRACT
    event, = fresh.outbox_repository.get_unprocessed()
    assert event.message_id == pending.message_id
    entry = audit.get_by_request_id(UUID(repeated.headers["X-Request-ID"]))
    assert (entry.action, entry.decision, entry.http_status) == ("create", "allowed", 200)


@pytest.mark.postgres
def test_postgres_http_rolls_back_contract_when_outbox_insert_fails(postgres_url, caplog):
    container = Container(postgres_url)
    session = container.database_provider.session
    with session.cursor() as cursor:
        cursor.execute(
            "ALTER TABLE baios_outbox ADD CONSTRAINT synthetic_outbox_outage CHECK (false)"
        )

    with client_for(container) as client:
        failed = client.post("/v1/contracts", json=CONTRACT, headers=WRITER)
        assert failed.status_code == 503
        assert failed.json() == {"detail": "database_unavailable"}
        assert "synthetic_outbox_outage" not in caplog.text

        fresh = Container(postgres_url)
        assert fresh.get_contract_use_case.execute(CONTRACT["contract_id"]) is None
        assert fresh.outbox_repository.get_unprocessed() == []
        audit = fresh.repository_provider.access_audit_repository
        record = audit.get_by_request_id(UUID(failed.headers["X-Request-ID"]))
        assert (record.action, record.decision, record.http_status) == ("create", "allowed", 503)

        with session.cursor() as cursor:
            cursor.execute("ALTER TABLE baios_outbox DROP CONSTRAINT synthetic_outbox_outage")
        created = client.post("/v1/contracts", json=CONTRACT, headers=WRITER)

    assert created.status_code == 200
    assert created.json() == CONTRACT
    event, = fresh.outbox_repository.get_unprocessed()
    assert event.payload == {"contract_id": CONTRACT["contract_id"]}
    result = audit.get_by_request_id(UUID(created.headers["X-Request-ID"]))
    assert (result.action, result.decision, result.http_status) == ("create", "allowed", 200)


@pytest.mark.parametrize("backend", ["memory", pytest.param("postgres", marks=pytest.mark.postgres)])
@pytest.mark.parametrize("field", ["contract_id", "customer_id"])
def test_http_rejects_blank_contract_identifiers_without_side_effects(backend, field, request):
    url = request.getfixturevalue("postgres_url") if backend == "postgres" else None
    container = Container(url) if url else Container(backend="memory")
    event_deliveries = []
    container.bus.subscribe(ContractCreated, event_deliveries.append)
    data = {**CONTRACT, field: " \t "}
    with client_for(container) as client:
        rejected = client.post("/v1/contracts", json=data, headers=WRITER)
        assert rejected.status_code == 422
        assert rejected.json() == {"detail": f"{field} must contain non-whitespace text."}
    audit = container.repository_provider.access_audit_repository
    decision = audit.get_by_request_id(UUID(rejected.headers["X-Request-ID"]))
    assert (decision.action, decision.decision, decision.http_status) == ("create", "allowed", 422)
    assert container.get_contract_use_case.execute(data["contract_id"]) is None
    assert container.outbox_repository.get_unprocessed() == []
    assert event_deliveries == []


@pytest.mark.parametrize("backend", ["memory", pytest.param("postgres", marks=pytest.mark.postgres)])
def test_identifier_validation_keeps_exact_keys_and_old_records_readable(backend, request):
    url = request.getfixturevalue("postgres_url") if backend == "postgres" else None
    container = Container(url) if url else Container(backend="memory")
    deliveries = []
    container.bus.subscribe(ContractCreated, deliveries.append)
    legacy = {**CONTRACT, "contract_id": "  ", "customer_id": " "}
    created = datetime(2026, 11, 1, tzinfo=UTC)
    row = Contract.from_storage(
        contract_id=legacy["contract_id"],
        title=legacy["title"],
        start_date=legacy["start_date"],
        end_date=legacy["end_date"],
        customer=legacy["customer_id"],
        created_at=created,
        updated_at=created,
    )
    container.contract_repository.save(row)
    current = {**CONTRACT, "contract_id": " C/HTTP ", "customer_id": " CU-TEST "}

    with client_for(container) as client:
        read_legacy = client.get("/v1/contracts", params={"contract_id": legacy["contract_id"]}, headers=READER)
        assert read_legacy.status_code == 200
        assert read_legacy.json() == legacy
        for response in (
            client.post("/v1/contracts", json=current, headers=WRITER),
            client.post("/v1/contracts", json=current, headers=WRITER),
            client.get("/v1/contracts", params={"contract_id": current["contract_id"]}, headers=READER),
        ):
            assert response.status_code == 200
            assert response.json() == current
        assert client.get("/v1/contracts", params=LOOKUP, headers=READER).status_code == 404

    if backend == "postgres":
        event, = container.outbox_repository.get_unprocessed()
        assert event.payload == {"contract_id": current["contract_id"]}
    else:
        assert [event.contract_id for event in deliveries] == [current["contract_id"]]


@pytest.mark.postgres
def test_contract_http_post_insert_failure_preserves_origin_trace(postgres_url, monkeypatch, caplog):
    """L4: rollback, authorization and trace continuity across recovery and replay."""
    container = Container(postgres_url)
    original_save = container.outbox_repository.save

    def save_then_fail(message):
        original_save(message)
        raise Error("synthetic failure after contract Outbox insert")

    with client_for(container) as client:
        denied = client.post("/v1/contracts", json=CONTRACT, headers=READER)
        assert denied.status_code == 403
        with monkeypatch.context() as patch:
            patch.setattr(container.outbox_repository, "save", save_then_fail)
            failed = client.post("/v1/contracts", json=CONTRACT, headers=WRITER)
        assert failed.status_code == 503
        assert failed.json() == {"detail": "database_unavailable"}
        assert "synthetic failure after contract Outbox insert" not in caplog.text

    fresh = Container(postgres_url)
    assert fresh.get_contract_use_case.execute(CONTRACT["contract_id"]) is None
    assert fresh.outbox_repository.get_unprocessed() == []

    with client_for(fresh) as client:
        created = client.post("/v1/contracts", json=CONTRACT, headers=WRITER)
        repeated = client.post("/v1/contracts", json=CONTRACT, headers=WRITER)
        conflicted = client.post(
            "/v1/contracts", json={**CONTRACT, "title": "Synthetic conflict"}, headers=WRITER
        )
        read = client.get("/v1/contracts", params=LOOKUP, headers=READER)
    assert created.status_code == repeated.status_code == read.status_code == 200
    assert created.json() == repeated.json() == read.json() == CONTRACT
    assert conflicted.status_code == 409

    reopened = Container(postgres_url)
    event, = reopened.outbox_repository.get_unprocessed()
    assert event.payload == {"contract_id": CONTRACT["contract_id"]}
    assert event.request_id == UUID(created.headers["X-Request-ID"])
    audit = reopened.repository_provider.access_audit_repository
    cases = (
        (denied, "create", "forbidden", None),
        (failed, "create", "allowed", 503),
        (created, "create", "allowed", 200),
        (repeated, "create", "allowed", 200),
        (conflicted, "create", "allowed", 409),
        (read, "read", "allowed", 200),
    )
    request_ids = {UUID(response.headers["X-Request-ID"]) for response, *_ in cases}
    assert len(request_ids) == len(cases)
    for response, action, decision, status in cases:
        entry = audit.get_by_request_id(UUID(response.headers["X-Request-ID"]))
        assert (entry.action, entry.decision, entry.http_status) == (action, decision, status)
