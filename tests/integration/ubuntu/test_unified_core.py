import os
import sys
import stat
import tempfile
from pathlib import Path

sys.path.insert(0, "/project/installer")

from unified_install import PHASES, execute_installation
from account_lifecycle import install_accounts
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
            approved={"etc/ipsec.conf"},
            apply_ownership=True,
            transaction=tx
        ) == 58

    def directories(tx):
        assert install_directories(tx, root) == 8

    def database(tx):
        install_transactional(
            tx,
            BUNDLE / "private-staging",
            adapter
        )

    def verification(tx):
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

    assert remaining == {"etc", "etc/ipsec.conf"}

    print("PASS: Unified database rollback")
    print("PASS: Unified filesystem rollback")
    print("PASS: Unified account rollback")

print("ALL UNIFIED CORE ROLLBACK TESTS PASSED")
