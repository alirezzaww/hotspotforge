import os
import subprocess
from pathlib import Path

from database_lifecycle import DATABASE, ROLES
from install_database import postgres_atomic_executor


class PostgresAdapter:

    def __init__(self):
        if not Path("/.dockerenv").exists():
            raise RuntimeError("Docker test environment required")

        if os.environ.get("HF_E2E_TEST") != "1":
            raise RuntimeError("Integration test mode required")

        if os.geteuid() != 0:
            raise RuntimeError("Root required")

    def query(self, sql):
        result = subprocess.run(
            [
                "/usr/sbin/runuser",
                "-u", "postgres", "--",
                "/usr/bin/psql",
                "-X", "-w", "-qAt",
                "-d", "postgres",
                "-v", "ON_ERROR_STOP=1",
                "-c", sql
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=30
        )

        return result.stdout.strip()

    def database_exists(self, name):
        if name != DATABASE:
            raise ValueError("Unexpected database name")

        return self.query(
            "SELECT count(*) FROM pg_database "
            "WHERE datname = 'hotspotforge'"
        ) == "1"

    def existing_roles(self):
        return set(
            self.query(
                "SELECT rolname FROM pg_roles"
            ).splitlines()
        )

    def create_database(self, name):
        if name != DATABASE:
            raise ValueError("Unexpected database name")

        if self.database_exists(name):
            raise RuntimeError("Database already exists")

        self.query("CREATE DATABASE hotspotforge")

    def execute_sql(self, sql):
        postgres_atomic_executor(sql)

    def drop_database(self, name):
        if name != DATABASE:
            raise ValueError("Unexpected database name")

        self.query("DROP DATABASE hotspotforge")

    def drop_roles(self, roles):
        if not roles:
            return

        if not set(roles).issubset(ROLES):
            raise ValueError("Unexpected database role")

        identifiers = ", ".join(
            '"' + role + '"' for role in roles
        )

        self.query("DROP ROLE " + identifiers)
