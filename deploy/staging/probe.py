"""Run only against the synthetic compose instance bound to local loopback."""

import argparse
import json
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4
from zoneinfo import ZoneInfo

parser = argparse.ArgumentParser()
parser.add_argument("mode", choices=("write", "verify"))
parser.add_argument("--port", type=int, default=8180)
args = parser.parse_args()
conf = Path(__file__).with_name(".staging.env").read_text().splitlines()
roles = json.loads(next(s.split("=", 1)[1][1:-1] for s in conf if s.startswith("BAIOS_SANDBOX_IDENTITIES=")))
seller, owner, outsider = roles


def request(who, path, data=None):
    req = Request(
        f"http://127.0.0.1:{args.port}" + path,
        data=json.dumps(data).encode() if data is not None else None,
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + who["token"]},
    )
    try:
        with urlopen(req, timeout=5) as response:
            return response.status, json.load(response)
    except HTTPError as e:
        return e.code, None


def check(condition, message):
    if not condition:
        raise SystemExit(message)


base = "/v1/sandbox/tenant-club"
check(request(owner, "/health/ready")[0] == 200, "Service not ready")
if args.mode == "write":
    status, member = request(seller, base + "/members", {"mobile": "09000000060", "consent": True, "policy_version": "sandbox-v1", "operation_id": str(uuid4())})
    check(status == 200, "Synthetic enrollment failed")
    uri = base + "/members/" + member["member_id"] + "/activities"
    purchase = {"activity_id": str(uuid4()), "kind": "purchase"}
    check(request(seller, uri, purchase)[0] == 200, "Synthetic purchase failed")
    check(request(seller, uri, purchase)[0] == 200, "Purchase replay failed")
date = datetime.now(ZoneInfo("Asia/Tehran")).date()
report = base + f"/report?from_date={date}&to_date={date}"
status, totals = request(owner, report)
check(status == 200 and totals["purchases"] == 1, "Expected exactly one synthetic purchase")
status, totals = request(outsider, report)
check(status == 200 and totals["purchases"] == 0, "Unexpected second-tenant purchase")
check(request(seller, report)[0] == 403, "Seller unexpectedly read owner report")
print("Readiness, deduplication, and two-tenant reporting verified:", args.mode)
