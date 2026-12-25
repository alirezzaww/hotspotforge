import sys
import pwd
import grp
import stat
import tempfile
from pathlib import Path

sys.path.insert(0, "/project/installer")

from transaction import InstallationTransaction
from service_accounts import ACCOUNTS, check_conflicts
from account_lifecycle import install_accounts
from directory_lifecycle import install_directories


check_conflicts()

with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)

    existing = root / "etc/hotspotforge"
    existing.mkdir(parents=True)
    existing.chmod(0o750)

    tx = InstallationTransaction()

    install_accounts(tx)

    for name in ACCOUNTS:
        assert pwd.getpwnam(name)
        assert grp.getgrnam(name)

    assert install_directories(tx, root) == 8

    sessions = root / "var/lib/hotspotforge/sessions"

    assert stat.S_IMODE(sessions.stat().st_mode) == 0o700

    assert sessions.stat().st_uid == (
        pwd.getpwnam("hotspotforge-panel").pw_uid
    )

    print("PASS: Five real Linux accounts created")
    print("PASS: Eight directory permissions applied")

    tx.rollback()

    check_conflicts()

    assert tx.state == "rolled-back"
    assert not (root / "opt").exists()
    assert not (root / "var").exists()
    assert existing.is_dir()
    assert not list(existing.iterdir())
    assert stat.S_IMODE(existing.stat().st_mode) == 0o750

    print("PASS: Linux accounts and groups removed")
    print("PASS: New directories removed")
    print("PASS: Original permissions restored")

print("ALL ACCOUNT LIFECYCLE TESTS PASSED")
