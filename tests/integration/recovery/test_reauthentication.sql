\set ON_ERROR_STOP on

BEGIN;

CREATE TEMP TABLE hf_original_voucher AS
SELECT username, activated_at, expires_at, quota_bytes
FROM cafe_core.vouchers
WHERE username = 'CF98000001';

SET LOCAL ROLE cafe_radius_service;

DO $$
DECLARE
    reply text;
    remaining bigint;
    timeout_seconds integer;
BEGIN
    reply := cafe_radius.reserve_reply('CF98000001');

    IF reply IS NULL OR reply = '' THEN
        RAISE EXCEPTION 'Recovered voucher rejected';
    END IF;

    remaining := split_part(reply, ':', 3)::bigint;
    timeout_seconds := split_part(reply, ':', 2)::integer;

    IF remaining IS DISTINCT FROM 380000000::bigint THEN
        RAISE EXCEPTION 'Incorrect quota: %', remaining;
    END IF;

    IF timeout_seconds IS NULL
        OR timeout_seconds <= 0
        OR timeout_seconds > 3600
    THEN
        RAISE EXCEPTION 'Invalid remaining duration';
    END IF;

    RAISE NOTICE 'PASS: Recovered voucher authorized';
    RAISE NOTICE 'PASS: New reservation limited to 380 MB';
    RAISE NOTICE 'PASS: Remaining duration is % seconds',
        timeout_seconds;

    IF cafe_radius.reserve_reply('CF98000001') IS NOT NULL THEN
        RAISE EXCEPTION 'Duplicate reservation accepted';
    END IF;

    RAISE NOTICE 'PASS: Duplicate reservation rejected';
END;
$$;

RESET ROLE;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM cafe_core.vouchers v
        JOIN hf_original_voucher b USING (username)
        WHERE v.activated_at = b.activated_at
          AND v.expires_at = b.expires_at
          AND v.quota_bytes = b.quota_bytes
    ) THEN
        RAISE EXCEPTION 'Original voucher modified';
    END IF;

    IF (
        SELECT count(*)
        FROM cafe_radius.quota_grants
        WHERE username = 'CF98000001'
    ) <> 2 THEN
        RAISE EXCEPTION 'Unexpected grant count';
    END IF;

    IF (
        SELECT count(*)
        FROM cafe_radius.quota_grants
        WHERE username = 'CF98000001'
          AND closed_at IS NULL
          AND granted_bytes = 380000000
    ) <> 1 THEN
        RAISE EXCEPTION 'Incorrect replacement grant';
    END IF;

    RAISE NOTICE 'PASS: Original deadline preserved';
    RAISE NOTICE 'PASS: Exactly one replacement grant';
    RAISE NOTICE 'PASS: Previous grant history retained';
END;
$$;

ROLLBACK;
