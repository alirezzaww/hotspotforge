-- HotspotForge PostgreSQL service permissions
-- Apply after bootstrap_roles.sql and schema.sql.

BEGIN;

-- Required for FreeRADIUS reservation functions
-- and admitted voucher lookups.
GRANT USAGE ON SCHEMA cafe_radius
TO cafe_radius_service;

COMMIT;


-- HotspotForge verified logout recovery permissions

GRANT EXECUTE ON FUNCTION
    cafe_recovery.logout_candidates(boolean)
TO cafe_recovery_worker;

GRANT EXECUTE ON FUNCTION
    cafe_recovery.resolve_verified_logout(
        bigint,
        text,
        timestamptz,
        inet,
        timestamptz,
        timestamptz,
        timestamptz,
        timestamptz,
        timestamptz,
        jsonb
    )
TO cafe_recovery_worker;
