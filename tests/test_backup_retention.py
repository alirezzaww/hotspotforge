import datetime as dt
import hashlib
import importlib.util
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]

spec = importlib.util.spec_from_file_location(
    "retention",
    ROOT / "services/hotspotforge-backup-retention.py"
)

retention = importlib.util.module_from_spec(spec)
spec.loader.exec_module(retention)


class RetentionTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)

        self.now = dt.datetime(
            2026, 12, 24,
            tzinfo=dt.timezone.utc
        )

    def tearDown(self):
        self.tmp.cleanup()

    def create_backup(self, age):
        stamp = self.now - dt.timedelta(days=age)

        name = stamp.strftime(
            "hotspotforge-%Y%m%dT%H%M%S%fZ.dump"
        )

        path = self.root / name
        path.write_bytes(b"test-backup")
        path.chmod(0o600)

        digest = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()

        checksum = path.with_suffix(".dump.sha256")

        checksum.write_text(
            f"{digest}  {path.name}\n"
        )

        checksum.chmod(0o600)

        return path

    def test_keep_recent_backups(self):
        for age in range(10):
            self.create_backup(age)

        self.assertEqual(
            retention.candidates(self.root, self.now),
            []
        )

    def test_keep_minimum_seven(self):
        for age in range(40, 50):
            self.create_backup(age)

        self.assertEqual(
            len(retention.candidates(
                self.root, self.now
            )),
            3
        )

    def test_old_backups_selected(self):
        for age in range(10):
            self.create_backup(age)

        old = self.create_backup(60)

        self.assertEqual(
            retention.candidates(self.root, self.now),
            [old]
        )

    def test_corrupted_backup_excluded(self):
        path = self.create_backup(60)
        path.write_bytes(b"corrupted")

        self.assertFalse(retention.verified(path))

    def test_missing_checksum_excluded(self):
        path = self.create_backup(60)
        path.with_suffix(".dump.sha256").unlink()

        self.assertFalse(retention.verified(path))

    def test_insecure_permissions_excluded(self):
        path = self.create_backup(60)
        path.chmod(0o644)

        self.assertFalse(retention.verified(path))

    def test_preview_preserves_files(self):
        for age in range(40, 50):
            self.create_backup(age)

        before = sorted(self.root.iterdir())

        retention.candidates(self.root, self.now)

        self.assertEqual(
            before,
            sorted(self.root.iterdir())
        )


if __name__ == "__main__":
    unittest.main()
