import sys
import unittest
import tempfile
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "installer")
)

from transaction import InstallationTransaction
from configuration_lifecycle import configure_link


class ConfigurationTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.path = self.root / "enabled"
        self.tx = InstallationTransaction()

    def test_create_and_rollback(self):
        configure_link(self.tx, self.path, "../new")

        self.assertTrue(self.path.is_symlink())

        self.tx.rollback()

        self.assertFalse(self.path.is_symlink())

    def test_replace_and_restore(self):
        self.path.symlink_to("../original")

        configure_link(self.tx, self.path, "../new")

        self.tx.rollback()

        self.assertEqual(
            str(self.path.readlink()),
            "../original"
        )

    def test_remove_and_restore(self):
        self.path.symlink_to("../original")

        configure_link(self.tx, self.path)

        self.assertFalse(self.path.is_symlink())

        self.tx.rollback()

        self.assertTrue(self.path.is_symlink())

    def test_regular_file_protected(self):
        self.path.write_text("original")

        with self.assertRaises(RuntimeError):
            configure_link(self.tx, self.path, "../new")

        self.assertEqual(
            self.path.read_text(),
            "original"
        )

    def test_commit(self):
        configure_link(self.tx, self.path, "../new")

        self.tx.commit()

        self.assertTrue(self.path.is_symlink())

    def test_unchanged_link(self):
        self.path.symlink_to("../original")

        configure_link(
            self.tx,
            self.path,
            "../original"
        )

        self.tx.rollback()

        self.assertEqual(
            str(self.path.readlink()),
            "../original"
        )


if __name__ == "__main__":
    unittest.main()
