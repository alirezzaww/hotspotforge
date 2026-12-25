\set ON_ERROR_STOP on

BEGIN;

SET LOCAL ROLE cafe_radius_service;

DO $$
BEGIN
    IF current_user <> 'cafe_radius_service' THEN
        RAISE EXCEPTION 'FAIL: Incorrect service role';
    END IF;

    IF NOT has_schema_privilege(
        current_user, 'cafe_radius', 'USAGE'
    ) THEN
        RAISE EXCEPTION 'FAIL: Missing radius schema access';
    END IF;

    IF NOT has_schema_privilege(
        current_user, 'cafe_accounting', 'USAGE'
    ) THEN
        RAISE EXCEPTION 'FAIL: Missing accounting access';
    END IF;

    IF NOT has_function_privilege(
        current_user,
        'cafe_radius.reserve_reply(text)',
        'EXECUTE'
    ) THEN
        RAISE EXCEPTION 'FAIL: Missing reservation access';
    END IF;

    IF NOT has_function_privilege(
        current_user,
        'cafe_radius.reserve_reply_recovery(text,text,inet)',
        'EXECUTE'
    ) THEN
        RAISE EXCEPTION 'FAIL: Missing recovery access';
    END IF;

    PERFORM 1
    FROM cafe_radius.admitted_vouchers
    LIMIT 1;

    RAISE NOTICE 'PASS: Required RADIUS permissions';

    IF has_schema_privilege(
        current_user, 'cafe_radius', 'CREATE'
    ) THEN
        RAISE EXCEPTION 'FAIL: Unexpected CREATE privilege';
    END IF;

    IF has_column_privilege(
        current_user,
        'cafe_radius.credentials',
        'secret',
        'SELECT'
    ) THEN
        RAISE EXCEPTION 'FAIL: Direct credential access allowed';
    END IF;

    IF has_table_privilege(
        current_user,
        'cafe_accounting.radacct',
        'DELETE'
    ) THEN
        RAISE EXCEPTION 'FAIL: Accounting deletion allowed';
    END IF;

    IF EXISTS (
        SELECT 1 FROM pg_roles
        WHERE rolname = current_user
        AND (
            rolsuper OR rolcreatedb
            OR rolcreaterole OR rolbypassrls
        )
    ) THEN
        RAISE EXCEPTION 'FAIL: Excessive privileges';
    END IF;

    RAISE NOTICE 'PASS: Restricted RADIUS privileges';
END;
$$;


RESET ROLE;

INSERT INTO cafe_core.plans (
    profile, duration_seconds, upload_bps,
    download_bps, max_sessions
)
VALUES ('HF-ROLE-TEST', 3600, 2000000, 5000000, 1);

INSERT INTO cafe_core.vouchers (
    username, profile, enabled, quota_bytes
)
VALUES ('CF98000001', 'HF-ROLE-TEST', true, 500000000);

INSERT INTO cafe_radius.credentials (
    username, secret
)
VALUES ('CF98000001', 'integration-role-test-only');

INSERT INTO cafe_radius.admitted_vouchers (username)
VALUES ('CF98000001');

SET LOCAL ROLE cafe_radius_service;

DO $$
DECLARE
    reply text;
    reservation uuid;
    seconds integer;
    bytes bigint;
BEGIN
    IF current_user <> 'cafe_radius_service' THEN
        RAISE EXCEPTION 'FAIL: Incorrect execution role';
    END IF;

    reply := cafe_radius.reserve_reply('CF98000001');

    IF reply IS NULL OR reply = '' THEN
        RAISE EXCEPTION 'FAIL: Reservation returned empty response';
    END IF;

    reservation := split_part(reply, ':', 1)::uuid;
    seconds := split_part(reply, ':', 2)::integer;
    bytes := split_part(reply, ':', 3)::bigint;

    IF bytes IS DISTINCT FROM 500000000 THEN
        RAISE EXCEPTION 'FAIL: Unexpected quota %', bytes;
    END IF;

    IF seconds IS NULL OR seconds <= 0 OR seconds > 3600 THEN
        RAISE EXCEPTION 'FAIL: Unexpected duration %', seconds;
    END IF;

    RAISE NOTICE 'PASS: Reservation executed as RADIUS service';
    RAISE NOTICE 'PASS: Service returned correct quota and duration';
END;
$$;

RESET ROLE;

DO $$
BEGIN
    IF (
        SELECT count(*)
        FROM cafe_radius.quota_grants
        WHERE username = 'CF98000001'
          AND granted_bytes = 500000000
          AND closed_at IS NULL
    ) <> 1 THEN
        RAISE EXCEPTION 'FAIL: Incorrect persisted reservation';
    END IF;

    RAISE NOTICE 'PASS: Service reservation verified in database';
END;
$$;


-- Accounting lifecycle integration test

SELECT grant_id::text AS test_grant
FROM cafe_radius.quota_grants
WHERE username = 'CF98000001'
  AND closed_at IS NULL
\gset

SELECT expires_at AS original_expiry,
       activated_at AS original_activation
FROM cafe_core.vouchers
WHERE username = 'CF98000001'
\gset

SET LOCAL ROLE cafe_radius_service;

INSERT INTO cafe_accounting.radacct (
    acctsessionid,
    acctuniqueid,
    username,
    nasipaddress,
    framedipaddress,
    acctstarttime,
    acctupdatetime,
    acctinputoctets,
    acctoutputoctets,
    class
)
VALUES (
    '80100001',
    'HF-ROLE-ACCOUNTING-001',
    'CF98000001',
    '192.0.2.6',
    '192.0.2.10',
    clock_timestamp(),
    clock_timestamp(),
    0,
    0,
    :'test_grant'
);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM cafe_accounting.radacct
        WHERE acctuniqueid = 'HF-ROLE-ACCOUNTING-001'
          AND acctstoptime IS NULL
    ) THEN
        RAISE EXCEPTION 'FAIL: Accounting Start failed';
    END IF;

    RAISE NOTICE 'PASS: Accounting Start';
END;
$$;

UPDATE cafe_accounting.radacct
SET acctinputoctets = 40000000,
    acctoutputoctets = 80000000,
    acctupdatetime = clock_timestamp()
WHERE acctuniqueid = 'HF-ROLE-ACCOUNTING-001'
  AND acctstoptime IS NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM cafe_accounting.radacct
        WHERE acctuniqueid = 'HF-ROLE-ACCOUNTING-001'
          AND acctinputoctets = 40000000
          AND acctoutputoctets = 80000000
          AND acctstoptime IS NULL
    ) THEN
        RAISE EXCEPTION 'FAIL: Interim accounting incorrect';
    END IF;

    RAISE NOTICE 'PASS: Accounting Interim-Update';
END;
$$;

UPDATE cafe_accounting.radacct
SET acctstoptime = clock_timestamp(),
    acctupdatetime = clock_timestamp(),
    acctterminatecause = 'User-Request'
WHERE acctuniqueid = 'HF-ROLE-ACCOUNTING-001'
  AND acctstoptime IS NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM cafe_accounting.radacct
        WHERE acctuniqueid = 'HF-ROLE-ACCOUNTING-001'
          AND acctstoptime IS NOT NULL
          AND acctterminatecause = 'User-Request'
    ) THEN
        RAISE EXCEPTION 'FAIL: Accounting Stop failed';
    END IF;

    RAISE NOTICE 'PASS: Accounting Stop';
END;
$$;

RESET ROLE;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM cafe_radius.quota_grants
        WHERE username = 'CF98000001'
          AND acctuniqueid = 'HF-ROLE-ACCOUNTING-001'
          AND closed_at IS NOT NULL
    ) THEN
        RAISE EXCEPTION 'FAIL: Grant was not closed';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM cafe_core.voucher_quota_status
        WHERE username = 'CF98000001'
          AND used_bytes = 120000000
          AND remaining_bytes = 380000000
          AND open_sessions = 0
          AND invalid_sessions = 0
    ) THEN
        RAISE EXCEPTION 'FAIL: Incorrect final quota';
    END IF;

    RAISE NOTICE 'PASS: Grant closed automatically';
    RAISE NOTICE 'PASS: Recorded usage 120 MB';
    RAISE NOTICE 'PASS: Remaining quota 380 MB';
END;
$$;

SELECT EXISTS (
    SELECT 1
    FROM cafe_core.vouchers
    WHERE username = 'CF98000001'
      AND expires_at = :'original_expiry'::timestamptz
      AND activated_at = :'original_activation'::timestamptz
) AS deadline_ok
\gset

\if :deadline_ok
    \echo PASS: Original voucher deadline preserved
\else
    DO $$
    BEGIN
        RAISE EXCEPTION 'FAIL: Original deadline changed';
    END;
    $$;
\endif

ROLLBACK;
