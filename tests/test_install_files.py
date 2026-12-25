import sys
import json
import stat
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "installer")
)

from install_files import install_files
from ownership_inventory import expected_inventory


class InstallFilesTests(unittest.TestCase):

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)

        base = Path(temp.name)

        self.root = base / "server"
        self.root.mkdir()

        self.bundle = base / "bundle"
        self.bundle.mkdir()

        self.backup = base / "backup"

        self.inventory = expected_inventory()

        for name in self.inventory:
            path = self.bundle / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("deployment:" + name)

        manifest = self.bundle / "deployment-manifest.json"

        manifest.write_text(json.dumps(self.inventory))

    def original(self):
        path = self.root / "etc/ipsec.conf"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("original configuration")
        path.chmod(0o640)
        return path

    def test_complete_installation(self):
        count = install_files(
            self.bundle, self.root, self.backup
        )

        self.assertEqual(count, len(self.inventory))

        required = {
            "opt/hotspotforge/services/hotspotforge-vpn-guard.py",
            "opt/hotspotforge/services/vpn_guard_policy.py",
            "etc/systemd/system/hotspotforge-vpn-guard.service",
            "etc/systemd/system/strongswan-starter.service.d/10-hotspotforge-guard.conf",
            "etc/systemd/system/xl2tpd.service.d/10-hotspotforge-guard.conf",
            "etc/systemd/system/freeradius.service.d/10-hotspotforge-guard.conf",
            "etc/hotspotforge/vpn-guard.env",
        }

        self.assertTrue(required.issubset(self.inventory))

        for name in required:
            self.assertTrue((self.root / name).is_file())

        for name, metadata in self.inventory.items():
            path = self.root / name

            self.assertEqual(
                path.read_text(),
                "deployment:" + name
            )

            self.assertEqual(
                stat.S_IMODE(path.stat().st_mode),
                int(metadata["mode"], 8)
            )

    def test_unapproved_overwrite_blocked(self):
        original = self.original()

        with self.assertRaises(RuntimeError):
            install_files(
                self.bundle, self.root, self.backup
            )

        self.assertEqual(
            original.read_text(),
            "original configuration"
        )

        self.assertFalse(self.backup.exists())

    def test_rollback_restores_original(self):
        original = self.original()
        calls = []

        def inject_failure(name):
            calls.append(name)

            if len(calls) == 20:
                raise RuntimeError("Injected installation failure")

        with self.assertRaisesRegex(
            RuntimeError, "Injected installation failure"
        ):
            install_files(
                self.bundle,
                self.root,
                self.backup,
                approved={"etc/ipsec.conf"},
                before_install=inject_failure
            )

        self.assertEqual(
            original.read_text(),
            "original configuration"
        )

        self.assertEqual(
            stat.S_IMODE(original.stat().st_mode),
            0o640
        )

        files = [
            p.relative_to(self.root).as_posix()
            for p in self.root.rglob("*")
            if p.is_file()
        ]

        self.assertEqual(files, ["etc/ipsec.conf"])

        self.assertEqual(
            (self.backup / "etc/ipsec.conf").read_text(),
            "original configuration"
        )

    def test_tampered_manifest_blocked(self):
        manifest = self.bundle / "deployment-manifest.json"
        manifest.write_text("{}")

        with self.assertRaises(ValueError):
            install_files(
                self.bundle, self.root, self.backup
            )

        self.assertEqual(list(self.root.iterdir()), [])

    def test_missing_source_blocked(self):
        name = next(iter(self.inventory))
        (self.bundle / name).unlink()

        with self.assertRaises(ValueError):
            install_files(
                self.bundle, self.root, self.backup
            )

        self.assertEqual(list(self.root.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
