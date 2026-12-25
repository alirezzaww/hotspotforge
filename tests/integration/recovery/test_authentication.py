import importlib.util
import os
import pathlib
import secrets
import subprocess
import sys
import tempfile

ROOT = pathlib.Path("/opt/hotspotforge")
SERVICES = ROOT / "services"

sys.path.insert(0, str(SERVICES))

spec = importlib.util.spec_from_file_location(
    "recovery",
    SERVICES / "hotspotforge-recovery.py"
)

recovery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recovery)

os.environ.update({
    "HF_DB_HOST": "127.0.0.1",
    "HF_DB_PORT": "5432",
    "HF_DB_NAME": "hotspotforge",
    "HF_DB_USER": "hotspotforge_recovery",
    "HF_ROUTER_TIMEZONE": "UTC",
})

assert os.geteuid() != 0

password = sys.stdin.readline().strip()
assert len(password) == 64
assert all(c in "0123456789abcdef" for c in password)

with tempfile.TemporaryDirectory() as directory:
    path = pathlib.Path(directory) / "pgpass"

    def write_password(value):
        path.write_text(
            "127.0.0.1:5432:hotspotforge:"
            f"hotspotforge_recovery:{value}\n"
        )
        path.chmod(0o600)

    write_password(password)

    os.environ["HF_DB_PASSFILE"] = str(path)
    os.environ["PGPASSWORD"] = "ignored-external-password"

    result = recovery.sql("SELECT current_user;")

    assert result == "hotspotforge_recovery", result

    print("PASS: Real PostgreSQL authentication")
    print("PASS: Correct restricted database identity")

    result = recovery.sql(
        "SELECT count(*) FROM "
        "cafe_recovery.logout_candidates(false);"
    )

    assert result == "1", result

    print("PASS: Real recovery candidate query")

    wrong_password = secrets.token_hex(32)

    assert wrong_password != password

    write_password(wrong_password)

    try:
        recovery.sql("SELECT 1;")
    except subprocess.CalledProcessError:
        print("PASS: Incorrect password rejected")
    else:
        raise AssertionError("Incorrect password accepted")

    write_password(password)

    assert recovery.sql("SELECT 1;") == "1"

    print("PASS: Authentication restored")

print("PASS: Temporary password file removed")
print("ALL RECOVERY AUTHENTICATION TESTS PASSED")
