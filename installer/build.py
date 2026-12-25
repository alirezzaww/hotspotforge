import argparse
import getpass
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from build_deployment import build

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser(
        description="HotspotForge Deployment Builder"
    )

    for name in (
        "config", "output", "queries",
        "hostname", "certificate", "private-key"
    ):
        parser.add_argument("--" + name, required=True)

    args = parser.parse_args()

    output = Path(args.output).resolve()

    if output.is_relative_to(ROOT):
        parser.error(
            "Private deployment must be outside the source repository"
        )

    if not output.parent.is_dir():
        parser.error("Output parent directory does not exist")

    if not os.access(output.parent, os.W_OK):
        parser.error("Output parent directory is not writable")

    if shutil.which("php") is None:
        parser.error("PHP CLI is required to generate the admin password hash")


    if output.exists() or output.is_symlink():
        parser.error("Output already exists")

    config = Path(args.config).resolve(strict=True)
    queries = Path(args.queries).resolve(strict=True)

    password = getpass.getpass("Panel admin password: ")
    confirmation = getpass.getpass("Confirm password: ")

    if password != confirmation:
        parser.error("Passwords do not match")

    if not 16 <= len(password.encode("utf-8")) <= 72:
        parser.error("Password must contain 16-72 bytes")

    os.umask(0o077)

    env = os.environ.copy()

    for name in (
        "ADMIN_WIFI_PASSWORD",
        "VPN_PASSWORD",
        "VPN_IPSEC_SECRET",
        "RADIUS_SHARED_SECRET"
    ):
        env["HF_" + name] = secrets.token_hex(24)

    with tempfile.TemporaryDirectory(
        prefix=".hf-cli-",
        dir=output.parent
    ) as tmp:

        work = Path(tmp)
        staging = work / "staging"
        bundle = work / "bundle"

        subprocess.run([
            sys.executable,
            str(ROOT / "installer/stage.py"),
            "--config", str(config),
            "--output", str(staging),
            "--queries", str(queries),
            "--hostname", args.hostname,
            "--certificate", args.certificate,
            "--private-key", args.private_key
        ], env=env, cwd=ROOT, check=True)

        build(staging, bundle, password)

        shutil_copy(staging, bundle)

        if output.exists() or output.is_symlink():
            raise FileExistsError("Output already exists")

        bundle.rename(output)

    print("PASS: HotspotForge deployment prepared")
    print("Output:", output)
    print("WARNING: Contains private credentials")
    print("No system services installed or started")

def shutil_copy(staging, bundle):
    import shutil

    private = bundle / "private-staging"

    private.mkdir(mode=0o700)

    for name in ("routeros", "secrets"):
        shutil.copytree(
            staging / name,
            private / name
        )

    shutil.copy2(
        staging / "schema.sql",
        private / "schema.sql"
    )

if __name__ == "__main__":
    main()
