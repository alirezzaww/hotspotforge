import os
import sys
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "checks"))

from provision_db_accounts import build_sql

def prepare(staging):
    staging = Path(staging)

    sources = [
        ROOT / "database/bootstrap_roles.sql",
        staging / "schema.sql",
        ROOT / "database/default_plans.sql",
        ROOT / "database/permissions.sql",
        ROOT / "deploy/postgresql/service_accounts.sql",
        ROOT / "deploy/postgresql/backup_account.sql",
    ]

    statements = []

    for path in sources:
        if not path.is_file() or path.is_symlink():
            raise ValueError("Invalid SQL source")

        statements.append((path.name, path.read_text()))

    statements.append((
        "SCRAM provisioning",
        build_sql(staging / "secrets")
    ))

    return statements

def install(staging, executor):
    statements = prepare(staging)

    for name, sql in statements:
        executor(sql)
        print("PASS:", name)

    print("PASS: Database installation completed")

def postgres_executor(sql):
    if os.geteuid() != 0:
        raise RuntimeError("Root privileges required")

    subprocess.run(
        [
            "/usr/sbin/runuser",
            "-u", "postgres", "--",
            "/usr/bin/psql",
            "-X", "-w", "-q",
            "-d", "hotspotforge",
            "-v", "ON_ERROR_STOP=1"
        ],
        input=sql,
        text=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
        timeout=120
    )


ATOMIC_WRAPPED_STAGES = {
    "permissions.sql",
    "service_accounts.sql",
    "backup_account.sql",
    "SCRAM provisioning",
}


def prepare_atomic(staging):
    statements = prepare(staging)
    combined = []

    for name, sql in statements:
        if name in ATOMIC_WRAPPED_STAGES:
            lines = sql.splitlines()

            begins = [
                i for i, line in enumerate(lines)
                if line.strip().upper() == "BEGIN;"
            ]

            commits = [
                i for i, line in enumerate(lines)
                if line.strip().upper() == "COMMIT;"
            ]

            if len(begins) != 1 or len(commits) != 1:
                raise ValueError(
                    "Unexpected transaction boundaries: " + name
                )

            if begins[0] >= commits[0]:
                raise ValueError(
                    "Invalid transaction order: " + name
                )

            excluded = {begins[0], commits[0]}

            sql = "\n".join(
                line for i, line in enumerate(lines)
                if i not in excluded
            )

        combined.append(sql)

    return "\n\n".join(combined) + "\n"


def install_atomic(staging, executor):
    sql = prepare_atomic(staging)

    executor(sql)

    print("PASS: Atomic database installation completed")


def postgres_atomic_executor(sql):
    if os.geteuid() != 0:
        raise RuntimeError("Root privileges required")

    subprocess.run(
        [
            "/usr/sbin/runuser",
            "-u", "postgres", "--",
            "/usr/bin/psql",
            "-X", "-w", "-q",
            "-d", "hotspotforge",
            "-v", "ON_ERROR_STOP=1",
            "--single-transaction",
            "--file=-"
        ],
        input=sql,
        text=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
        timeout=120
    )
