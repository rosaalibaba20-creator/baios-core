"""Run the staging probe against fake loopback responses at a Tehran day boundary."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch


class Response(io.BytesIO):
    status = 200

    def __init__(self, value):
        super().__init__(json.dumps(value).encode())


class ProbeTest(unittest.TestCase):
    def run_probe(self, *args):
        path = Path(__file__).with_name("probe.py")
        output = io.StringIO()
        roles = [
            {"token": "seller-fixture"},
            {"token": "owner-fixture"},
            {"token": "outsider-fixture"},
        ]
        config = "BAIOS_SANDBOX_IDENTITIES='" + json.dumps(roles) + "'"
        report_urls = []

        def response(req, timeout):
            if req.full_url.endswith("/health/ready"):
                return Response({})
            if req.full_url.endswith("/members"):
                return Response({"member_id": "member-fixture"})
            if req.full_url.endswith("/activities"):
                # 23:59:59 local time, independent of the runner's current date.
                return Response({"recorded_at": "2026-03-21T20:29:59Z"})
            report_urls.append(req.full_url)
            auth = req.get_header("Authorization")
            if auth == "Bearer seller-fixture":
                denied = Response(None)
                denied.status = 403
                return denied
            return Response({"purchases": int(auth == "Bearer owner-fixture")})

        with patch.object(sys, "argv", [str(path), *args]), patch.object(
            Path, "read_text", return_value=config
        ), patch("urllib.request.urlopen", side_effect=response), redirect_stdout(output):
            runpy.run_path(str(path))
        return output.getvalue().strip(), report_urls

    def test_write_and_restore_pin_the_same_tehran_date(self):
        date, write_urls = self.run_probe("write")
        self.assertEqual(date, "2026-03-21")
        _, restore_urls = self.run_probe("verify", "--port", "8181", "--report-date", date)
        for urls in (write_urls, restore_urls):
            self.assertEqual(len(urls), 3)
            for url in urls:
                self.assertTrue(url.endswith("?from_date=2026-03-21&to_date=2026-03-21"))

    def test_verify_requires_original_purchase_date(self):
        with patch("sys.stderr", new=io.StringIO()), self.assertRaises(SystemExit) as failure:
            self.run_probe("verify")
        self.assertEqual(failure.exception.code, 2)
