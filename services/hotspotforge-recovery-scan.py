#!/usr/bin/env python3

"""Scan recovery state using restricted PostgreSQL permissions."""

import os
import subprocess

from postgres_auth import authentication_env
from postgres_connection import connection_args


def main():
    if os.environ.get("HF_DB_USER") != "hotspotforge_recovery":
        raise ValueError("Dedicated recovery database user required")

    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("PG")
    }

    env.update(authentication_env())

    env.update({
        "PGCONNECT_TIMEOUT": "5",
        "PGOPTIONS": (
            "-c statement_timeout=15000 "
            "-c lock_timeout=1500"
        ),
    })

    command = [
        "/usr/bin/psql",
        "-X", "-w",
        "-P", "pager=off",
        "-v", "ON_ERROR_STOP=1",
    ] + connection_args()

    subprocess.run(
        command,
        input="SELECT * FROM cafe_recovery.run_scan();",
        text=True,
        env=env,
        check=True,
        timeout=25,
    )


if __name__ == "__main__":
    main()
