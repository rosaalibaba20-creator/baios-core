import json
import os
import socket
import subprocess
import sys
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from secrets import token_urlsafe
from time import monotonic, sleep
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import pytest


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


@pytest.mark.postgres
def test_customer_club_in_browser(postgres_url):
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


@pytest.mark.postgres
def test_tenant_club_in_browser(postgres_url):
    # Scoped counterpart: seller/owner keys bound to one synthetic shop,
    # served by the tenant-club opt-in exactly as staging enables it.
    from uuid import uuid4

    from bootstrap.container import Container
    from infrastructure.tenancy.customer_club import create_tenant_club_schema
    from infrastructure.tenancy.postgres import create_tenant_schema

    container = Container(postgres_url)
    session = container.database_provider.session
    container.unit_of_work.run(lambda: create_tenant_schema(session))
    container.unit_of_work.run(lambda: create_tenant_club_schema(session))
    tenant = str(uuid4())
    seller_key, owner_key = token_urlsafe(30), token_urlsafe(30)
    browser_dir = Path(__file__).resolve().parent
    env = dict(
        os.environ,
        BAIOS_DATABASE_URL=postgres_url,
        BAIOS_SANDBOX_IDENTITIES=json.dumps([
            {"id": str(uuid4()), "kind": "user", "role": "writer",
             "tenant_id": tenant, "token": seller_key},
            {"id": str(uuid4()), "kind": "user", "role": "owner",
             "tenant_id": tenant, "token": owner_key},
        ]),
        PYTHONPATH=str(browser_dir.parents[1] / "src"),
    )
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
            ),
            check=True, timeout=60,
        )
