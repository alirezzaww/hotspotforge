"""Secure PostgreSQL authentication for background services."""

import os
import stat
from pathlib import Path


def authentication_env():
    value = os.environ.get("HF_DB_PASSFILE", "").strip()

    if not value:
        raise ValueError("HF_DB_PASSFILE is required")

    path = Path(value)

    if not path.is_absolute():
        raise ValueError("Password file path must be absolute")

    if path.is_symlink():
        raise ValueError("Password file must not be a symlink")

    info = path.stat()

    if not stat.S_ISREG(info.st_mode):
        raise ValueError("Password file must be a regular file")

    if stat.S_IMODE(info.st_mode) != 0o600:
        raise PermissionError("Password file must have mode 0600")

    if info.st_uid != os.geteuid():
        raise PermissionError("Invalid password file owner")

    if info.st_size == 0:
        raise ValueError("Password file is empty")

    return {"PGPASSFILE": str(path)}
