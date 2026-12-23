"""Stub-based tests for scoped tenant-club, checksum, and RTO/RPO checks in restore_drill.sh."""

import hashlib
import os
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).parent
RESTORE = HERE / "restore_drill.sh"

SCOPED_TABLES = (
    "baios_tenant_club_members",
    "baios_tenant_club_activities",
    "baios_tenant_club_consent",
    "baios_tenant_club_deletion_requests",
    "baios_tenant_resources",
    "baios_tenant_outbox",
    "baios_tenant_audit",
)

STUB = """#!/usr/bin/env bash
echo "$@" >> "$STUB_LOG"
args=" $* "
case "$args" in
  *" psql "*)
    if [ "${STUB_SLEEP_SECS:-0}" != "0" ] && [[ "$args" == *"max(version)"* ]]; then
      sleep "$STUB_SLEEP_SECS"
    fi
    case "$args" in
      *pg_database*) : ;;
      *to_regclass*)
        absent=" ${STUB_ABSENT_TABLES:-} "
        for t in baios_tenant_club_members baios_tenant_club_activities \
                 baios_tenant_club_consent baios_tenant_club_deletion_requests \
                 baios_tenant_resources baios_tenant_outbox baios_tenant_audit; do
          if [[ "$args" == *"'$t'"* ]]; then
            if [[ "$absent" == *" $t "* ]]; then
              echo 0
            else
              echo 1
            fi
            exit 0
          fi
        done
        echo 0
        ;;
      *"count(*)"*) echo 4 ;;
      *"max(version)"*) echo 10 ;;
      *) : ;;
    esac
    ;;
  *" pg_restore "*)
    cat >/dev/null
    ;;
esac
exit 0
"""


def _stamp_hours_ago(hours):
    ts = datetime.now(timezone.utc) - timedelta(hours=hours)
    return ts.strftime("%Y%m%dT%H%M%SZ")


class RestoreDrillChecksTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.stub = self.tmp / "docker"
        self.stub.write_text(STUB)
        self.stub.chmod(0o755)
        self.env_file = self.tmp / ".staging.env"
        self.env_file.write_text("")
        self.compose = self.tmp / "compose.yml"
        self.compose.write_text("services: {}\n")
        self.log = self.tmp / "stub.log"

    def tearDown(self):
        self._tmp.cleanup()

    def _env(self, **extra):
        env = {
            **os.environ,
            "DOCKER_BIN": str(self.stub),
            "STUB_LOG": str(self.log),
            "BAIOS_ENV_FILE": str(self.env_file),
            "BAIOS_COMPOSE_FILE": str(self.compose),
        }
        env.pop("BAIOS_STAGING_DB_PASSWORD", None)
        env.pop("BAIOS_RESTORE_CONFIRM", None)
        env.pop("BAIOS_RTO_TARGET_SECONDS", None)
        env.pop("BAIOS_RPO_TARGET_SECONDS", None)
        env.update(extra)
        return env

    def _dump(self, hours_ago=1, with_checksum=False, corrupt=False):
        dump = self.tmp / f"baios_staging-{_stamp_hours_ago(hours_ago)}.dump"
        data = b"FAKE-CUSTOM-DUMP"
        dump.write_bytes(data)
        if with_checksum:
            digest = hashlib.sha256(b"wrong" if corrupt else data).hexdigest()
            Path(f"{dump}.sha256").write_text(f"{digest}  {dump.name}\n")
        return dump

    def _run(self, env, *args):
        return subprocess.run(
            ["bash", str(RESTORE), *args],
            env=env, capture_output=True, text=True, timeout=60,
        )

    def test_scoped_tables_and_rto_rpo_within_target(self):
        dump = self._dump(hours_ago=2, with_checksum=True)
        res = self._run(self._env(), "--require-checksum", "--require-tenant-club", "--enforce-rto", str(dump))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("Checksum verified.", res.stdout)
        for table in SCOPED_TABLES:
            self.assertIn(f"{table} = 4", res.stdout)
        self.assertIn("owner-approved RTO target: 14400s", res.stdout)
        self.assertIn("RTO status: WITHIN_TARGET", res.stdout)
        self.assertIn("owner-approved RPO target: 86400s", res.stdout)
        self.assertIn("RPO status: WITHIN_TARGET", res.stdout)
        self.assertIn("SUCCESS:", res.stdout)

    def test_missing_scoped_table_warns_by_default_and_fails_when_required(self):
        dump = self._dump(hours_ago=1, with_checksum=False)
        env = self._env(STUB_ABSENT_TABLES="baios_tenant_club_deletion_requests")

        default_res = self._run(env, str(dump))
        self.assertEqual(default_res.returncode, 0, default_res.stderr)
        self.assertIn("WARNING: checksum sidecar missing", default_res.stderr)
        self.assertIn("baios_tenant_club_deletion_requests = (absent)", default_res.stdout)

        req_res = self._run(env, "--require-tenant-club", "--drop-target-after", str(dump))
        self.assertEqual(req_res.returncode, 1)
        self.assertIn("baios_tenant_club_deletion_requests", req_res.stderr)
        self.assertIn("Drill database", req_res.stdout)
        self.assertIn("dropped.", req_res.stdout)

    def test_require_checksum_rejects_missing_and_corrupt_sidecar(self):
        missing = self._dump(hours_ago=1, with_checksum=False)
        res_missing = self._run(self._env(), "--require-checksum", str(missing))
        self.assertEqual(res_missing.returncode, 1)
        self.assertIn("checksum sidecar missing", res_missing.stderr)

        corrupt = self._dump(hours_ago=2, with_checksum=True, corrupt=True)
        res_corrupt = self._run(self._env(), "--require-checksum", str(corrupt))
        self.assertEqual(res_corrupt.returncode, 1)
        self.assertIn("checksum verification failed", res_corrupt.stderr)

    def test_rpo_exceeded_and_rto_enforced(self):
        old_dump = self._dump(hours_ago=72, with_checksum=True)
        res = self._run(
            self._env(BAIOS_RTO_TARGET_SECONDS="1", STUB_SLEEP_SECS="2"),
            "--require-checksum", "--enforce-rto", str(old_dump),
        )
        self.assertEqual(res.returncode, 1)
        self.assertIn("RPO status: EXCEEDED", res.stdout)
        self.assertIn("RTO status: EXCEEDED", res.stdout)
        self.assertIn("exceeded RTO target 1s", res.stderr)

    def test_invalid_rto_rpo_targets_rejected(self):
        dump = self._dump(hours_ago=1)
        res_rto = self._run(self._env(BAIOS_RTO_TARGET_SECONDS="0"), str(dump))
        self.assertEqual(res_rto.returncode, 2)
        res_rpo = self._run(self._env(BAIOS_RPO_TARGET_SECONDS="abc"), str(dump))
        self.assertEqual(res_rpo.returncode, 2)


if __name__ == "__main__":
    unittest.main()
