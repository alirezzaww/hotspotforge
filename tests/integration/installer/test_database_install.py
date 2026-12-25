import os
import sys
import time
import secrets
import tempfile
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

sys.path.insert(0, str(ROOT / "installer"))
sys.path.insert(0, str(ROOT / "checks"))

from install_database import install
from generate_db_secrets import generate

container = None

try:
    with tempfile.TemporaryDirectory() as tmp:
        staging = Path(tmp)

        subprocess.run([
            sys.executable,
            str(ROOT / "checks/render_database.py"),
            "--config",
            str(ROOT / "routeros/config.example.json"),
            "--output",
            str(staging / "schema.sql")
        ], check=True)

        generate(staging / "secrets")

        env = os.environ.copy()
        env["POSTGRES_PASSWORD"] = secrets.token_hex(32)

        container = subprocess.check_output([
            "docker", "run", "-d", "--rm",
            "--network", "none",
            "-e", "POSTGRES_PASSWORD",
            "-e", "POSTGRES_DB=hotspotforge",
            "postgres:14"
        ], env=env, text=True).strip()

        for attempt in range(60):
            result = subprocess.run([
                "docker", "exec", container,
                "pg_isready", "-h", "127.0.0.1",
                "-U", "postgres", "-d", "hotspotforge"
            ], capture_output=True)

            if result.returncode == 0:
                break

            time.sleep(1)
        else:
            raise RuntimeError("PostgreSQL not ready")

        def execute(sql):
            return subprocess.check_output([
                "docker", "exec", "-i", container,
                "psql", "-X", "-qAt",
                "-v", "ON_ERROR_STOP=1",
                "-U", "postgres",
                "-d", "hotspotforge"
            ], input=sql, text=True,
               stderr=subprocess.PIPE).strip()

        install(staging, execute)


        plans = execute(
            "SELECT profile, duration_seconds, upload_bps, "
            "download_bps, max_sessions "
            "FROM cafe_core.plans ORDER BY profile"
        )

        expected = [
            "CAFE-1H|3600|2000000|5000000|1",
            "CAFE-2H|7200|2000000|5000000|1",
            "CAFE-3H|10800|2000000|5000000|1",
        ]

        assert plans.splitlines() == expected, plans

        print("PASS: Default internet plans verified")

        accounts = (
            "radius", "panel", "recovery",
            "evidence", "backup"
        )

        for account in accounts:
            role = "hotspotforge_" + account

            result = execute(
                "SELECT rolcanlogin AND NOT rolsuper "
                "AND NOT rolcreatedb AND NOT rolcreaterole "
                "FROM pg_roles WHERE rolname = "
                + "'" + role + "'"
            )

            assert result == "t", role

            result = execute(
                "SELECT rolpassword LIKE 'SCRAM-SHA-256$%' "
                "FROM pg_authid WHERE rolname = "
                + "'" + role + "'"
            )

            assert result == "t", role

            print("PASS: Database role:", role)

        schemas = execute(
            "SELECT count(*) FROM information_schema.schemata "
            "WHERE schema_name IN "
            "('cafe_core','cafe_radius','cafe_accounting',"
            "'cafe_panel','cafe_recovery')"
        )

        assert schemas == "5"

        print("PASS: Five application schemas installed")
        print("PASS: Five restricted SCRAM roles installed")
        print("ALL REAL DATABASE INSTALLER TESTS PASSED")

finally:
    if container:
        subprocess.run(
            ["docker", "rm", "-f", container],
            stdout=subprocess.DEVNULL,
            check=True
        )

        print("PASS: Temporary PostgreSQL removed")
