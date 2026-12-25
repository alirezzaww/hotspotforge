\set ON_ERROR_STOP on

BEGIN;

SET LOCAL ROLE hotspotforge_recovery;

DO $$
BEGIN
    IF current_user <> 'hotspotforge_recovery' THEN
        RAISE EXCEPTION 'Unexpected database role';
    END IF;

    IF NOT has_function_privilege(
        current_user,
        'cafe_recovery.logout_candidates(boolean)',
        'EXECUTE'
    ) THEN
        RAISE EXCEPTION 'Missing candidate permission';
    END IF;

    IF NOT has_function_privilege(
        current_user,
        'cafe_recovery.resolve_verified_logout(bigint,text,timestamptz,inet,timestamptz,timestamptz,timestamptz,timestamptz,timestamptz,jsonb)',
        'EXECUTE'
    ) THEN
        RAISE EXCEPTION 'Missing recovery permission';
    END IF;

    RAISE NOTICE 'PASS: Required function permissions';

    IF has_any_column_privilege(
        current_user,
        (
            SELECT c.oid
            FROM pg_catalog.pg_class c
            JOIN pg_catalog.pg_namespace n
                ON n.oid = c.relnamespace
            WHERE n.nspname = 'cafe_core'
              AND c.relname = 'vouchers'
        ),
        'UPDATE'
    ) THEN
        RAISE EXCEPTION 'Direct voucher update allowed';
    END IF;

    IF has_table_privilege(
        current_user,
        (
            SELECT c.oid
            FROM pg_catalog.pg_class c
            JOIN pg_catalog.pg_namespace n
                ON n.oid = c.relnamespace
            WHERE n.nspname = 'cafe_core'
              AND c.relname = 'vouchers'
        ),
        'DELETE'
    ) THEN
        RAISE EXCEPTION 'Direct voucher deletion allowed';
    END IF;

    IF has_column_privilege(
        current_user,
        (
            SELECT c.oid
            FROM pg_catalog.pg_class c
            JOIN pg_catalog.pg_namespace n
                ON n.oid = c.relnamespace
            WHERE n.nspname = 'cafe_radius'
              AND c.relname = 'credentials'
        ),
        'secret',
        'SELECT'
    ) THEN
        RAISE EXCEPTION 'Voucher credentials exposed';
    END IF;

    IF has_table_privilege(
        current_user,
        (
            SELECT c.oid
            FROM pg_catalog.pg_class c
            JOIN pg_catalog.pg_namespace n
                ON n.oid = c.relnamespace
            WHERE n.nspname = 'cafe_recovery'
              AND c.relname = 'vpn_reconnect_evidence'
        ),
        'INSERT'
    ) THEN
        RAISE EXCEPTION 'Recovery can fabricate VPN evidence';
    END IF;

    IF has_schema_privilege(
        current_user, 'cafe_core', 'USAGE'
    ) THEN
        RAISE EXCEPTION 'Unexpected cafe_core access';
    END IF;

    IF has_schema_privilege(
        current_user, 'cafe_radius', 'USAGE'
    ) THEN
        RAISE EXCEPTION 'Unexpected cafe_radius access';
    END IF;

    RAISE NOTICE 'PASS: Restricted database permissions';

    IF EXISTS (
        SELECT *
        FROM cafe_recovery.logout_candidates(false)
    ) THEN
        RAISE EXCEPTION 'Unexpected recovery candidates';
    END IF;

    RAISE NOTICE 'PASS: Candidate function executes successfully';
END;
$$;

ROLLBACK;
