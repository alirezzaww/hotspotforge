import argparse
import os
import tempfile
from credentials import stage as stage_credentials
import shutil
from environment import stage as stage_environment
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser()

    for name in (
        "config", "output", "queries",
        "hostname", "certificate", "private-key"
    ):
        parser.add_argument("--" + name, required=True)

    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    output = Path(args.output).absolute()

    destination = output

    if not args.dry_run:
        if destination.exists() or destination.is_symlink():
            raise FileExistsError("Deployment already exists")

        os.umask(0o077)

        output = Path(tempfile.mkdtemp(
            prefix=".hf-stage-",
            dir=destination.parent
        ))

    commands = [
        ["generate_db_secrets.py",
         "--output", str(output / "secrets")],

        ["render_database.py",
         "--config", args.config,
         "--output", str(output / "schema.sql")],

        ["render_routeros.py",
         "--config", args.config,
         "--output", str(output / "routeros")],

        ["render_vps.py",
         "--config", args.config,
         "--output", str(output / "vpn")],

        ["stage_freeradius.py",
         "--config", args.config,
         "--db-secrets", str(output / "secrets"),
         "--queries", args.queries,
         "--output", str(output / "radius")],

        ["render_nginx.py",
         "--hostname", args.hostname,
         "--certificate", args.certificate,
         "--private-key", args.private_key,
         "--output", str(output / "nginx")],
    ]

    if args.dry_run:
        for index, command in enumerate(commands, 1):
            print(index, command[0])

        print("PASS: Deployment plan generated")
        print("PASS: No files or services changed")
        return

    try:
        for command in commands:
            subprocess.run(
                [sys.executable,
                 str(ROOT / "checks" / command[0])]
                + command[1:],
                check=True,
                cwd=ROOT,
            )

        if destination.exists() or destination.is_symlink():
            raise FileExistsError("Deployment already exists")

        stage_credentials(
            output / "secrets",
            output / "credentials"
        )

        stage_environment(
            args.config,
            output / "environment"
        )

        postgres = output / "postgresql"
        postgres.mkdir(mode=0o700)

        for name in ("postgresql.conf", "pg_hba.conf"):
            source = (
                ROOT / "deploy/postgresql"
                / (name + ".template")
            )

            target = postgres / name
            target.write_bytes(source.read_bytes())
            target.chmod(0o600)

        print("PASS: PostgreSQL configuration staged")

        output.rename(destination)

    except BaseException:
        shutil.rmtree(output)
        print("ROLLBACK: Incomplete staging removed")
        raise

    print("PASS: Deployment configuration staged")
    print("No system services installed or started")

if __name__ == "__main__":
    main()
