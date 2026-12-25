import re
import base64
import hashlib
import hmac
import secrets
import stat
from pathlib import Path

from generate_db_secrets import ACCOUNTS


def scram_verifier(password):
    iterations = 4096
    salt = secrets.token_bytes(16)

    salted = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("ascii"),
        salt,
        iterations,
    )

    client_key = hmac.new(
        salted, b"Client Key", hashlib.sha256
    ).digest()

    stored_key = hashlib.sha256(client_key).digest()

    server_key = hmac.new(
        salted, b"Server Key", hashlib.sha256
    ).digest()

    def encode(value):
        return base64.b64encode(value).decode("ascii")

    return (
        f"SCRAM-SHA-256${iterations}:{encode(salt)}"
        f"${encode(stored_key)}:{encode(server_key)}"
    )


def build_sql(directory):
    directory = Path(directory)

    if directory.is_symlink():
        raise ValueError("Invalid secret directory")

    if stat.S_IMODE(directory.stat().st_mode) != 0o700:
        raise ValueError("Unsafe directory permissions")

    statements = [
        "BEGIN;",
        "SET LOCAL password_encryption = 'scram-sha-256';"
    ]

    passwords = set()

    for account in ACCOUNTS:
        path = directory / (account + ".password")

        if path.is_symlink() or not path.is_file():
            raise ValueError("Invalid secret file")

        if stat.S_IMODE(path.stat().st_mode) != 0o600:
            raise ValueError("Unsafe file permissions")

        password = path.read_text().strip()

        if not re.fullmatch(r"[a-f0-9]{64}", password):
            raise ValueError("Invalid generated password")

        if password in passwords:
            raise ValueError("Duplicate service password")

        passwords.add(password)

        statements.append(
            f"ALTER ROLE {account} "
            f"LOGIN PASSWORD '{scram_verifier(password)}';"
        )

    statements.append("COMMIT;")

    return "\n".join(statements) + "\n"
