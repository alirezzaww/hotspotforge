import os
import sys
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "services")
)

from postgres_auth import authentication_env


class PostgresAuthTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.path = Path(self.temp.name) / "pgpass"
        self.path.write_text(
            "127.0.0.1:5432:hotspotforge:"
            "hotspotforge_recovery:test-only\n"
        )
        self.path.chmod(0o600)

    def test_valid_password_file(self):
        with patch.dict(os.environ, {
            "HF_DB_PASSFILE": str(self.path)
        }):
            self.assertEqual(
                authentication_env(),
                {"PGPASSFILE": str(self.path)}
            )

    def test_insecure_permissions_rejected(self):
        self.path.chmod(0o644)

        with patch.dict(os.environ, {
            "HF_DB_PASSFILE": str(self.path)
        }):
            with self.assertRaises(PermissionError):
                authentication_env()

    def test_missing_configuration_rejected(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                authentication_env()

    def test_empty_file_rejected(self):
        self.path.write_text("")

        with patch.dict(os.environ, {
            "HF_DB_PASSFILE": str(self.path)
        }):
            with self.assertRaises(ValueError):
                authentication_env()

    def test_symlink_rejected(self):
        link = self.path.parent / "link"
        link.symlink_to(self.path)

        with patch.dict(os.environ, {
            "HF_DB_PASSFILE": str(link)
        }):
            with self.assertRaises(ValueError):
                authentication_env()


if __name__ == "__main__":
    unittest.main()
