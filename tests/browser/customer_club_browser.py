import json
import os
import socket
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from secrets import token_urlsafe
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import urlopen
from uuid import uuid4

import pytest

from bootstrap.container import Container
from domains.customer_club.activity import Activity
from domains.customer_club.membership import Member


def seed_recommendation_periods(postgres_url):
    container = Container(postgres_url)
    repository = container.customer_club.repository
    joined_at = datetime(2025, 1, 14, 8, tzinfo=UTC)
    returning = Member(uuid4(), "+989000000041", None, joined_at)
    first_visit = Member(uuid4(), "+989000000042", None, joined_at)

    def seed():
        repository.insert_member(returning)
        repository.insert_member(first_visit)
        for member, day, hour in (
            (returning, 14, 9),
            (returning, 14, 10),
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
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "presentation.http_api:create_app",
             "--factory", "--no-access-log", "--fd", str(listener.fileno())],
            env=env, pass_fds=(listener.fileno(),),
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

        browser_env = dict(
            os.environ,
            BAIOS_TEST_BROWSER_ORIGIN=origin,
            BAIOS_TEST_SELLER_KEY=seller_key,
            BAIOS_TEST_OWNER_KEY=owner_key,
        )
        driver = Path(__file__).with_name("customer_club.cjs")
        subprocess.run(["node", str(driver)], env=browser_env, check=True, timeout=60)
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()
