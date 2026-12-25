import os
import stat
from pathlib import Path

from configuration_lifecycle import configure_link


def disable_regular_file(transaction, path):
    path = Path(path)

    if not path.is_absolute():
        raise ValueError("Absolute path required")

    for parent in path.parents:
        if parent.is_symlink():
            raise ValueError("Symlink parent rejected")

    if path.is_symlink():
        raise RuntimeError("Symlink rejected")

    if not path.exists():
        return

    info = path.stat()

    if not stat.S_ISREG(info.st_mode):
        raise RuntimeError("Regular file required")

    if info.st_nlink != 1:
        raise RuntimeError("Hardlink rejected")

    identity = (info.st_dev, info.st_ino)
    backup = path.with_name(path.name + ".hf-disabled")

    if backup.exists() or backup.is_symlink():
        raise RuntimeError("Backup already exists")

    changed = {"value": False}

    def apply():
        current = path.lstat()

        if (current.st_dev, current.st_ino) != identity:
            raise RuntimeError("File identity changed")

        if backup.exists() or backup.is_symlink():
            raise RuntimeError("Backup conflict")

        os.rename(path, backup)
        changed["value"] = True

    def undo():
        if not changed["value"]:
            return

        if path.exists() or path.is_symlink():
            raise RuntimeError("Restore conflict")

        current = backup.lstat()

        if (current.st_dev, current.st_ino) != identity:
            raise RuntimeError("Backup identity changed")

        os.rename(backup, path)

    transaction.execute(
        "Disable " + str(path),
        apply,
        undo
    )


def configure_services(transaction, destination):
    root = Path(destination)

    if root.is_symlink():
        raise ValueError("Symlink root rejected")

    root = root.resolve(strict=True)

    if root == Path("/"):
        raise RuntimeError("Production root blocked")

    radius = root / "etc/freeradius/3.0"
    nginx = root / "etc/nginx"
    php = root / "etc/php/8.1/fpm/pool.d"

    configure_link(
        transaction,
        radius / "mods-enabled/sql",
        "../mods-available/sql"
    )

    for site in (
        "hotspotforge-auth",
        "hotspotforge-accounting"
    ):
        configure_link(
            transaction,
            radius / "sites-enabled" / site,
            "../sites-available/" + site
        )

    for name in ("default", "inner-tunnel"):
        configure_link(
            transaction,
            radius / "sites-enabled" / name
        )

    configure_link(
        transaction,
        radius / "mods-enabled/eap"
    )

    configure_link(
        transaction,
        nginx / "sites-enabled/default"
    )

    configure_link(
        transaction,
        nginx / "sites-enabled/hotspotforge",
        "../sites-available/hotspotforge"
    )

    disable_regular_file(
        transaction,
        php / "www.conf"
    )

    print("PASS: Service configuration registered")
