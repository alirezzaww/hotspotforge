import os
import secrets
import subprocess
import shutil
from pathlib import Path

def generate(password, destination):
    if len(password.encode("utf-8")) < 16:
        raise ValueError("Password too short")

    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password too long")

    result = subprocess.run(
        [
            "php", "-r",
            '$p = stream_get_contents(STDIN);'
            'echo password_hash($p, PASSWORD_BCRYPT);'
        ],
        input=password,
        text=True,
        capture_output=True,
        check=True,
        timeout=30
    )

    password_hash = result.stdout.strip()

    if not password_hash.startswith("$2y$"):
        raise ValueError("Invalid password hash")

    destination = Path(destination)
    destination.mkdir(mode=0o700, exist_ok=False)

    files = {
        "admin.hash": password_hash + "\n",
        "rate.key": secrets.token_hex(32) + "\n",
    }

    try:
        for name, content in files.items():
            fd = os.open(
                destination / name,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                0o600
            )

            with os.fdopen(fd, "w") as stream:
                stream.write(content)

    except BaseException:
        shutil.rmtree(destination)
        raise

    print("PASS: Admin password hash generated")
    print("PASS: Rate limiting secret generated")
    print("PASS: No credentials displayed")
