import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "installer")
)

from production_preflight import inspect_targets
from ownership_inventory import expected_inventory


class ProductionPreflightTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def create_file(self, name):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("test fixture")
        return path

    def test_empty_target(self):
        result = inspect_targets(self.root)

        self.assertEqual(result["conflicts"], [])
        self.assertEqual(result["package_files"], [])

        self.assertEqual(
            len(result["new_files"]),
            len(expected_inventory())
        )

    def test_existing_application_blocked(self):
        name = "opt/hotspotforge/panel/login.php"
        self.create_file(name)

        result = inspect_targets(self.root)

        self.assertIn(name, result["conflicts"])

    def test_package_file_requires_backup(self):
        name = "etc/ipsec.conf"
        path = self.create_file(name)

        result = inspect_targets(self.root)

        self.assertIn(name, result["package_files"])
        self.assertEqual(path.read_text(), "test fixture")

    def test_symlink_blocked(self):
        name = "etc/ipsec.conf"

        target = self.create_file("original.conf")
        link = self.root / name

        link.parent.mkdir(parents=True)
        link.symlink_to(target)

        result = inspect_targets(self.root)

        self.assertIn(name, result["conflicts"])

    def test_symlink_parent_blocked(self):
        external = self.root / "external"
        external.mkdir()

        (self.root / "opt").symlink_to(
            external,
            target_is_directory=True
        )

        result = inspect_targets(self.root)

        self.assertIn(
            "opt/hotspotforge/panel/login.php",
            result["conflicts"]
        )

    def test_directory_conflict(self):
        name = "etc/ipsec.conf"
        (self.root / name).mkdir(parents=True)

        result = inspect_targets(self.root)

        self.assertIn(name, result["conflicts"])

    def test_hardlink_blocked(self):
        original = self.create_file("original.conf")

        target = self.root / "etc/ipsec.conf"
        target.parent.mkdir(parents=True)
        target.hardlink_to(original)

        result = inspect_targets(self.root)

        self.assertIn(
            "etc/ipsec.conf",
            result["conflicts"]
        )


if __name__ == "__main__":
    unittest.main()
