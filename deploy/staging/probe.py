"""Run only against the synthetic compose instance bound to local loopback."""

import argparse
import json
import os
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

parser = argparse.ArgumentParser()
parser.add_argument("mode", choices=("write", "verify"))
parser.add_argument("--port", type=int, default=8180)
args = parser.parse_args()
conf = Path(__file__).with_name(".staging.env").read_text().splitlines()
roles = json.loads(next(s.split("=", 1)[1][1:-1] for s in conf if s.startswith("BAIOS_SANDBOX_IDENTITIES=")))
seller, owner, outsider = roles


def request_with_headers(who, path, data=None):
    req = Request(
        f"http://127.0.0.1:{args.port}" + path,
        data=json.dumps(data).encode() if data is not None else None,
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + who["token"]},
    )
    try:
        with urlopen(req, timeout=5) as response:
            headers = {k.lower(): v for k, v in response.headers.items()}
            return response.status, json.load(response), headers
    except HTTPError as e:
        return e.code, None, {}


def request(who, path, data=None):
    status, body, _ = request_with_headers(who, path, data)
    return status, body


def check(condition, message):
    if not condition:
        raise SystemExit(message)


def tehran_day(value):
    instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if instant.utcoffset() is None:
        raise ValueError("Expected timezone-aware timestamps")
    return instant.astimezone(ZoneInfo("Asia/Tehran")).date()


def read_reference(path):
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
        return {
            "member_id": str(UUID(record["member_id"])),
            "activity_id": str(UUID(record["activity_id"])),
            "joined_at": record["joined_at"],
            "recorded_at": record["recorded_at"],
        }
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise SystemExit("Missing or invalid synthetic probe baseline.") from None


base = "/v1/sandbox/tenant-club"
baseline = Path(__file__).with_name(".probe-baseline.json")
check(request(owner, "/health/ready")[0] == 200, "Service not ready")
if args.mode == "write":
    check(not baseline.exists(), "Keep the existing baseline. Use verify or a fresh rehearsal directory.")
    status, member = request(seller, base + "/members", {"mobile": "09000000060", "consent": True, "policy_version": "sandbox-v1", "operation_id": str(uuid4())})
    check(status == 200, "Synthetic enrollment failed")
    member_id = str(UUID(member["member_id"]))
    uri = f"{base}/members/{member_id}/activities"
    purchase = {"activity_id": str(uuid4()), "kind": "purchase"}
    status, activity = request(seller, uri, purchase)
    check(status == 200, "Synthetic purchase failed")
    check(request(seller, uri, purchase) == (200, activity), "Purchase replay mismatch")
    reference = dict(member_id=member_id, activity_id=purchase["activity_id"],
                     joined_at=member["joined_at"], recorded_at=activity["recorded_at"])
else:
    reference = read_reference(baseline)

try:
    start = tehran_day(reference["joined_at"])
    end = tehran_day(reference["recorded_at"])
except (ValueError, TypeError, AttributeError, OverflowError):
    raise SystemExit("Invalid synthetic probe timestamps.") from None
check(start <= end, "Invalid synthetic report period")
expected = dict(member_id=reference["member_id"], activity_id=reference["activity_id"],
                recorded_at=reference["recorded_at"], kind="purchase")
status, history = request(seller, f"{base}/members/{reference['member_id']}/activities")
check(status == 200 and history == [expected], "Synthetic purchase history mismatch")

report = base + f"/report?from_date={start}&to_date={end}"
for role, count in ((owner, 1), (outsider, 0)):
    status, totals = request(role, report)
    expected_report = dict(from_date=str(start), to_date=str(end), new_members=count,
                           purchases=count, visits=0, returning_members=0)
    check(status == 200 and totals == expected_report, "Synthetic tenant report mismatch")
check(request(seller, report)[0] == 403, "Seller unexpectedly read owner report")
recommendation = base + f"/recommendation?from_date={start}&to_date={end}"
rec_status, _, rec_headers = request_with_headers(owner, recommendation)
check(rec_status == 200, "Owner recommendation probe failed")
check(rec_headers.get("x-ai-source") == "rule_based", "Expected rule_based AI provenance")
check(rec_headers.get("x-ai-fallback-reason") == "live_model_disabled", "Expected live_model_disabled fallback")
check(request(seller, recommendation)[0] == 403, "Seller unexpectedly read owner recommendation")
if args.mode == "write":
    # Store only synthetic IDs and timestamps, never identity tokens or contact data.
    with os.fdopen(os.open(baseline, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as stream:
        json.dump(reference, stream)
print("Readiness, deduplication, AI provenance, and two-tenant reporting verified:", args.mode)
