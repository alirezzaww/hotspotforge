import grp
import json
import os
import platform
import pwd
import stat
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def apply_directories(destination):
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

    plan = json.loads(
        (ROOT / "installer/filesystem-plan.json").read_text()
    )

    operations = []

    for item in plan:
        relative = Path(item["path"].lstrip("/"))

        if ".." in relative.parts:
            raise ValueError("Unsafe directory path")

        path = root / relative

        for parent in (path, *path.parents):
            if parent == root:
                break

            if parent.is_symlink():
                raise ValueError("Symlink rejected")

            if parent.exists() and not parent.is_dir():
                raise ValueError("Directory conflict")

        uid = pwd.getpwnam(item["owner"]).pw_uid
        gid = grp.getgrnam(item["group"]).gr_gid
        mode = int(item["mode"], 8)

        operations.append((path, uid, gid, mode))

    for path, uid, gid, mode in operations:
        path.mkdir(parents=True, exist_ok=True)
        os.chown(path, uid, gid)
        os.chmod(path, mode)

        info = path.stat()

        if (
            info.st_uid != uid
            or info.st_gid != gid
            or stat.S_IMODE(info.st_mode) != mode
        ):
            raise RuntimeError("Directory verification failed")

        print("PASS:", path.relative_to(root))

    return len(operations)
