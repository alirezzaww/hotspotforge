import sys
import stat
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "installer")
)

from file_backup import FileBackup


class FileBackupTests(unittest.TestCase):

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)

        base = Path(temp.name)

        self.root = base / "server"
        self.root.mkdir()

        self.target = self.root / "config.conf"
        self.target.write_text("original configuration")
        self.target.chmod(0o640)

        self.backup = FileBackup(
            self.root,
            base / "backup"
        )

    def test_restore_content_and_mode(self):
        original = self.target.stat()

        self.backup.capture("config.conf")

        self.target.write_text("modified configuration")
        self.target.chmod(0o600)

        self.backup.restore("config.conf")

        restored = self.target.stat()

        self.assertEqual(
            self.target.read_text(),
            "original configuration"
        )

        self.assertEqual(
            stat.S_IMODE(restored.st_mode),
            0o640
        )

        self.assertEqual(restored.st_uid, original.st_uid)
        self.assertEqual(restored.st_gid, original.st_gid)

    def test_private_backup(self):
        self.backup.capture("config.conf")

        path = self.backup.destination / "config.conf"

        self.assertEqual(
            stat.S_IMODE(path.stat().st_mode),
            0o600
        )

    def test_corrupted_backup_rejected(self):
        self.backup.capture("config.conf")

        path = self.backup.destination / "config.conf"
        path.write_text("corrupted")

        self.target.write_text("current")

        with self.assertRaises(RuntimeError):
            self.backup.restore("config.conf")

        self.assertEqual(
            self.target.read_text(),
            "current"
        )

    def test_symlink_rejected(self):
        link = self.root / "link.conf"
        link.symlink_to(self.target)

        with self.assertRaises(ValueError):
            self.backup.capture("link.conf")

    def test_hardlink_rejected(self):
        link = self.root / "hardlink.conf"
        link.hardlink_to(self.target)

        with self.assertRaises(ValueError):
            self.backup.capture("hardlink.conf")

    def test_path_traversal_rejected(self):
        with self.assertRaises(ValueError):
            self.backup.capture("../outside.conf")

    def test_duplicate_capture_rejected(self):
        self.backup.capture("config.conf")

        with self.assertRaises(ValueError):
            self.backup.capture("config.conf")

    def test_unverified_removal_blocked(self):
        self.backup.capture("new.conf")

        target = self.root / "new.conf"
        target.write_text("new file")

        with self.assertRaises(RuntimeError):
            self.backup.restore("new.conf")

        self.assertTrue(target.exists())


if __name__ == "__main__":
    unittest.main()
