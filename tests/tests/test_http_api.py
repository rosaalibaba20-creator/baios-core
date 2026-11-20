import logging

import pytest
from fastapi.testclient import TestClient

from bootstrap.container import Container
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
def test_http_replay_and_read_through_postgres(postgres_url):
    with client_for(Container(postgres_url)) as client:
        for _ in range(2):
            response = client.post("/v1/contracts", json=CONTRACT, headers=WRITER)
            assert response.status_code == 200
            assert response.json() == CONTRACT

    fresh = Container(postgres_url)
    with client_for(fresh) as client:
        assert client.get("/v1/contracts", params=LOOKUP, headers=READER).json() == CONTRACT

    pending, = fresh.outbox_repository.get_unprocessed()
    assert pending.payload == {"contract_id": CONTRACT["contract_id"]}


@pytest.mark.postgres
def test_http_database_failure_has_no_private_details(empty_postgres_url):
    with client_for(Container(empty_postgres_url)) as client:
        response = client.get("/v1/contracts", params=LOOKUP, headers=READER)
    assert response.status_code == 503
    assert response.json() == {"detail": "database_unavailable"}
