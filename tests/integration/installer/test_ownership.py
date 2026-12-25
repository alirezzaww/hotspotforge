import os
import sys
import pwd
import tempfile
import subprocess
from pathlib import Path

sys.path.insert(0, "/project/installer")

from service_accounts import ACCOUNTS, commands
from deploy_files import FILES, deploy_fixture
from ownership import apply_ownership

for command in commands():
    try:
        pwd.getpwnam(command[-1])
    except KeyError:
        subprocess.run(command, check=True)

subprocess.run(
    ["useradd", "--system", "--user-group",
     "--no-create-home", "freerad"],
    check=True
)

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    root.chmod(0o755)

    staging = root / "staging"
    staging.mkdir(mode=0o700)

    for source, target, owner, mode in FILES:
        path = staging / source
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("disposable-test-data\n")
        path.chmod(0o600)

    destination = root / "deployment"

    deploy_fixture(staging, destination)
    apply_ownership(destination)

    destination.chmod(0o755)

    for path in destination.rglob("*"):
        if path.is_dir():
            path.chmod(0o755)

    identities = (*ACCOUNTS, "freerad")

    checks = 0

    for source, target, owner, mode in FILES:
        path = destination / target

        assert path.stat().st_uid == pwd.getpwnam(owner).pw_uid

        if mode != 0o600:
            continue

        for identity in identities:
            result = subprocess.run(
                ["runuser", "-u", identity, "--",
                 "test", "-r", str(path)],
                capture_output=True
            )

            expected = identity == owner

            assert (result.returncode == 0) == expected, (
                identity, target
            )

            checks += 1

    print("PASS: Actual Linux ownership")
    print("PASS: Cross-service credential isolation")
    print("Access checks:", checks)

    application = destination / "etc/nginx/sites-available/hotspotforge"

    for identity in identities:
        result = subprocess.run(
            ["runuser", "-u", identity, "--",
             "test", "-w", str(application)],
            capture_output=True
        )

        assert result.returncode != 0

    print("PASS: Services cannot modify root configuration")

print("ALL LINUX OWNERSHIP TESTS PASSED")
