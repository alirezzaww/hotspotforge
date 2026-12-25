import secrets
import subprocess
import tempfile
import time
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(ROOT / "checks"))

from generate_db_secrets import generate, ACCOUNTS
from provision_db_accounts import build_sql


def main():
    name = "hf-scram-" + secrets.token_hex(6)
    created = False

    def docker(*args, **kwargs):
        return subprocess.run(
            ["docker", *args],
            check=True,
            **kwargs
        )

    def admin(sql):
        return docker(
            "exec", "-i", name,
            "psql", "-X", "-qAt",
            "-U", "postgres",
            "-d", "hotspotforge",
            "-v", "ON_ERROR_STOP=1",
            input=sql,
            capture_output=True,
            text=True
        ).stdout.strip()

    def login(account, password, query):
        return subprocess.run([
            "docker", "exec", "-i", name,
            "sh", "-c",
            'read -r PGPASSWORD && export PGPASSWORD && exec psql -X -w -At -h 127.0.0.1 -U "$1" -d hotspotforge -c "$2"',
            "sh", account, query
        ], input=password + "\n",
           capture_output=True,
           text=True)

    try:
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp) / "secrets"
            generate(directory)

            docker(
                "run", "-d",
                "--name", name,
                "--network", "none",
                "-e", "POSTGRES_DB=hotspotforge",
                "-e", "POSTGRES_PASSWORD=" + secrets.token_hex(32),
                "postgres:14",
                stdout=subprocess.DEVNULL
            )

            created = True

            for attempt in range(60):
                result = subprocess.run([
                    "docker", "exec", name,
                    "pg_isready",
                    "-h", "127.0.0.1"
                ], capture_output=True)

                if result.returncode == 0:
                    break

                time.sleep(1)
            else:
                raise RuntimeError("Database not ready")

            for filename in (
                "database/bootstrap_roles.sql",
                "database/schema.sql",
                "database/permissions.sql",
                "deploy/postgresql/service_accounts.sql",
                "deploy/postgresql/backup_account.sql"
            ):
                admin((ROOT / filename).read_text())
                print("PASS:", filename)

            for account in ACCOUNTS:
                result = login(
                    account,
                    "invalid-password",
                    "SELECT current_user"
                )
                assert result.returncode != 0

            print("PASS: Disabled accounts reject login")

            admin(build_sql(directory))

            count = admin("""
                SELECT count(*)
                FROM pg_authid
                WHERE rolname IN (
                    'hotspotforge_radius',
                    'hotspotforge_panel',
                    'hotspotforge_recovery',
                    'hotspotforge_evidence',
                    'hotspotforge_backup'
                )
                AND rolcanlogin
                AND rolpassword LIKE 'SCRAM-SHA-256$%'
            """)

            assert count == str(len(ACCOUNTS))

            print("PASS: Five SCRAM password verifiers")

            config = ROOT / "deploy/postgresql"

            for filename in (
                "postgresql.conf",
                "pg_hba.conf"
            ):
                docker(
                    "cp",
                    str(config / (filename + ".template")),
                    name + ":/tmp/" + filename
                )

            docker(
                "exec", "-u", "root", name,
                "sh", "-c",
                'cp /tmp/postgresql.conf "$PGDATA/postgresql.conf" && cp /tmp/pg_hba.conf "$PGDATA/pg_hba.conf" && chown postgres:postgres "$PGDATA/postgresql.conf" "$PGDATA/pg_hba.conf"'
            )

            docker(
                "restart", name,
                stdout=subprocess.DEVNULL
            )

            for attempt in range(60):
                result = subprocess.run([
                    "docker", "exec", name,
                    "pg_isready",
                    "-h", "127.0.0.1"
                ], capture_output=True)

                if result.returncode == 0:
                    break

                time.sleep(1)
            else:
                raise RuntimeError("Restart failed")

            def local_admin(query):
                return docker(
                    "exec", "-u", "postgres", name,
                    "psql", "-X", "-At",
                    "-d", "hotspotforge",
                    "-c", query,
                    capture_output=True,
                    text=True
                ).stdout.strip()

            assert local_admin(
                "SHOW listen_addresses"
            ) == "127.0.0.1"

            assert local_admin(
                "SHOW password_encryption"
            ) == "scram-sha-256"

            assert local_admin(
                "SELECT count(*) FROM pg_hba_file_rules WHERE error IS NOT NULL"
            ) == "0"

            print("PASS: PostgreSQL configuration loaded")
            print("PASS: Localhost-only listener")
            print("PASS: HBA configuration valid")

            for account in ACCOUNTS:
                password = (
                    directory / (account + ".password")
                ).read_text().strip()

                result = login(
                    account,
                    password,
                    "SELECT current_user"
                )

                assert result.returncode == 0
                assert result.stdout.strip() == account

                print("PASS: SCRAM login:", account)

                result = login(
                    account,
                    "invalid-password",
                    "SELECT current_user"
                )

                assert result.returncode != 0
                assert "password authentication failed" in result.stderr

                print("PASS: Wrong password rejected")

                result = login(
                    account,
                    password,
                    "CREATE ROLE hf_forbidden_test"
                )

                assert result.returncode != 0
                assert "permission denied" in result.stderr

                print("PASS: Administrative action denied")

            print("ALL DATABASE DEPLOYMENT TESTS PASSED")

    finally:
        if created:
            docker(
                "rm", "-f", "-v", name,
                stdout=subprocess.DEVNULL
            )

            print("PASS: Temporary database removed")


if __name__ == "__main__":
    main()
