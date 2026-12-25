import os
import stat
from pathlib import Path


def configure_link(transaction, path, target=None):
    path = Path(path)

    if not path.is_absolute():
        raise ValueError("Absolute path required")

    if target is not None:
        if not isinstance(target, str) or not target:
            raise ValueError("Invalid link target")

    for parent in path.parents:
        if parent.is_symlink():
            raise ValueError("Symlink parent rejected")

    if not path.parent.is_dir():
        raise ValueError("Missing parent directory")

    def snapshot():
        try:
            info = path.lstat()
        except FileNotFoundError:
            return None

        if not stat.S_ISLNK(info.st_mode):
            raise RuntimeError("Non-symlink target rejected")

        return os.readlink(path)

    previous = snapshot()

    if previous == target:
        return

    changed = {"value": False}

    def apply():
        if snapshot() != previous:
            raise RuntimeError("Configuration changed")

        if previous is not None:
            path.unlink()
            changed["value"] = True

        if target is not None:
            path.symlink_to(target)
            changed["value"] = True

        if snapshot() != target:
            raise RuntimeError("Link verification failed")

    def undo():
        if not changed["value"]:
            return

        current = snapshot()

        if current not in (None, target):
            raise RuntimeError("Unexpected link during rollback")

        if current is not None:
            path.unlink()

        if previous is not None:
            path.symlink_to(previous)

        if snapshot() != previous:
            raise RuntimeError("Link rollback failed")

    transaction.execute(
        "Configure link " + str(path),
        apply,
        undo
    )
