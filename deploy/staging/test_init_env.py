import json
import stat
import unittest
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from init_env import initialize


class CredentialFileTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / ".staging.env"

    def test_create_then_reuse_preserves_identity_and_private_mode(self):
        self.assertTrue(initialize(self.path))
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        contents = self.path.read_bytes()
        lines = contents.decode().splitlines()
        roles = json.loads(lines[1].split("=", 1)[1].strip("'"))
        self.assertEqual([item["role"] for item in roles], ["writer", "owner", "owner"])
        self.assertEqual(roles[0]["tenant_id"], roles[1]["tenant_id"])
        self.assertNotEqual(roles[0]["tenant_id"], roles[2]["tenant_id"])
        self.assertFalse(initialize(self.path))
        self.assertTrue(contents == self.path.read_bytes(), "Reinitialization changed credentials")

    def test_refuses_unsafe_mode_and_leaves_file_untouched(self):
        self.path.write_text("synthetic fixture", encoding="utf-8")
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):
            initialize(self.path)
        self.assertEqual(self.path.read_text(encoding="utf-8"), "synthetic fixture")
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o644)

    def test_refuses_links_and_empty_file(self):
        target = self.path.with_name("sandbox-target")
        target.write_text("synthetic fixture", encoding="utf-8")
        target.chmod(0o600)
        self.path.symlink_to(target)
        with self.assertRaises(ValueError):
            initialize(self.path)
        self.path.unlink()
        os.link(target, self.path)
        with self.assertRaises(ValueError):
            initialize(self.path)
        self.path.unlink()
        self.path.touch(mode=0o600)
        with self.assertRaises(ValueError):
            initialize(self.path)
        self.assertEqual(target.read_text(encoding="utf-8"), "synthetic fixture")


if __name__ == "__main__":
    unittest.main()
