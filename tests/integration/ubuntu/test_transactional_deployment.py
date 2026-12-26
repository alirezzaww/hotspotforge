import os
import sys
import pwd
import stat
import tempfile
from pathlib import Path

assert Path("/.dockerenv").exists()
assert os.environ.get("HF_E2E_TEST") == "1"
assert os.geteuid() == 0

sys.path.insert(0, "/project/installer")

from install_files import install_files
from ownership_inventory import expected_inventory
from file_backup import checksum

bundle = Path("/tmp/hf-deployment")
inventory = expected_inventory()

assert bundle.is_dir()
assert len(inventory) == 67

with tempfile.TemporaryDirectory(
    prefix="hf-transaction-test-"
) as directory:

    base = Path(directory)

    root = base / "success"
    root.mkdir()

    count = install_files(
        bundle,
        root,
        base / "success-backup",
        apply_ownership=True
    )

    assert count == len(inventory)

    for name, metadata in inventory.items():
        target = root / name
        info = target.stat()

        account = pwd.getpwnam(metadata["owner"])

        assert info.st_uid == account.pw_uid
        assert info.st_gid == account.pw_gid

        assert stat.S_IMODE(info.st_mode) == int(
            metadata["mode"], 8
        )

        assert checksum(target) == checksum(bundle / name)

    print("PASS: All 67 real files verified")
    print("PASS: Linux UID, GID and permissions verified")

    root = base / "failure"
    root.mkdir()

    original = root / "etc/ipsec.conf"
    original.parent.mkdir()

    original.write_text("original configuration")
    original.chmod(0o640)

    initial = original.stat()

    calls = []

    def inject_failure(name):
        calls.append(name)

        if len(calls) == 30:
            raise RuntimeError("Injected failure")

    try:
        install_files(
            bundle,
            root,
            base / "failure-backup",
            approved={"etc/ipsec.conf"},
            before_install=inject_failure,
            apply_ownership=True
        )

    except RuntimeError as error:
        assert str(error) == "Injected failure"

    else:
        raise AssertionError("Expected failure missing")

    assert len(calls) == 30
    assert original.read_text() == "original configuration"

    restored = original.stat()

    assert restored.st_uid == initial.st_uid
    assert restored.st_gid == initial.st_gid
    assert stat.S_IMODE(restored.st_mode) == 0o640

    remaining = sorted(
        p.relative_to(root).as_posix()
        for p in root.rglob("*")
    )

    assert remaining == ["etc", "etc/ipsec.conf"]

    print("PASS: Original file and metadata restored")
    print("PASS: All newly created files removed")
    print("PASS: All newly created directories removed")

print("ALL TRANSACTIONAL DEPLOYMENT TESTS PASSED")
