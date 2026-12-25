import sys
import json
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "installer")
)

from unified_install import execute_installation, PHASES
from install_files import install_files
from ownership_inventory import expected_inventory


class UnifiedInstallTests(unittest.TestCase):

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)

        base = Path(temp.name)

        self.root = base / "server"
        self.root.mkdir()

        self.bundle = base / "bundle"
        self.bundle.mkdir()

        self.backup = base / "backup"

        inventory = expected_inventory()

        for name in inventory:
            path = self.bundle / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("deployment:" + name)

        manifest = self.bundle / "deployment-manifest.json"
        manifest.write_text(json.dumps(inventory))

        self.original = self.root / "etc/ipsec.conf"
        self.original.parent.mkdir()
        self.original.write_text("original configuration")

        self.handlers = {
            name: lambda tx: None
            for name in PHASES
        }

        self.handlers["managed-files"] = self.install

    def install(self, tx):
        install_files(
            self.bundle,
            self.root,
            self.backup,
            approved={"etc/ipsec.conf"},
            transaction=tx
        )

    def fail(self, tx):
        raise RuntimeError("Injected phase failure")

    def verify_restoration(self):
        self.assertEqual(
            self.original.read_text(),
            "original configuration"
        )

        remaining = sorted(
            path.relative_to(self.root).as_posix()
            for path in self.root.rglob("*")
        )

        self.assertEqual(
            remaining,
            ["etc", "etc/ipsec.conf"]
        )

    def test_successful_installation(self):
        result = execute_installation(self.handlers)

        self.assertEqual(result, "committed")

        self.assertEqual(
            self.original.read_text(),
            "deployment:etc/ipsec.conf"
        )

    def test_database_failure_restores_files(self):
        self.handlers["database"] = self.fail

        with self.assertRaises(RuntimeError):
            execute_installation(self.handlers)

        self.verify_restoration()

    def test_verification_failure_restores_files(self):
        self.handlers["verification"] = self.fail

        with self.assertRaises(RuntimeError):
            execute_installation(self.handlers)

        self.verify_restoration()

    def test_reverse_phase_rollback(self):
        events = []

        def accounts(tx):
            tx.execute(
                "accounts",
                lambda: events.append("created"),
                lambda: events.append("removed")
            )

        self.handlers["service-accounts"] = accounts
        self.handlers["verification"] = self.fail

        with self.assertRaises(RuntimeError):
            execute_installation(self.handlers)

        self.assertEqual(events, ["created", "removed"])
        self.verify_restoration()

    def test_missing_handler_blocked(self):
        del self.handlers["database"]

        with self.assertRaises(ValueError):
            execute_installation(self.handlers)

        self.assertFalse(self.backup.exists())


if __name__ == "__main__":
    unittest.main()
