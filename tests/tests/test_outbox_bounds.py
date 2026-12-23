"""Unit tests for bounded trace_request and validated get_pending_ids limits."""

from uuid import uuid4

import pytest

from infrastructure.outbox.postgres_outbox_repository import PostgresOutboxRepository


class _Cursor:
    def __init__(self, rows):
        self.rows = rows
        self.executed = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params=()):
        self.executed.append((sql, params))

    def fetchall(self):
        return list(self.rows)

    def __iter__(self):
        return iter(self.rows)


class _Session:
    def __init__(self, rows=()):
        self.cursor_obj = _Cursor(rows)

    def is_active(self):
        return True

    def cursor(self):
        return self.cursor_obj


def _make_repo(rows=()):
    repo = object.__new__(PostgresOutboxRepository)
    repo.session = _Session(rows)
    return repo


@pytest.mark.parametrize("bad_limit", [0, -1, 1001, True, False, 1.5, "10"])
def test_trace_request_rejects_invalid_limit_without_sql(bad_limit):
    repo = _make_repo()
    with pytest.raises(ValueError, match="Trace limit"):
        repo.trace_request(uuid4(), limit=bad_limit)
    assert repo.session.cursor_obj.executed == []


def test_trace_request_applies_default_and_explicit_limit():
    request_id = uuid4()
    repo = _make_repo([{"message_id": "m1", "processed": False, "dead_letter": False, "attempt_count": 0}])
    rows = repo.trace_request(request_id)
    assert len(rows) == 1
    sql, params = repo.session.cursor_obj.executed[0]
    assert "LIMIT %s" in sql
    assert params == (request_id, 100)

    repo.trace_request(request_id, limit=25)
    assert repo.session.cursor_obj.executed[1][1] == (request_id, 25)


@pytest.mark.parametrize("bad_limit", [0, -5, True, False, 2.0, "5"])
def test_get_pending_ids_rejects_invalid_limit_without_sql(bad_limit):
    repo = _make_repo()
    with pytest.raises(ValueError, match="Pending batch limit"):
        repo.get_pending_ids(limit=bad_limit)
    assert repo.session.cursor_obj.executed == []


def test_get_pending_ids_allows_none_and_positive_int():
    repo = _make_repo([{"message_id": "m1"}])
    assert repo.get_pending_ids() == ["m1"]
    assert repo.session.cursor_obj.executed[0][1] == (None,)
    assert repo.get_pending_ids(limit=10) == ["m1"]
    assert repo.session.cursor_obj.executed[1][1] == (10,)


def _make_scoped_outbox(rows=()):
    from infrastructure.tenancy.synthetic_journey import _ScopedJourneyOutbox

    outbox = object.__new__(_ScopedJourneyOutbox)
    outbox.session = _Session(rows)
    outbox.tenant_id = uuid4()
    return outbox


@pytest.mark.parametrize("bad_limit", [0, -1, 1001, True, False, 1.5, "10"])
def test_scoped_trace_request_rejects_invalid_limit_without_sql(bad_limit):
    outbox = _make_scoped_outbox()
    with pytest.raises(ValueError, match="Trace limit"):
        outbox.trace_request(uuid4(), limit=bad_limit)
    assert outbox.session.cursor_obj.executed == []


def test_scoped_trace_request_applies_default_and_explicit_limit():
    request_id = uuid4()
    outbox = _make_scoped_outbox([{"message_id": "m1"}])
    assert len(outbox.trace_request(request_id)) == 1
    sql, params = outbox.session.cursor_obj.executed[0]
    assert "LIMIT %s" in sql
    assert params == (outbox.tenant_id, request_id, 100)

    outbox.trace_request(request_id, limit=10)
    assert outbox.session.cursor_obj.executed[1][1] == (outbox.tenant_id, request_id, 10)
