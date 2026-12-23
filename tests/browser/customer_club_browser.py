import json
import os
import socket
import subprocess
import sys
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from secrets import token_urlsafe
from time import monotonic, sleep
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from bootstrap.container import Container
from domains.customer_club.activity import Activity
from domains.customer_club.membership import Member


@contextmanager
def _running_customer_club_api(env, app="presentation.http_api:create_app", cwd=None):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", app,
             "--factory", "--no-access-log", "--fd", str(listener.fileno())],
            env=env, pass_fds=(listener.fileno(),), cwd=cwd,
        )
    origin = f"http://127.0.0.1:{port}"
    try:
        deadline = monotonic() + 12
        while monotonic() < deadline and server.poll() is None:
            try:
                with urlopen(origin + "/health/ready", timeout=0.5) as response:
                    if response.status == 200:
                        break
            except (URLError, TimeoutError):
                sleep(0.1)
        else:
            pytest.fail("Customer Club test server did not become ready")

        yield origin
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()


def seed_recommendation_periods(postgres_url):
    container = Container(postgres_url)
    repository = container.customer_club.repository
    returning = Member(uuid4(), "+989000000041", None, datetime(2025, 1, 13, 8, tzinfo=UTC))
    first_visit = Member(uuid4(), "+989000000042", None, datetime(2025, 1, 14, 8, tzinfo=UTC))

    def seed():
        repository.insert_member(returning)
        repository.insert_member(first_visit)
        for member, day, hour in (
            (returning, 13, 9),
            (returning, 14, 9),
            (first_visit, 15, 9),
            (returning, 16, 9),
        ):
            repository.insert_activity(Activity(
                uuid4(), member.member_id, "visit", datetime(2025, 1, day, hour, tzinfo=UTC),
            ))

    container.unit_of_work.run(seed)


@pytest.mark.postgres
def test_customer_club_in_browser(postgres_url):
    seed_recommendation_periods(postgres_url)
    seller_key, owner_key = token_urlsafe(30), token_urlsafe(30)
    env = dict(
        os.environ,
        BAIOS_DATABASE_URL=postgres_url,
        BAIOS_SANDBOX_IDENTITIES=json.dumps([
            {"id": "browser-seller", "kind": "user", "role": "writer", "token": seller_key},
            {"id": "browser-owner", "kind": "user", "role": "owner", "token": owner_key},
        ]),
    )
    with _running_customer_club_api(env) as origin:
        driver = Path(__file__).with_name("customer_club.cjs")
        subprocess.run(
            ["node", str(driver)],
            env=dict(
                os.environ,
                BAIOS_TEST_BROWSER_ORIGIN=origin,
                BAIOS_TEST_SELLER_KEY=seller_key,
                BAIOS_TEST_OWNER_KEY=owner_key,
            ),
            check=True, timeout=60,
        )
        today = datetime.now(ZoneInfo("Asia/Tehran")).date()
        # Capture an interval that remains stable across midnight.
        period = dict(from_date=today - timedelta(days=1), to_date=today + timedelta(days=1))
        before_restart = _owner_report(origin, owner_key, period)
        assert {name: before_restart[name] for name in (
            "new_members", "purchases", "visits", "returning_members",
        )} == dict(new_members=1, purchases=1, visits=1, returning_members=0)

    # A new service process uses the same isolated database.
    with _running_customer_club_api(env) as origin:
        assert _owner_report(origin, owner_key, period) == before_restart


def _owner_report(origin, owner_key, period):
    request = Request(
        origin + "/v1/customer-club/report?" + urlencode(period),
        headers={"Authorization": "Bearer " + owner_key},
    )
    with urlopen(request, timeout=5) as response:
        assert response.status == 200
        return json.load(response)


def _json_get(origin, path, key, period):
    request = Request(
        origin + path + "?" + urlencode(period),
        headers={"Authorization": "Bearer " + key},
    )
    with urlopen(request, timeout=5) as response:
        assert response.status == 200
        return json.load(response), dict(response.headers.items())


def _post_json_status(origin, path, key, payload):
    from urllib.error import HTTPError

    request = Request(
        origin + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=5) as response:
            return response.status
    except HTTPError as error:
        return error.code


@pytest.mark.postgres
def test_tenant_club_in_browser(postgres_url):
    # Scoped counterpart: seller/owner keys bound to one synthetic shop,
    # plus a second isolated shop to confirm cross-tenant separation,
    # served by the tenant-club opt-in exactly as staging enables it.
    from datetime import UTC, time
    from uuid import uuid4

    from application.use_cases.customer_club import CustomerClub
    from application.use_cases.tenant_consent import POLICY_VERSION, TenantConsent
    from bootstrap.container import Container
    from infrastructure.tenancy.customer_club import (
        PostgresTenantClubRepository,
        TenantClubOutbox,
        create_tenant_club_schema,
    )
    from infrastructure.tenancy.postgres import create_tenant_schema
    from shared.tenant_context import TenantContext

    container = Container(postgres_url)
    session = container.database_provider.session
    container.unit_of_work.run(lambda: create_tenant_schema(session))
    container.unit_of_work.run(lambda: create_tenant_club_schema(session))

    tenant = uuid4()
    seller_id = uuid4()
    owner_id = uuid4()
    other_tenant = uuid4()
    seller_key, owner_key = token_urlsafe(30), token_urlsafe(30)
    other_seller_key, other_owner_key = token_urlsafe(30), token_urlsafe(30)

    # Seed a second synthetic member with activity on the previous Tehran day
    # so the browser rehearsal verifies D01 multi-day returning members (HMD-08).
    tehran = ZoneInfo("Asia/Tehran")
    today = datetime.now(tehran).date()
    yesterday = today - timedelta(days=1)
    prior_ts = datetime.combine(yesterday, time(12, 0), tzinfo=tehran).astimezone(UTC)
    returning_mobile = "09000000008"
    returning_context = TenantContext(tenant, seller_id)
    returning_repo = PostgresTenantClubRepository(session, returning_context)
    returning_club = CustomerClub(
        returning_repo, container.unit_of_work, TenantClubOutbox(returning_repo.scope, tenant),
    )
    returning_lifecycle = TenantConsent(returning_club)
    seeded = returning_lifecycle.enroll(
        returning_mobile, "عضو بازگشتی", consent=True, request_id=uuid4(),
        actor_id=seller_id, policy_version=POLICY_VERSION, operation_id=uuid4(),
    )
    seeded_activity = returning_lifecycle.activity(
        seeded.member_id, uuid4(), "visit", request_id=uuid4(),
    )

    def backdate_prior_member():
        with session.cursor() as cursor:
            cursor.execute(
                "UPDATE baios_tenant_club_members SET joined_at = %s "
                "WHERE tenant_id = %s AND member_id = %s",
                (prior_ts, tenant, seeded.member_id),
            )
            cursor.execute(
                "UPDATE baios_tenant_club_activities SET recorded_at = %s "
                "WHERE tenant_id = %s AND activity_id = %s",
                (prior_ts, tenant, seeded_activity.activity_id),
            )

    container.unit_of_work.run(backdate_prior_member)

    browser_dir = Path(__file__).resolve().parent
    env = dict(
        os.environ,
        BAIOS_DATABASE_URL=postgres_url,
        BAIOS_SANDBOX_IDENTITIES=json.dumps([
            {"id": str(seller_id), "kind": "user", "role": "writer",
             "tenant_id": str(tenant), "token": seller_key},
            {"id": str(owner_id), "kind": "user", "role": "owner",
             "tenant_id": str(tenant), "token": owner_key},
            {"id": str(uuid4()), "kind": "user", "role": "writer",
             "tenant_id": str(other_tenant), "token": other_seller_key},
            {"id": str(uuid4()), "kind": "user", "role": "owner",
             "tenant_id": str(other_tenant), "token": other_owner_key},
        ]),
        PYTHONPATH=str(browser_dir.parents[1] / "src"),
    )
    period = {"from_date": today.isoformat(), "to_date": today.isoformat()}

    with _running_customer_club_api(
        env, app="tenant_club_server:create", cwd=browser_dir,
    ) as origin:
        driver = browser_dir / "tenant_club.cjs"
        subprocess.run(
            ["node", str(driver)],
            env=dict(
                os.environ,
                BAIOS_TEST_BROWSER_ORIGIN=origin,
                BAIOS_TEST_SELLER_KEY=seller_key,
                BAIOS_TEST_OWNER_KEY=owner_key,
                BAIOS_TEST_TEHRAN_TODAY=today.isoformat(),
                BAIOS_TEST_TEHRAN_YESTERDAY=yesterday.isoformat(),
                BAIOS_TEST_RETURNING_MOBILE="۰۹۰۰۰۰۰۰۰۰۸",
            ),
            check=True, timeout=60,
        )
        before_restart, _ = _json_get(
            origin, "/v1/sandbox/tenant-club/report", owner_key, period,
        )
        assert {name: before_restart[name] for name in (
            "new_members", "purchases", "visits", "returning_members",
        )} == dict(new_members=1, purchases=1, visits=2, returning_members=1)

        rec_before, rec_headers_before = _json_get(
            origin, "/v1/sandbox/tenant-club/recommendation", owner_key, period,
        )
        assert rec_before["reason"] == "no_decline_in_returning_members"
        assert rec_before["returning_members"] == 1
        assert rec_before["previous_returning_members"] == 0
        lowered_before = {k.lower(): v for k, v in rec_headers_before.items()}
        assert lowered_before.get("x-ai-source") == "rule_based"
        assert lowered_before.get("x-ai-fallback-reason") == "live_model_disabled"

        # Cross-tenant isolation (HMD-10): tenant 2 sees zero counts and cannot find tenant 1's member.
        other_report, _ = _json_get(
            origin, "/v1/sandbox/tenant-club/report", other_owner_key, period,
        )
        assert {name: other_report[name] for name in (
            "new_members", "purchases", "visits", "returning_members",
        )} == dict(new_members=0, purchases=0, visits=0, returning_members=0)
        assert _post_json_status(
            origin, "/v1/sandbox/tenant-club/members/lookup", other_seller_key,
            {"mobile": returning_mobile},
        ) == 404

    # HMD-16: restart API process against the same isolated PostgreSQL database.
    with _running_customer_club_api(
        env, app="tenant_club_server:create", cwd=browser_dir,
    ) as origin:
        after_restart, _ = _json_get(
            origin, "/v1/sandbox/tenant-club/report", owner_key, period,
        )
        assert after_restart == before_restart
        rec_after, rec_headers_after = _json_get(
            origin, "/v1/sandbox/tenant-club/recommendation", owner_key, period,
        )
        assert rec_after == rec_before
        lowered_after = {k.lower(): v for k, v in rec_headers_after.items()}
        assert lowered_after.get("x-ai-source") == "rule_based"
        assert lowered_after.get("x-ai-fallback-reason") == "live_model_disabled"

    # Deletion-request intake left member/activities intact, and no live AI budget was spent.
    with session.cursor() as cursor:
        cursor.execute(
            "SELECT status, member_id FROM baios_tenant_club_deletion_requests "
            "WHERE tenant_id = %s",
            (tenant,),
        )
        deletion_rows = cursor.fetchall()
        assert len(deletion_rows) == 1
        assert deletion_rows[0]["status"] == "pending_owner_policy"
        requested_member_id = deletion_rows[0]["member_id"]
        assert requested_member_id != seeded.member_id
        cursor.execute(
            "SELECT count(*) AS total FROM baios_tenant_club_members "
            "WHERE tenant_id = %s AND member_id = %s",
            (tenant, requested_member_id),
        )
        assert cursor.fetchone()["total"] == 1
        cursor.execute(
            "SELECT count(*) AS total FROM baios_tenant_club_activities "
            "WHERE tenant_id = %s AND member_id = %s",
            (tenant, requested_member_id),
        )
        assert cursor.fetchone()["total"] == 2
        cursor.execute("SELECT count(*) AS total FROM baios_budget_ledger")
        assert cursor.fetchone()["total"] == 0
