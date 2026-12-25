import os
import pwd
import grp
import platform
from pathlib import Path

from deploy_files import FILES

def apply_ownership(destination):
    if platform.system() != "Linux":
        raise RuntimeError("Linux required")

    if os.geteuid() != 0:
        raise RuntimeError("Root required")

    destination = Path(destination)

    if destination.is_symlink():
        raise ValueError("Symlink rejected")

    destination = destination.resolve()

    if destination == Path("/"):
        raise ValueError("Live filesystem not supported")

    operations = []

    for source, target, owner, mode in FILES:
        path = destination / target

        if path.is_symlink() or not path.is_file():
            raise ValueError("Invalid deployment file")

        if not path.resolve().is_relative_to(destination):
            raise ValueError("Unsafe deployment path")

        user = pwd.getpwnam(owner)
        group = grp.getgrgid(user.pw_gid)

        operations.append(
            (path, user.pw_uid, group.gr_gid, mode)
        )

    for path, uid, gid, mode in operations:
        os.chown(path, uid, gid)
        os.chmod(path, mode)

        info = path.stat()

        assert info.st_uid == uid
        assert info.st_gid == gid
        assert info.st_mode & 0o777 == mode

        print("PASS:", path.relative_to(destination))

    print("PASS: Linux file ownership verified")
