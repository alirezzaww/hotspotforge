from environment import SERVICES as ENVIRONMENT_SERVICES
import os
import shutil
import tempfile
from pathlib import Path

from deploy_files import deploy_fixture, FILES
from deploy_application import deploy, inventory
from panel_security import generate

def build(staging, destination, admin_password):
    staging = Path(staging).resolve()
    destination = Path(destination).absolute()

    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Deployment already exists")

    if destination.is_relative_to(staging):
        raise ValueError("Destination inside staging")

    os.umask(0o077)

    with tempfile.TemporaryDirectory(
        prefix=".hf-build-",
        dir=destination.parent
    ) as tmp:

        work = Path(tmp)
        filesystem = work / "filesystem"
        application = work / "application"
        security = work / "security"

        deploy_fixture(staging, filesystem)
        deploy(application)
        generate(admin_password, security)

        permissions = {}

        for source, target, owner, mode in FILES:
            permissions[target] = (owner, mode)

        def copy(source, target, owner, mode):
            source = Path(source)

            if source.is_symlink() or not source.is_file():
                raise ValueError("Invalid deployment source")

            path = filesystem / target
            path.parent.mkdir(parents=True, exist_ok=True)

            with path.open("xb") as stream:
                stream.write(source.read_bytes())

            path.chmod(mode)
            permissions[target] = (owner, mode)

        for source, target, mode in inventory():
            copy(
                application / target,
                target, "root", mode
            )

        for name in ENVIRONMENT_SERVICES:
            copy(
                staging / "environment" / (name + ".env"),
                "etc/hotspotforge/" + name + ".env",
                "root", 0o600
            )

        for name in ("admin.hash", "rate.key"):
            copy(
                security / name,
                "etc/hotspotforge/secrets/" + name,
                "hotspotforge-panel", 0o600
            )

        for name in ("postgresql.conf", "pg_hba.conf"):
            copy(
                staging / "postgresql" / name,
                "etc/postgresql/14/main/" + name,
                "postgres", 0o600
            )

        import json

        manifest = {
            target: {
                "owner": owner,
                "mode": format(mode, "04o")
            }
            for target, (owner, mode)
            in permissions.items()
        }

        manifest_path = filesystem / "deployment-manifest.json"

        manifest_path.write_text(
            json.dumps(manifest, indent=2) + "\n"
        )

        manifest_path.chmod(0o600)

        if destination.exists() or destination.is_symlink():
            raise FileExistsError("Deployment already exists")

        filesystem.rename(destination)

        print("PASS: Complete deployment bundle generated")
        print("Managed files:", len(manifest))
        print("PASS: Ownership manifest generated")
        print("PASS: No system services modified")
