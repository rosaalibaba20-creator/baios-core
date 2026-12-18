"""Real PostgreSQL acceptance: durability, concurrency, migration and fail-closed."""

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from psycopg import OperationalError

from application.budget_ledger import (
    AI_CALL_SCOPE,
    MISSION_EXECUTION_SCOPE,
    STATUS_COMMITTED,
    STATUS_REFUNDED,
    BudgetLedgerUnavailable,
)
from bootstrap.container import Container
from infrastructure.budget_ledger_postgres import PostgresBudgetLedger
from infrastructure.database.schemas import postgres_schema

pytestmark = pytest.mark.postgres


def make_ledger(url):
    return PostgresBudgetLedger(Container(url).database_provider.session)


def reserve(ledger, tenant, key, *, limit=2, window=3600, scope=MISSION_EXECUTION_SCOPE, now=None):
    return ledger.reserve(tenant_id=tenant, scope=scope, idempotency_key=key,
                          limit=limit, window_seconds=window, now=now)


def test_ledger_survives_restart_and_enforces_idempotency_refund_and_scope(postgres_url):
    tenant, other = uuid4(), uuid4()
    writer = make_ledger(postgres_url)
    first = reserve(writer, tenant, "first", limit=2)
    second = reserve(writer, tenant, "second", limit=2)
    assert first and second
    assert writer.commit(tenant_id=tenant, scope=MISSION_EXECUTION_SCOPE, idempotency_key="first")
    # Fresh container/session: no process memory can be involved.
    restarted = make_ledger(postgres_url)
    again = reserve(restarted, tenant, "first", limit=2)
    assert again.ledger_id == first.ledger_id
    assert again.status == STATUS_COMMITTED
    assert reserve(restarted, tenant, "third", limit=2) is None
    assert not restarted.refund(tenant_id=tenant, scope=MISSION_EXECUTION_SCOPE, idempotency_key="first")
    assert restarted.refund(tenant_id=tenant, scope=MISSION_EXECUTION_SCOPE, idempotency_key="second")
    refunded = reserve(restarted, tenant, "second", limit=2)
    assert refunded.ledger_id == second.ledger_id and refunded.status == STATUS_REFUNDED
    assert not restarted.commit(tenant_id=tenant, scope=MISSION_EXECUTION_SCOPE, idempotency_key="second")
    assert reserve(restarted, tenant, "third", limit=2)
    assert reserve(restarted, other, "first", limit=2)
    assert reserve(restarted, tenant, "first", limit=2, scope=AI_CALL_SCOPE)


def test_ledger_database_clock_and_window_expiry(postgres_url):
    ledger = make_ledger(postgres_url)
    tenant = uuid4()
    with ledger.session.cursor() as cursor:
        cursor.execute("SELECT clock_timestamp() AS now")
        before = cursor.fetchone()["now"]
    record = reserve(ledger, tenant, "actual-db-clock", limit=1, window=60)
    with ledger.session.cursor() as cursor:
        cursor.execute("SELECT clock_timestamp() AS now")
        after = cursor.fetchone()["now"]
    assert before <= record.reserved_at <= after
    assert record.expires_at == record.reserved_at + timedelta(seconds=60)
    assert reserve(ledger, tenant, "blocked", limit=1, window=60) is None
    # Deterministic expiry test, no sleep and no production clock override.
    t = datetime(2026, 12, 7, tzinfo=UTC)
    other = uuid4()
    assert reserve(ledger, other, "old", limit=1, window=10, now=t)
    assert reserve(ledger, other, "not-yet", limit=1, window=10, now=t + timedelta(seconds=9)) is None
    assert reserve(ledger, other, "new", limit=1, window=10, now=t + timedelta(seconds=10))


def test_two_simultaneous_connections_cannot_duplicate_key(postgres_url):
    tenant = uuid4()
    ready = Barrier(2)

    def contender():
        ledger = make_ledger(postgres_url)
        ready.wait(timeout=5)
        return reserve(ledger, tenant, "same-key", limit=1)

    with ThreadPoolExecutor(max_workers=2) as pool:
        attempts = [pool.submit(contender) for _ in range(2)]
        records = [f.result(timeout=15) for f in attempts]
    assert records[0].ledger_id == records[1].ledger_id
    assert reserve(make_ledger(postgres_url), tenant, "different", limit=1) is None


# Execute two independent Python processes, not two objects in one memory space.
_WORKER = r'''
import json, os, sys
from uuid import UUID
from application.budget_ledger import MISSION_EXECUTION_SCOPE
from bootstrap.container import Container
from infrastructure.budget_ledger_postgres import PostgresBudgetLedger
ledger = PostgresBudgetLedger(Container(os.environ["BAIOS_TEST_LEDGER_URL"]).database_provider.session)
tenant = UUID(os.environ["BAIOS_TEST_LEDGER_TENANT"])
assert sys.stdin.readline().strip() == "go"
count = 0
for i in range(10):
    result = ledger.reserve(tenant_id=tenant, scope=MISSION_EXECUTION_SCOPE,
                            idempotency_key=f"{os.getpid()}:{i}", limit=10,
                            window_seconds=3600)
    count += result is not None
print(json.dumps({"pid": os.getpid(), "count": count}))
'''


def test_two_worker_processes_share_the_same_cap(postgres_url):
    tenant = uuid4()
    env = {**os.environ, "BAIOS_TEST_LEDGER_URL": postgres_url,
           "BAIOS_TEST_LEDGER_TENANT": str(tenant)}
    children = []
    try:
        for _ in range(2):
            children.append(subprocess.Popen([sys.executable, "-c", _WORKER], env=env,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))
        for child in children:
            child.stdin.write("go\n")
            child.stdin.flush()
        results = []
        for child in children:
            stdout, stderr = child.communicate(timeout=30)
            assert child.returncode == 0, stderr
            results.append(json.loads(stdout))
        assert results[0]["pid"] != results[1]["pid"]
        assert sum(r["count"] for r in results) == 10
        assert reserve(make_ledger(postgres_url), tenant, "extra", limit=10) is None
        with make_ledger(postgres_url).session.cursor() as cursor:
            cursor.execute("SELECT count(*) AS n FROM baios_budget_ledger WHERE tenant_id=%s", (tenant,))
            assert cursor.fetchone()["n"] == 10
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
                child.communicate()


def test_missing_table_fails_closed_and_transaction_is_clean(postgres_url):
    ledger = make_ledger(postgres_url)
    tenant = uuid4()
    with ledger.session.cursor() as cursor:
        cursor.execute("ALTER TABLE baios_budget_ledger RENAME TO ledger_unavailable")
    with pytest.raises(BudgetLedgerUnavailable):
        reserve(ledger, tenant, "no-table")
    assert not ledger.session.is_active()
    with ledger.session.cursor() as cursor:
        cursor.execute("ALTER TABLE ledger_unavailable RENAME TO baios_budget_ledger")
    assert reserve(ledger, tenant, "restored")


def test_ledger_commit_failure_is_not_reported_as_admitted(postgres_url, monkeypatch):
    ledger = make_ledger(postgres_url)
    tenant = uuid4()
    original_commit = ledger.session.commit

    def fail_commit():
        raise OperationalError("synthetic commit failure")

    monkeypatch.setattr(ledger.session, "commit", fail_commit)
    with pytest.raises(BudgetLedgerUnavailable):
        reserve(ledger, tenant, "cannot-commit", limit=1)
    assert not ledger.session.is_active()
    monkeypatch.setattr(ledger.session, "commit", original_commit)
    assert reserve(ledger, tenant, "after-rollback", limit=1)


def test_migration_9_to_10_preserves_existing_data(empty_postgres_url, monkeypatch):
    container = Container(empty_postgres_url)
    session = container.database_provider.session
    with monkeypatch.context() as patch:
        patch.setattr(postgres_schema, "_MIGRATIONS", postgres_schema._MIGRATIONS[:9])
        container.unit_of_work.run(lambda: postgres_schema.initialize_postgres_schema(session))
    member = container.customer_club.enroll("09000000175", "Synthetic", consent=True, request_id=uuid4())
    assert not container.database_provider.is_ready()
    container.unit_of_work.run(lambda: postgres_schema.initialize_postgres_schema(session))
    restarted = Container(empty_postgres_url)
    assert restarted.database_provider.is_ready()
    assert restarted.customer_club.lookup("09000000175").member_id == member.member_id
    assert reserve(make_ledger(empty_postgres_url), uuid4(), "after-upgrade")


def test_ai_provider_attempts_share_durable_budget_without_real_model(postgres_url):
    from application.ai_call_budget import DurableAICallGuard
    from core.ai_gateway import AIGateway, AIGatewayPolicy, AIRequest
    from core.ai_gateway.gateway import AIModelSuggestion

    tenant = uuid4()
    attempted = []

    class FakeProvider:
        def suggest(self, task, _context, *, timeout_seconds):
            attempted.append(task)
            if len(attempted) == 1:
                raise TimeoutError("synthetic")
            return AIModelSuggestion("synthetic result", "fake-model", "fake-provider")

    def gateway():
        return AIGateway(policy=AIGatewayPolicy(live_model_enabled=True, max_calls_per_window=2),
            provider=FakeProvider(), model_call_guard=DurableAICallGuard(make_ledger(postgres_url)))

    def ask(g, tenant_id):
        return g.execute(AIRequest(task="club_follow_up", request_id=uuid4(),
            actor_id="synthetic", tenant_id=tenant_id, context={}, fallback=lambda: "synthetic fallback"))

    assert ask(gateway(), tenant).fallback_reason == "provider_timeout"
    assert ask(gateway(), tenant).source == "model_assisted"
    # Fresh gateway/ledger sessions cannot reset the paid-attempt count.
    assert ask(gateway(), tenant).fallback_reason == "budget_exhausted"
    assert ask(gateway(), None).fallback_reason == "budget_tenant_required"
    assert len(attempted) == 2
    ledger = make_ledger(postgres_url)
    with ledger.session.cursor() as cursor:
        cursor.execute("SELECT scope, status, count(*) AS n FROM baios_budget_ledger "
            "WHERE tenant_id=%s GROUP BY scope,status", (tenant,))
        assert cursor.fetchall() == [{"scope": AI_CALL_SCOPE, "status": STATUS_COMMITTED, "n": 2}]
        cursor.execute("ALTER TABLE baios_budget_ledger RENAME TO ledger_unavailable")
    assert ask(gateway(), uuid4()).fallback_reason == "budget_unavailable"
    assert len(attempted) == 2
    # Default production-style container still cannot call any live model.
    default_gateway = Container(postgres_url).ai_gateway
    assert not default_gateway.policy.live_model_enabled
    assert ask(default_gateway, tenant).fallback_reason == "live_model_disabled"


def test_cli_uses_durable_ledger_and_reports_unavailability(postgres_url, monkeypatch, capsys):
    from bootstrap import mission_runner_cli
    from infrastructure.tenancy.mission_store import create_tenant_mission_schema

    container = Container(postgres_url)
    session = container.database_provider.session
    container.unit_of_work.run(lambda: create_tenant_mission_schema(session))
    tenant, actor = uuid4(), uuid4()
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    argv = ["run-once", "--tenant-id", str(tenant), "--actor-id", str(actor), "--json"]
    assert mission_runner_cli.main(argv) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "idle"
    with session.cursor() as cursor:
        cursor.execute("SELECT status FROM baios_budget_ledger WHERE tenant_id=%s", (tenant,))
        assert cursor.fetchall() == [{"status": STATUS_REFUNDED}]
        cursor.execute("ALTER TABLE baios_budget_ledger RENAME TO ledger_unavailable")
    assert mission_runner_cli.main(argv) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "budget_unavailable"


def test_ledger_rejects_uncommitted_caller_transaction(postgres_url):
    ledger = make_ledger(postgres_url)
    tenant = uuid4()
    ledger.session.begin()
    try:
        with pytest.raises(BudgetLedgerUnavailable, match="independent transaction"):
            reserve(ledger, tenant, "not-durable", limit=1)
        # The existing transaction still belongs to the caller.
        assert ledger.session.is_active()
    finally:
        ledger.session.rollback()
    assert reserve(make_ledger(postgres_url), tenant, "durably-admitted", limit=1)
