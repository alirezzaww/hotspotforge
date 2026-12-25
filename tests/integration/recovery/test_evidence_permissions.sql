\set ON_ERROR_STOP on

DO $$
BEGIN
    IF (
        SELECT count(*)
        FROM cafe_recovery.vpn_reconnect_evidence
        WHERE journal_cursor =
            'HF-EVIDENCE-INTEGRATION-001'
          AND nas_ip = '192.0.2.6'::inet
    ) <> 1 THEN
        RAISE EXCEPTION 'Incorrect evidence record count';
    END IF;

    RAISE NOTICE 'PASS: Exactly one evidence record';
END;
$$;

BEGIN;

SET LOCAL ROLE hotspotforge_evidence;

DO $$
BEGIN
    IF NOT has_table_privilege(
        current_user,
        'cafe_recovery.vpn_reconnect_evidence',
        'INSERT'
    ) THEN
        RAISE EXCEPTION 'Missing evidence insertion permission';
    END IF;

    IF has_table_privilege(
        current_user,
        'cafe_recovery.vpn_reconnect_evidence',
        'UPDATE,DELETE,TRUNCATE'
    ) THEN
        RAISE EXCEPTION 'Evidence modification allowed';
    END IF;

    IF has_schema_privilege(
        current_user, 'cafe_core', 'USAGE'
    ) THEN
        RAISE EXCEPTION 'Unexpected voucher schema access';
    END IF;

    IF has_function_privilege(
        current_user,
        'cafe_recovery.resolve_verified_logout(bigint,text,timestamptz,inet,timestamptz,timestamptz,timestamptz,timestamptz,timestamptz,jsonb)',
        'EXECUTE'
    ) THEN
        RAISE EXCEPTION 'Evidence service can execute recovery';
    END IF;

    RAISE NOTICE 'PASS: Evidence insertion permission';
    RAISE NOTICE 'PASS: Existing evidence protected';
    RAISE NOTICE 'PASS: Voucher schema isolated';
    RAISE NOTICE 'PASS: Recovery execution forbidden';
END;
$$;

ROLLBACK;
