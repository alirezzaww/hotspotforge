import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path("/opt/hotspotforge")

password = sys.stdin.readline().strip()

assert len(password) == 64
assert os.geteuid() != 0

with tempfile.TemporaryDirectory() as directory:
    path = pathlib.Path(directory) / "pgpass"

    path.write_text(
        "127.0.0.1:5432:hotspotforge:"
        f"hotspotforge_recovery:{password}\n"
    )

    path.chmod(0o600)

    env = os.environ.copy()

    env.update({
        "HF_DB_HOST": "127.0.0.1",
        "HF_DB_PORT": "5432",
        "HF_DB_NAME": "hotspotforge",
        "HF_DB_USER": "hotspotforge_recovery",
        "HF_DB_PASSFILE": str(path),
    })

    command = [
        sys.executable,
        str(ROOT / "services/hotspotforge-recovery-scan.py"),
    ]

    for attempt in range(2):
        result = subprocess.run(
            command,
            env=env,
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )

        print(result.stdout)

        for column in (
            "observed_items",
            "suspicious_items",
            "new_audit_records",
        ):
            assert column in result.stdout, column

        print(f"PASS: Scanner execution {attempt + 1}")

    env["HF_DB_USER"] = "postgres"

    result = subprocess.run(
        command,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert result.returncode != 0

    assert (
        "Dedicated recovery database user required"
        in result.stderr
    )

    print("PASS: Unexpected database identity rejected")

print("ALL RECOVERY SCANNER TESTS PASSED")
