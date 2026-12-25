import os
import shutil
import subprocess
import sys
import stat
import tempfile
from pathlib import Path

sys.path.insert(0, "/project/installer")

from unified_install import PHASES, execute_installation
from account_lifecycle import install_accounts
from configure_services import configure_services
from certificate_lifecycle import install_test_certificate
from firewall_lifecycle import install_firewall
from directory_lifecycle import install_directories
from database_lifecycle import install_transactional
from postgres_adapter import PostgresAdapter
from install_files import install_files
from service_accounts import check_conflicts
from production_preflight import inspect_targets
from ownership_inventory import expected_inventory

BUNDLE = Path("/tmp/hf-deployment")

assert Path("/.dockerenv").is_file()
assert os.environ.get("HF_E2E_TEST") == "1"
assert os.geteuid() == 0

adapter = PostgresAdapter()
original_roles = adapter.existing_roles()
original_firewall = subprocess.check_output(
    ["iptables", "-S"], text=True
)

check_conflicts()
assert not adapter.database_exists("hotspotforge")

with tempfile.TemporaryDirectory() as temporary:
    base = Path(temporary)
    root = base / "filesystem"
    root.mkdir()

    original = root / "etc/ipsec.conf"
    original.parent.mkdir()
    original.write_text("original configuration\n")
    original.chmod(0o640)

    for name in (
        "etc/freeradius",
        "etc/nginx",
        "etc/php"
    ):
        shutil.copytree(
            Path("/") / name,
            root / name,
            symlinks=True
        )

    def snapshot():
        result = {}

        for path in root.rglob("*"):
            name = str(path.relative_to(root))

            if path.is_symlink():
                result[name] = (
                    "link", os.readlink(path)
                )
            elif path.is_file():
                result[name] = (
                    "file",
                    path.read_bytes(),
                    stat.S_IMODE(path.stat().st_mode)
                )
            elif path.is_dir():
                result[name] = ("directory",)

        return result

    before = snapshot()

    def preflight(tx):
        check_conflicts()
        report = inspect_targets(root)
        assert not report["conflicts"]
        assert not adapter.database_exists("hotspotforge")

    def files(tx):
        assert install_files(
            BUNDLE,
            root,
            base / "backup",
            approved=set(inspect_targets(root)["package_files"]),
            apply_ownership=True,
            transaction=tx
        ) == 65

    def directories(tx):
        assert install_directories(tx, root) == 8

    def database(tx):
        install_transactional(
            tx,
            BUNDLE / "private-staging",
            adapter
        )

    def firewall(tx):
        install_firewall(
            tx, "192.0.2.6", "192.0.2.1"
        )

    def configuration(tx):
        configure_services(tx, root)

    def certificates(tx):
        install_test_certificate(
            tx, root, "panel.hotspotforge.test"
        )

    def verification(tx):
        assert (
            root / "etc/hotspotforge/tls/panel.key"
        ).is_file()

        assert (
            root / "etc/nginx/sites-enabled/hotspotforge"
        ).is_symlink()

        subprocess.run(
            ["iptables", "-C", "INPUT",
             "-j", "HF-VPN-GUARD"],
            check=True
        )
        assert adapter.database_exists("hotspotforge")

        for name in expected_inventory():
            assert (root / name).is_file()

        print("PASS: Unified core resources verified")

        raise RuntimeError("Injected final failure")

    handlers = {
        name: lambda tx: None
        for name in PHASES
    }

    handlers.update({
        "preflight": preflight,
        "service-accounts": install_accounts,
        "managed-files": files,
        "directory-permissions": directories,
        "database": database,
        "firewall": firewall,
        "service-configuration": configuration,
        "certificates": certificates,
        "verification": verification,
    })

    try:
        execute_installation(handlers)

    except RuntimeError as error:
        assert str(error) == "Injected final failure"

    else:
        raise AssertionError("Expected failure missing")

    check_conflicts()

    assert not adapter.database_exists("hotspotforge")
    assert adapter.existing_roles() == original_roles

    assert original.read_text() == "original configuration\n"
    assert stat.S_IMODE(original.stat().st_mode) == 0o640

    remaining = {
        str(path.relative_to(root))
        for path in root.rglob("*")
    }

    assert snapshot() == before

    assert subprocess.check_output(
        ["iptables", "-S"], text=True
    ) == original_firewall

    print("PASS: Unified firewall rollback")
    print("PASS: Unified certificate rollback")
    print("PASS: Unified service configuration rollback")

    print("PASS: Unified database rollback")
    print("PASS: Unified filesystem rollback")
    print("PASS: Unified account rollback")

print("ALL EXTENDED UNIFIED ROLLBACK TESTS PASSED")
