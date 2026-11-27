import json
import os
import socket
import subprocess
import sys
from pathlib import Path
from secrets import token_urlsafe
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import urlopen

import pytest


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
