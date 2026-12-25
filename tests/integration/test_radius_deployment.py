import sys
import json
import secrets
import tempfile
import subprocess
import time
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(ROOT / "checks"))

from routeros_config import SECRET_KEYS
from generate_db_secrets import generate
from provision_db_accounts import build_sql
from stage_freeradius import stage
from render_radius import render

IMAGE = "hotspotforge-freeradius:test"


def docker(*args, **kwargs):
    return subprocess.run(
        ["docker", *args],
        check=True,
        **kwargs
    )


def main():

    name = "hf-radius-final-" + secrets.token_hex(5)
    created = False

    def admin(sql):
        result = subprocess.run(
            [
                "docker", "exec", "-i", name,
                "psql", "-X", "-qAt",
                "-U", "postgres",
                "-d", "hotspotforge",
                "-v", "ON_ERROR_STOP=1"
            ],
            input=sql,
            text=True,
            capture_output=True
        )

        if result.returncode:
            raise RuntimeError("Database SQL failed")

        return result.stdout.strip()

    try:
        with tempfile.TemporaryDirectory(
            prefix="hf-radius-final-"
        ) as temp:

            root = Path(temp)
            db_secrets = root / "secrets"
            output = root / "deployment"
            queries = root / "queries.conf"
            test_dir = root / "tests"

            generate(db_secrets)

            config = json.loads(
                (ROOT / "routeros/config.example.json").read_text()
            )

            credentials = {
                key: secrets.token_hex(24)
                for key in SECRET_KEYS
            }

            queries.write_bytes(
                subprocess.check_output([
                    "docker", "run", "--rm",
                    "--network", "none",
                    "--entrypoint", "cat",
                    IMAGE,
                    "/etc/freeradius/3.0/mods-config/sql/main/postgresql/queries.conf"
                ])
            )

            stage(
                config,
                credentials,
                db_secrets,
                queries,
                output
            )

            client = output / "clients.conf"

            client.write_text(
                client.read_text().replace(
                    config["ROUTER_VPN_IP"],
                    "127.0.0.1"
                )
            )

            values = {
                "RADIUS_LISTEN_IP": "127.0.0.1",
                "RADIUS_ACCOUNTING_LISTEN_IP": "127.0.0.1",
                "NAS_IP": config["ROUTER_VPN_IP"],
                "PACKET_SOURCE_IP": "127.0.0.1",
                "RECOVERY_CLIENT_IP": config["ROUTER_VPN_IP"]
            }

            for filename in (
                "auth.conf",
                "accounting.conf"
            ):
                source = (
                    ROOT / "radius"
                    / (filename + ".template")
                )

                (output / filename).write_text(
                    render(source.read_text(), values)
                )

            shutil.copytree(
                ROOT / "tests/integration/freeradius",
                test_dir
            )

            radius_secret = credentials[
                "RADIUS_SHARED_SECRET"
            ]

            for script in test_dir.glob("test_*.sh"):
                content = script.read_text()

                content = content.replace(
                    "hf-radius-local-test-only",
                    radius_secret
                )

                content = content.replace(
                    "hotspotforge_radius_test",
                    "hotspotforge"
                )

                content = content.replace(
                    "hf_radius_test",
                    "hotspotforge_radius"
                )

                script.write_text(content)
                script.chmod(0o700)

            print("PASS: Deployment configuration staged")

            docker(
                "run", "-d",
                "--name", name,
                "--network", "none",
                "-e", "POSTGRES_DB=hotspotforge",
                "-e",
                "POSTGRES_PASSWORD=" + secrets.token_hex(32),
                "postgres:14",
                stdout=subprocess.DEVNULL
            )

            created = True

            for attempt in range(60):

                result = subprocess.run([
                    "docker", "exec", name,
                    "pg_isready",
                    "-h", "127.0.0.1",
                    "-d", "hotspotforge"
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
                "deploy/postgresql/service_accounts.sql"
            ):
                admin((ROOT / filename).read_text())

            admin(build_sql(db_secrets))

            for filename in (
                "test_voucher.sql",
                "test_security.sql"
            ):
                admin((test_dir / filename).read_text())

            print("PASS: Deployment database initialized")

            result = subprocess.run([
                "docker", "run", "--rm",
                "--network", "container:" + name,
                "-v", str(output) + ":/hf-deployment:ro",
                "-v", str(test_dir) + ":/hf-test:ro",
                IMAGE,
                "sh", "-ec",
                """
                sh /hf-test/configure_deployment.sh

                freeradius -XC > /tmp/hf-check.log 2>&1

                echo "PASS: Deployment configuration valid"

                sh /hf-test/test_auth.sh
                """
            ], capture_output=True, text=True)

            log = result.stdout + "\n" + result.stderr

            sensitive = list(credentials.values())

            sensitive.extend(
                p.read_text().strip()
                for p in db_secrets.glob("*.password")
            )

            for value in sensitive:
                if value:
                    log = log.replace(
                        value,
                        "[REDACTED]"
                    )

            print(log)

            if result.returncode:
                raise RuntimeError(
                    "Deployment authentication failed"
                )

            admin(
                (test_dir / "verify_accounting.sql").read_text()
            )

            print("PASS: Accounting database verified")

            count = admin("""
                SELECT count(*)
                FROM cafe_radius.quota_grants
                WHERE username = 'CF97000001'
                  AND granted_bytes = 500000000
                  AND closed_at IS NOT NULL
            """)

            assert count == "1", (
                "Expected one closed quota reservation"
            )

            print("PASS: Quota reservation verified")

            print(
                "ALL RADIUS DEPLOYMENT "
                "INTEGRATION TESTS PASSED"
            )

    finally:
        if created:
            docker(
                "rm", "-f", "-v", name,
                stdout=subprocess.DEVNULL
            )

            print("PASS: Temporary database removed")


if __name__ == "__main__":
    main()
