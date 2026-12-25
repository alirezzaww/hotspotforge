import os
import re
from pathlib import Path

ACCOUNTS = {
    "radius": "hotspotforge_radius",
    "panel": "hotspotforge_panel",
    "recovery": "hotspotforge_recovery",
    "evidence": "hotspotforge_evidence",
    "backup": "hotspotforge_backup",
}

def read_password(directory, account):
    path = Path(directory) / (account + ".password")

    if path.is_symlink() or not path.is_file():
        raise ValueError("Invalid credential file")

    if path.stat().st_mode & 0o777 != 0o600:
        raise ValueError("Unsafe credential permissions")

    password = path.read_text().strip()

    if not re.fullmatch(r"[a-f0-9]{64}", password):
        raise ValueError("Invalid credential format")

    return password

def prepare(directory):
    files = {}

    for service, account in ACCOUNTS.items():
        password = read_password(directory, account)

        if service in ("radius", "panel"):
            name = account + ".password"
            content = password + "\n"
        else:
            name = service + ".pgpass"
            content = (
                f"127.0.0.1:5432:hotspotforge:"
                f"{account}:{password}\n"
            )

        files[name] = content

    return files

def stage(directory, output):
    files = prepare(directory)

    output = Path(output)
    output.mkdir(mode=0o700, exist_ok=False)

    for name, content in files.items():
        fd = os.open(
            output / name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600
        )

        with os.fdopen(fd, "w") as stream:
            stream.write(content)

    print("PASS: Five service credentials staged")
    print("PASS: Credentials not displayed")
