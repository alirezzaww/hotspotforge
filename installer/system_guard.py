import os
import platform
import shutil
from pathlib import Path

PROTECTED_PATHS = (
    "/opt/hotspotforge",
    "/etc/hotspotforge",
    "/var/lib/hotspotforge",
    "/var/lib/hotspotforge-backup",
)

def validate():
    if platform.system() != "Linux":
        raise RuntimeError("Linux required")

    release = platform.freedesktop_os_release()

    if release.get("ID") != "ubuntu":
        raise RuntimeError("Ubuntu required")

    if release.get("VERSION_ID") != "22.04":
        raise RuntimeError("Ubuntu 22.04 required")

    if os.geteuid() != 0:
        raise RuntimeError("Root privileges required")

    if not Path("/run/systemd/system").is_dir():
        raise RuntimeError("Systemd required")

    for name in PROTECTED_PATHS:
        path = Path(name)
        if path.exists() or path.is_symlink():
            raise RuntimeError(
                "Existing installation path: " + name
            )

    if shutil.disk_usage("/").free < 5 * 1024**3:
        raise RuntimeError("Insufficient free disk space")

    print("PASS: Ubuntu installation guard")
    return True

if __name__ == "__main__":
    try:
        validate()
    except RuntimeError as error:
        print("BLOCKED:", error)
        raise SystemExit(1)
