import os
import grp
import pwd
import stat
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def install_directories(transaction, destination):
    if not Path("/.dockerenv").exists():
        raise RuntimeError("Docker required")

    if os.environ.get("HF_E2E_TEST") != "1":
        raise RuntimeError("Test mode required")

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

        if not relative.parts or ".." in relative.parts:
            raise ValueError("Unsafe path")

        path = root / relative

        for parent in (path, *path.parents):
            if parent == root:
                break

            if parent.is_symlink():
                raise ValueError("Symlink rejected")

            if parent.exists() and not parent.is_dir():
                raise ValueError("Directory conflict")

        operations.append((
            path,
            pwd.getpwnam(item["owner"]).pw_uid,
            grp.getgrnam(item["group"]).gr_gid,
            int(item["mode"], 8)
        ))

    for path, uid, gid, mode in operations:
        previous = {}
        created = []

        def apply(
            path=path,
            uid=uid,
            gid=gid,
            mode=mode,
            previous=previous,
            created=created
        ):
            if path.exists():
                info = path.stat()

                previous.update(
                    uid=info.st_uid,
                    gid=info.st_gid,
                    mode=stat.S_IMODE(info.st_mode),
                    identity=(info.st_dev, info.st_ino)
                )
            else:
                missing = []
                current = path

                while not current.exists():
                    missing.append(current)
                    current = current.parent

                for directory in reversed(missing):
                    directory.mkdir(mode=0o755)
                    info = directory.stat()

                    created.append((
                        directory,
                        (info.st_dev, info.st_ino)
                    ))

            os.chown(path, uid, gid)
            os.chmod(path, mode)

            info = path.stat()

            if (
                info.st_uid != uid
                or info.st_gid != gid
                or stat.S_IMODE(info.st_mode) != mode
            ):
                raise RuntimeError("Permission mismatch")

        def undo(
            path=path,
            previous=previous,
            created=created
        ):
            if previous:
                info = path.lstat()

                if (
                    info.st_dev,
                    info.st_ino
                ) != previous["identity"]:
                    raise RuntimeError("Directory changed")

                os.chown(
                    path,
                    previous["uid"],
                    previous["gid"]
                )

                os.chmod(path, previous["mode"])

            for directory, identity in reversed(created):
                info = directory.lstat()

                if (
                    info.st_dev,
                    info.st_ino
                ) != identity:
                    raise RuntimeError("Directory changed")

                directory.rmdir()

        transaction.execute(
            "Directory " + str(path.relative_to(root)),
            apply,
            undo
        )

    return len(operations)
