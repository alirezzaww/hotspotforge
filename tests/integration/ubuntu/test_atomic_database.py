import os
import sys
import subprocess
from pathlib import Path

assert Path("/.dockerenv").exists()
assert os.environ.get("HF_E2E_TEST") == "1"
assert os.geteuid() == 0

sys.path.insert(0, "/project/installer")

from install_database import (
    prepare_atomic,
    postgres_atomic_executor,
)

STAGING = Path("/tmp/hf-deployment/private-staging")


def query(sql):
    result = subprocess.run(
        [
            "/usr/sbin/runuser",
            "-u", "postgres", "--",
            "/usr/bin/psql",
            "-X", "-w", "-qAt",
            "-d", "hotspotforge",
            "-v", "ON_ERROR_STOP=1",
            "-c", sql
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=30
    )

    return result.stdout.strip()


def snapshot():
    return {
        "roles": query(
            "SELECT rolname FROM pg_roles "
            "ORDER BY rolname"
        ),
        "schemas": query(
            "SELECT nspname FROM pg_namespace "
            "ORDER BY nspname"
        ),
        "relations": query(
            "SELECT schemaname || '.' || tablename "
            "FROM pg_tables ORDER BY 1"
        ),
        "functions": query(
            "SELECT oid::regprocedure::text "
            "FROM pg_proc ORDER BY 1"
        ),
    }


before = snapshot()

assert query(
    "SELECT count(*) FROM pg_namespace "
    "WHERE nspname LIKE 'cafe_%'"
) == "0"

assert query(
    "SELECT count(*) FROM pg_roles "
    "WHERE rolname LIKE 'hotspotforge_%' "
    "OR rolname LIKE 'cafe_%' "
    "OR rolname = 'cafe-nas-audit'"
) == "0"

sql = prepare_atomic(STAGING)

assert sql.strip()

try:
    postgres_atomic_executor(
        sql + "\nSELECT 1 / 0;\n"
    )

except subprocess.CalledProcessError as error:
    assert error.returncode == 3
    print("PASS: Real SQL failure detected")

else:
    raise AssertionError("Expected SQL failure missing")

after = snapshot()

for name in before:
    assert before[name] == after[name], (
        "Rollback mismatch: " + name
    )

    print("PASS: Original " + name + " preserved")

print("ALL ATOMIC DATABASE ROLLBACK TESTS PASSED")
