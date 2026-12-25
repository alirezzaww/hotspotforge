import os
import sys
import shutil
import tempfile
from pathlib import Path

sys.path.insert(0, "/project/installer")

from transaction import InstallationTransaction
from configure_services import configure_services

assert Path("/.dockerenv").is_file()
assert os.environ.get("HF_E2E_TEST") == "1"
assert os.geteuid() == 0


def snapshot(root):
    result = {}

    for path in root.rglob("*"):
        name = str(path.relative_to(root))

        if path.is_symlink():
            result[name] = (
                "link", os.readlink(path)
            )

        elif path.is_file():
            info = path.stat()

            result[name] = (
                "file",
                path.read_bytes(),
                info.st_mode,
                info.st_uid,
                info.st_gid
            )

        elif path.is_dir():
            result[name] = ("directory",)

    return result


with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)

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

    before = snapshot(root)

    tx = InstallationTransaction()
    configure_services(tx, root)

    assert (
        root / "etc/nginx/sites-enabled/hotspotforge"
    ).is_symlink()

    assert not (
        root / "etc/php/8.1/fpm/pool.d/www.conf"
    ).exists()

    assert (
        root / "etc/php/8.1/fpm/pool.d/www.conf.hf-disabled"
    ).is_file()

    print("PASS: Service configuration applied")

    tx.rollback()

    assert snapshot(root) == before

    print("PASS: Original files and links restored")

print("ALL SERVICE CONFIGURATION TESTS PASSED")
