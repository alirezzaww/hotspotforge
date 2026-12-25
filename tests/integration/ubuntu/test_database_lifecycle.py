import sys

sys.path.insert(0, "/project/installer")

from postgres_adapter import PostgresAdapter
from database_lifecycle import (
    DATABASE,
    ROLES,
    install_transactional,
)
from transaction import InstallationTransaction


adapter = PostgresAdapter()
before = adapter.existing_roles()

assert not adapter.database_exists(DATABASE)
assert not before.intersection(ROLES)

tx = InstallationTransaction()

install_transactional(
    tx,
    "/tmp/hf-deployment/private-staging",
    adapter
)

assert adapter.database_exists(DATABASE)
assert set(ROLES).issubset(adapter.existing_roles())

print("PASS: Real database created")
print("PASS: All 17 PostgreSQL roles created")


def fail():
    raise RuntimeError("Injected verification failure")


try:
    tx.execute(
        "Final verification",
        fail,
        lambda: None
    )

except RuntimeError as error:
    assert str(error) == "Injected verification failure"

else:
    raise AssertionError("Expected failure missing")


assert tx.state == "rolled-back"
assert not adapter.database_exists(DATABASE)
assert adapter.existing_roles() == before

print("PASS: Real database removed")
print("PASS: All original PostgreSQL roles preserved")
print("ALL DATABASE LIFECYCLE TESTS PASSED")
