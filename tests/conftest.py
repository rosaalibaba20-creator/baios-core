import pytest


@pytest.fixture(autouse=True)
def isolate_application_database_config(monkeypatch):
    monkeypatch.delenv("BAIOS_DATABASE_URL", raising=False)
