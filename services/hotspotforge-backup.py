#!/usr/bin/env python3

"""Create private PostgreSQL backups."""

import argparse
import datetime as dt
import hashlib
import os
import pathlib
import subprocess
import tempfile

from postgres_auth import authentication_env
from postgres_connection import connection_args


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()

    if os.environ.get("HF_DB_USER") != "hotspotforge_backup":
        raise ValueError("Dedicated backup database user required")

    os.umask(0o077)

    directory = pathlib.Path(args.output_dir)

    if not directory.is_absolute():
        raise ValueError("Absolute backup path required")

    if directory.is_symlink():
        raise ValueError("Symlink directory rejected")

    directory.mkdir(mode=0o700, parents=True, exist_ok=True)

    if directory.stat().st_mode & 0o077:
        raise ValueError("Backup directory must be private")

    if directory.stat().st_uid != os.geteuid():
        raise ValueError("Incorrect backup directory owner")

    env = {
        k: v for k, v in os.environ.items()
        if not k.startswith("PG")
    }

    env.update(authentication_env())
    env["PGCONNECT_TIMEOUT"] = "5"

    stamp = dt.datetime.now(dt.timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    destination = directory / f"hotspotforge-{stamp}.dump"

    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        temporary = pathlib.Path(tmp) / "database.dump"

        subprocess.run(
            [
                "/usr/bin/pg_dump",
                "--no-password",
                "--format=custom",
                "--file", str(temporary),
            ] + connection_args(),
            env=env,
            check=True,
            timeout=1800,
        )

        subprocess.run(
            [
                "/usr/bin/pg_restore",
                "--list", str(temporary),
            ],
            stdout=subprocess.DEVNULL,
            check=True,
            timeout=60,
        )

        temporary.chmod(0o600)

        digest = hashlib.sha256()

        with temporary.open("rb") as stream:
            for chunk in iter(
                lambda: stream.read(1024 * 1024), b""
            ):
                digest.update(chunk)

        os.link(temporary, destination)

        checksum = destination.with_suffix(".dump.sha256")

        with checksum.open("x") as stream:
            stream.write(
                f"{digest.hexdigest()}  {destination.name}\n"
            )

        checksum.chmod(0o600)


        print("PASS: Database backup created")
        print("PASS: Backup archive readable")
        print("SHA256:", digest.hexdigest())
        print("Backup:", destination)


if __name__ == "__main__":
    main()
