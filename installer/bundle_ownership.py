import json
import os
import platform
import pwd
import stat
from pathlib import Path

from ownership_inventory import expected_inventory


def apply_bundle_ownership(destination):
    if platform.system() != "Linux":
        raise RuntimeError("Linux required")

    if os.geteuid() != 0:
        raise RuntimeError("Root required")

    root = Path(destination)

    if root.is_symlink():
        raise ValueError("Symlink rejected")

    root = root.resolve(strict=True)

    if root == Path("/") or not root.is_dir():
        raise ValueError("Invalid fixture root")

    manifest = root / "deployment-manifest.json"

    if manifest.is_symlink() or not manifest.is_file():
        raise ValueError("Invalid manifest")

    expected = expected_inventory()

    if json.loads(manifest.read_text()) != expected:
        raise ValueError("Manifest does not match trusted inventory")

    operations = []

    for target, metadata in expected.items():
        path = root / target

        for parent in path.parents:
            if parent == root:
                break

            if parent.is_symlink():
                raise ValueError("Symlink ancestor rejected")

        if path.is_symlink() or not path.is_file():
            raise ValueError("Invalid file: " + target)

        if not path.resolve().is_relative_to(root):
            raise ValueError("Unsafe path: " + target)

        if path.stat().st_nlink != 1:
            raise ValueError("Hardlink rejected: " + target)

        account = pwd.getpwnam(metadata["owner"])
        mode = int(metadata["mode"], 8)

        operations.append(
            (path, account.pw_uid, account.pw_gid, mode)
        )

    for path, uid, gid, mode in operations:
        os.chown(path, uid, gid)
        os.chmod(path, mode)

        info = path.stat()

        if (
            info.st_uid != uid
            or info.st_gid != gid
            or stat.S_IMODE(info.st_mode) != mode
        ):
            raise RuntimeError("Ownership verification failed")

        print("PASS:", path.relative_to(root))

    print("Verified managed files:", len(operations))
    return len(operations)
