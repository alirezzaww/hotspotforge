import os
import sys
import stat
from pathlib import Path

from system_guard import validate
from service_accounts import check_conflicts
from ownership_inventory import expected_inventory

PACKAGE_CONFIGS = {
    "etc/ipsec.conf",
    "etc/ipsec.secrets",
    "etc/xl2tpd/xl2tpd.conf",
    "etc/ppp/chap-secrets",
    "etc/freeradius/3.0/clients.conf",
    "etc/freeradius/3.0/mods-available/sql",
    "etc/freeradius/3.0/mods-config/sql/main/postgresql/queries.conf",
    "etc/postgresql/14/main/postgresql.conf",
    "etc/postgresql/14/main/pg_hba.conf",
}

def inspect_targets(root):
    root = Path(root).resolve(strict=True)

    conflicts = []
    package_files = []
    new_files = []

    for target in sorted(expected_inventory()):
        relative = Path(target)

        if relative.is_absolute() or ".." in relative.parts:
            raise RuntimeError("Unsafe deployment target")

        path = root / relative

        for parent in path.parents:
            if parent == root:
                break

            if parent.is_symlink():
                conflicts.append(target)
                break

            if parent.exists() and not parent.is_dir():
                conflicts.append(target)
                break

        else:
            raise RuntimeError("Target outside root")

        if target in conflicts:
            continue

        if path.is_symlink():
            conflicts.append(target)

        elif path.exists():
            info = path.stat()

            if not stat.S_ISREG(info.st_mode):
                conflicts.append(target)

            elif info.st_nlink != 1:
                conflicts.append(target)

            elif target in PACKAGE_CONFIGS:
                package_files.append(target)

            else:
                conflicts.append(target)

        else:
            new_files.append(target)

    return {
        "conflicts": conflicts,
        "package_files": package_files,
        "new_files": new_files,
    }

def preflight():
    validate()
    check_conflicts()

    result = inspect_targets("/")

    if result["conflicts"]:
        for target in result["conflicts"]:
            print("CONFLICT:", target)

        raise RuntimeError("Deployment target conflicts")

    print("PASS: Service account names available")
    print("PASS: No unexpected target conflicts")
    print("New files:", len(result["new_files"]))

    print(
        "Existing package files requiring backup:",
        len(result["package_files"])
    )

    for target in result["package_files"]:
        print("BACKUP REQUIRED:", target)

    print("PASS: Read-only production preflight")

    return result

if __name__ == "__main__":
    try:
        preflight()

    except (RuntimeError, ValueError, OSError) as error:
        print("BLOCKED:", error)
        sys.exit(1)
