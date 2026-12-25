\set ON_ERROR_STOP on

BEGIN;

SET LOCAL ROLE hotspotforge_recovery;

DO $$
DECLARE
    candidate jsonb;
BEGIN
    SELECT c
    INTO STRICT candidate
    FROM cafe_recovery.logout_candidates(false) AS c;

    IF candidate->>'username'
        IS DISTINCT FROM 'CF98000001'
    THEN
        RAISE EXCEPTION 'Unexpected candidate';
    END IF;

    IF candidate->>'client_ip'
        IS DISTINCT FROM '192.168.90.10'
    THEN
        RAISE EXCEPTION 'Unexpected guest IP';
    END IF;

    IF (candidate->>'used_bytes')::numeric
        IS DISTINCT FROM 120000000::numeric
    THEN
        RAISE EXCEPTION 'Incorrect recorded consumption';
    END IF;

    RAISE NOTICE 'PASS: Correct recovery candidate';
    RAISE NOTICE 'PASS: Configured guest subnet accepted';
    RAISE NOTICE 'PASS: Recorded consumption is 120 MB';
END;
$$;

ROLLBACK;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM cafe_accounting.radacct
        WHERE username = 'CF98000001'
          AND acctstoptime IS NULL
    ) THEN
        RAISE EXCEPTION 'Session closed without proof';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM cafe_radius.quota_grants
        WHERE username = 'CF98000001'
          AND closed_at IS NULL
    ) THEN
        RAISE EXCEPTION 'Grant released without proof';
    END IF;

    RAISE NOTICE 'PASS: VPN reconnect alone did not release voucher';
END;
$$;
