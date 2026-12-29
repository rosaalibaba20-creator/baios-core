"""Exercise the real CLI against synthetic HTTP responses only."""

import io
import json
from pathlib import Path
import runpy
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlsplit
from uuid import uuid4


class RecoveryProbeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.script = Path(tmp.name) / "probe.py"
        shutil.copy(Path(__file__).with_name("probe.py"), self.script)
        roles = [{"token": t} for t in ("fake-writer", "fake-owner", "fake-other")]
        self.script.with_name(".staging.env").write_text(
            "BAIOS_SANDBOX_IDENTITIES='" + json.dumps(roles) + "'\n"
        )
        self.member = {"member_id": str(uuid4()), "joined_at": "2025-12-31T20:29:59Z"}
        self.changes = {}
        self.periods = []
        self.writes = 0

    def respond(self, req, timeout):
        url = urlsplit(req.full_url)
        role = req.get_header("Authorization").split()[-1]
        body = {}
        if url.path.endswith("/members"):
            self.writes += 1
            body = self.member
        elif url.path.endswith("/activities"):
            if req.data:
                self.writes += 1
                self.purchase = dict(json.loads(req.data), member_id=self.member["member_id"],
                                     recorded_at="2025-12-31T20:30:01Z")
                body = self.purchase
            else:
                body = [self.purchase]
        elif url.path.endswith(("/report", "/recommendation")):
            self.periods.append(url.query)
            if role == "fake-writer":
                raise HTTPError(req.full_url, 403, "denied", {}, None)
            count = int(role == "fake-owner")
            body = dict(from_date="2025-12-31", to_date="2026-01-01", new_members=count,
                        purchases=count, visits=0, returning_members=0)
            body.update(self.changes.get(role, {}))
        response = io.BytesIO(json.dumps(body).encode())
        response.status = 200
        response.headers = {"X-AI-Source": "rule_based", "X-AI-Fallback-Reason": "live_model_disabled"}
        return response

    def probe(self, mode):
        with patch.object(sys, "argv", [str(self.script), mode]), patch(
            "urllib.request.urlopen", side_effect=self.respond
        ):
            runpy.run_path(str(self.script))

    def test_recovery_uses_original_tehran_period_without_writing(self):
        self.probe("write")
        self.probe("verify")
        self.assertEqual(set(self.periods), {"from_date=2025-12-31&to_date=2026-01-01"})
        self.assertEqual(self.writes, 3)
        baseline = self.script.with_name(".probe-baseline.json").read_text()
        self.assertNotIn("fake-", baseline)
        self.assertNotIn("09000000060", baseline)

    def test_rejects_substituted_purchase_with_same_count(self):
        self.probe("write")
        self.purchase["activity_id"] = str(uuid4())
        with self.assertRaises(SystemExit):
            self.probe("verify")

    def test_other_counters_must_match_for_both_shops(self):
        self.probe("write")
        for role in ("fake-owner", "fake-other"):
            with self.subTest(role=role):
                self.changes = {role: {"visits": 1}}
                with self.assertRaises(SystemExit):
                    self.probe("verify")

    def test_cannot_verify_without_a_reference(self):
        with self.assertRaises(SystemExit):
            self.probe("verify")

    def test_second_write_does_not_overwrite_reference_or_repeat_purchase(self):
        self.probe("write")
        path = self.script.with_name(".probe-baseline.json")
        original = path.read_bytes()
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(SystemExit):
            self.probe("write")
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(self.writes, 3)

    def test_invalid_or_timezone_free_reference_is_rejected(self):
        self.probe("write")
        path = self.script.with_name(".probe-baseline.json")
        record = json.loads(path.read_text())
        record["recorded_at"] = "2026-01-01T00:01:00"
        for contents in ("{", json.dumps(record)):
            path.write_text(contents)
            with self.assertRaises(SystemExit):
                self.probe("verify")
