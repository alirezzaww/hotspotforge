import hashlib
import os
import pathlib
import subprocess
import sys
import tempfile

assert os.geteuid() != 0

password = sys.stdin.readline().strip()
assert len(password) == 64

with tempfile.TemporaryDirectory() as tmp:
    root = pathlib.Path(tmp)

    pgpass = root / "pgpass"

    pgpass.write_text(
        "127.0.0.1:5432:hotspotforge:"
        f"hotspotforge_backup:{password}\n"
    )

    pgpass.chmod(0o600)

    env = os.environ.copy()

    env.update({
        "HF_DB_HOST": "127.0.0.1",
        "HF_DB_PORT": "5432",
        "HF_DB_NAME": "hotspotforge",
        "HF_DB_USER": "hotspotforge_backup",
        "HF_DB_PASSFILE": str(pgpass),
    })

    output = root / "backups"

    command = [
        sys.executable,
        "/opt/hotspotforge/services/hotspotforge-backup.py",
        "--output-dir", str(output),
    ]

    subprocess.run(
        command,
        env=env,
        check=True,
        timeout=120,
    )

    archives = list(output.glob("*.dump"))
    assert len(archives) == 1

    archive = archives[0]

    assert archive.stat().st_size > 0
    assert archive.stat().st_mode & 0o777 == 0o600
    assert output.stat().st_mode & 0o777 == 0o700

    checksum = archive.with_suffix(".dump.sha256")

    expected = checksum.read_text().split()[0]
    actual = hashlib.sha256(archive.read_bytes()).hexdigest()

    assert expected == actual

    print("PASS: Backup checksum verified")
    print("PASS: Private backup permissions")

    subprocess.run(
        command,
        env=env,
        check=True,
        timeout=120,
    )

    assert len(list(output.glob("*.dump"))) == 2

    print("PASS: Existing backup preserved")

    wrong_password = "f" * 64

    assert wrong_password != password

    pgpass.write_text(
        f"127.0.0.1:5432:hotspotforge:hotspotforge_backup:{wrong_password}\n"
    )

    pgpass.chmod(0o600)

    fields = pgpass.read_text().strip().split(":")

    assert len(fields) == 5
    assert fields[-1] == wrong_password
    assert pgpass.stat().st_mode & 0o777 == 0o600

    print("PASS: Invalid password fixture configured correctly")

    result = subprocess.run(
        command,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert result.returncode != 0
    print("Return code:", result.returncode)
    print("STDERR:", result.stderr)
    print("STDOUT:", result.stdout)

    assert "password authentication failed" in result.stderr
    assert len(list(output.glob("*.dump"))) == 2

    print("PASS: Incorrect password rejected")
    print("PASS: Failed backup published no archive")

    with open("/tmp/hotspotforge-restore.dump", "wb") as stream:
        stream.write(archive.read_bytes())

    os.chmod("/tmp/hotspotforge-restore.dump", 0o600)

    print("ALL BACKUP CREATION TESTS PASSED")
