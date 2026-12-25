import os
import pwd
import grp
import subprocess
from pathlib import Path

from service_accounts import (
    commands,
    check_conflicts,
)


def install_accounts(transaction):
    if not Path("/.dockerenv").exists():
        raise RuntimeError("Docker required")

    if os.environ.get("HF_E2E_TEST") != "1":
        raise RuntimeError("Test mode required")

    if os.geteuid() != 0:
        raise RuntimeError("Root required")

    check_conflicts()

    for command in commands():
        name = command[-1]
        created = {}

        def apply(
            name=name,
            command=command,
            created=created
        ):
            subprocess.run(
                command,
                check=True,
                timeout=30
            )

            user = pwd.getpwnam(name)
            group = grp.getgrnam(name)

            created["uid"] = user.pw_uid
            created["gid"] = group.gr_gid

            if user.pw_gid != group.gr_gid:
                raise RuntimeError("Group mismatch")

            if user.pw_shell != "/usr/sbin/nologin":
                raise RuntimeError("Unsafe login shell")

            if user.pw_dir != "/nonexistent":
                raise RuntimeError("Unexpected home")

        def undo(name=name, created=created):
            if not created:
                return

            user = pwd.getpwnam(name)
            group = grp.getgrnam(name)

            if (
                user.pw_uid != created["uid"]
                or group.gr_gid != created["gid"]
            ):
                raise RuntimeError("Account identity changed")

            subprocess.run(
                ["userdel", name],
                check=True,
                timeout=30
            )

            try:
                group = grp.getgrnam(name)
            except KeyError:
                pass
            else:
                if group.gr_gid != created["gid"]:
                    raise RuntimeError("Group identity changed")

                subprocess.run(
                    ["groupdel", name],
                    check=True,
                    timeout=30
                )

            try:
                pwd.getpwnam(name)
            except KeyError:
                pass
            else:
                raise RuntimeError("User rollback failed")

            try:
                grp.getgrnam(name)
            except KeyError:
                pass
            else:
                raise RuntimeError("Group rollback failed")

        transaction.execute(
            "Linux account " + name,
            apply,
            undo
        )
