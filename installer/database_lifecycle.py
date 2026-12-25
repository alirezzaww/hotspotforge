from install_database import install_atomic


DATABASE = "hotspotforge"

ROLES = (
    "cafe_panel_api",
    "cafe_panel_issue_owner",
    "cafe_panel_owner",
    "cafe_panel_pilot",
    "cafe_panel_preview",
    "cafe_radius_auth",
    "cafe_radius_owner",
    "cafe_radius_service",
    "cafe_recovery_job",
    "cafe_recovery_owner",
    "cafe_recovery_worker",
    "cafe-nas-audit",
    "hotspotforge_radius",
    "hotspotforge_panel",
    "hotspotforge_recovery",
    "hotspotforge_evidence",
    "hotspotforge_backup",
)


def install_transactional(
    transaction,
    staging,
    adapter
):
    if adapter.database_exists(DATABASE):
        raise RuntimeError("Database already exists")

    existing = set(adapter.existing_roles())

    if existing.intersection(ROLES):
        raise RuntimeError("Existing database roles detected")

    created = {"database": False}
    owned_roles = set()

    def apply():
        adapter.create_database(DATABASE)
        created["database"] = True

        try:
            install_atomic(
                staging,
                adapter.execute_sql
            )
        finally:
            owned_roles.update(
                set(adapter.existing_roles())
                .intersection(ROLES)
                .difference(existing)
            )

        if owned_roles != set(ROLES):
            raise RuntimeError("Role inventory mismatch")

        if not adapter.database_exists(DATABASE):
            raise RuntimeError("Database verification failed")

    def undo():
        if created["database"]:
            adapter.drop_database(DATABASE)

            if adapter.database_exists(DATABASE):
                raise RuntimeError("Database rollback failed")

        if owned_roles:
            adapter.drop_roles(sorted(owned_roles))

        remaining = set(adapter.existing_roles())

        if remaining.intersection(owned_roles):
            raise RuntimeError("Role rollback failed")

    transaction.execute(
        "Database lifecycle",
        apply,
        undo
    )
