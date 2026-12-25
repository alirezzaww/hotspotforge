from environment import SERVICES as ENVIRONMENT_SERVICES
from deploy_files import FILES
from deploy_application import inventory


def expected_inventory():
    result = {}

    def add(target, owner, mode):
        if target in result:
            raise ValueError("Duplicate deployment target")

        result[target] = {
            "owner": owner,
            "mode": format(mode, "04o")
        }

    for source, target, owner, mode in FILES:
        add(target, owner, mode)

    for source, target, mode in inventory():
        add(target, "root", mode)

    for name in ENVIRONMENT_SERVICES:
        add(
            "etc/hotspotforge/" + name + ".env",
            "root",
            0o600
        )

    for name in ("admin.hash", "rate.key"):
        add(
            "etc/hotspotforge/secrets/" + name,
            "hotspotforge-panel",
            0o600
        )

    for name in ("postgresql.conf", "pg_hba.conf"):
        add(
            "etc/postgresql/14/main/" + name,
            "postgres",
            0o600
        )

    return result
