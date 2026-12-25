\set ON_ERROR_STOP on

BEGIN;

CREATE TEMP TABLE hf_recovery_before AS
SELECT username, activated_at, expires_at, quota_bytes
FROM cafe_core.vouchers
WHERE username = 'CF98000001';

SET LOCAL ROLE hotspotforge_recovery;

DO $$
DECLARE
    c jsonb;
    started timestamptz;
    updated timestamptz;
    reconnected timestamptz;
    logout_time timestamptz;
    failure_time timestamptz;
    observed timestamptz;
    evidence jsonb;
    remaining numeric;
    rejected boolean;
    scenario text;
    test_evidence jsonb;
    test_observed timestamptz;
BEGIN
    SELECT candidate INTO STRICT c
    FROM cafe_recovery.logout_candidates(false)
        AS candidate;

    started := (c->>'started_at')::timestamptz;
    updated := (c->>'updated_at')::timestamptz;
    reconnected := (c->>'reconnected_at')::timestamptz;

    logout_time := updated + (reconnected - updated) / 3;
    failure_time := updated + (reconnected - updated) * 2 / 3;
    observed := clock_timestamp();

    evidence := jsonb_build_object(
        'complete', true,
        'active_count', 0,
        'observed_at', observed,
        'login_at', started,
        'logout_at', logout_time,
        'stop_failure_at', failure_time,
        'login_log', 'synthetic integration login',
        'logout_log', 'synthetic integration logout',
        'stop_failure_log', 'synthetic accounting failure'
    );

    FOREACH scenario IN ARRAY ARRAY[
        'active-session',
        'incomplete-evidence',
        'stale-evidence'
    ]
    LOOP
        test_evidence := evidence;
        test_observed := observed;
        rejected := false;

        CASE scenario
            WHEN 'active-session' THEN
                test_evidence := evidence ||
                    '{"active_count":1}'::jsonb;
            WHEN 'incomplete-evidence' THEN
                test_evidence := evidence ||
                    '{"complete":false}'::jsonb;
            WHEN 'stale-evidence' THEN
                test_observed := observed - interval '120 seconds';
        END CASE;

        BEGIN
            PERFORM cafe_recovery.resolve_verified_logout(
                (c->>'radacctid')::bigint,
                c->>'acctuniqueid',
                updated,
                (c->>'client_ip')::inet,
                started,
                logout_time,
                failure_time,
                reconnected,
                test_observed,
                test_evidence
            );

        EXCEPTION WHEN raise_exception THEN
            IF SQLERRM <> 'Invalid or stale router evidence' THEN
                RAISE;
            END IF;

            rejected := true;
        END;

        IF NOT rejected THEN
            RAISE EXCEPTION 'Unsafe recovery accepted: %', scenario;
        END IF;

        RAISE NOTICE 'PASS: Rejected %', scenario;
    END LOOP;

    remaining := cafe_recovery.resolve_verified_logout(
        (c->>'radacctid')::bigint,
        c->>'acctuniqueid',
        updated,
        (c->>'client_ip')::inet,
        started,
        logout_time,
        failure_time,
        reconnected,
        clock_timestamp(),
        evidence
    );

    IF remaining IS DISTINCT FROM 380000000::numeric THEN
        RAISE EXCEPTION 'Incorrect remaining quota: %', remaining;
    END IF;

    RAISE NOTICE 'PASS: Verified logout recovered 380 MB';

    IF EXISTS (
        SELECT *
        FROM cafe_recovery.logout_candidates(false)
    ) THEN
        RAISE EXCEPTION 'Recovered session remains eligible';
    END IF;

    RAISE NOTICE 'PASS: Recovered session no longer eligible';

    rejected := false;

    BEGIN
        PERFORM cafe_recovery.resolve_verified_logout(
            (c->>'radacctid')::bigint,
            c->>'acctuniqueid',
            updated,
            (c->>'client_ip')::inet,
            started,
            logout_time,
            failure_time,
            reconnected,
            clock_timestamp(),
            evidence
        );

    EXCEPTION
        WHEN no_data_found THEN
            rejected := true;
        WHEN raise_exception THEN
            IF SQLERRM <> 'Accounting identity changed' THEN
                RAISE;
            END IF;
            rejected := true;
    END;

    IF NOT rejected THEN
        RAISE EXCEPTION 'Duplicate recovery accepted';
    END IF;

    RAISE NOTICE 'PASS: Duplicate recovery rejected';
END;
$$;

RESET ROLE;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM cafe_accounting.radacct
        WHERE username = 'CF98000001'
          AND acctstoptime IS NOT NULL
          AND acctterminatecause =
              'Admin-Verified-Logout-Recovery'
          AND acctinputoctets = 40000000
          AND acctoutputoctets = 80000000
    ) THEN
        RAISE EXCEPTION 'Accounting history incorrect';
    END IF;

    RAISE NOTICE 'PASS: Accounting history preserved';

    IF (
        SELECT count(*)
        FROM cafe_radius.quota_grants
        WHERE username = 'CF98000001'
    ) <> 1 OR EXISTS (
        SELECT 1
        FROM cafe_radius.quota_grants
        WHERE username = 'CF98000001'
          AND closed_at IS NULL
    ) THEN
        RAISE EXCEPTION 'Grant lifecycle incorrect';
    END IF;

    RAISE NOTICE 'PASS: Original grant closed';

    IF NOT EXISTS (
        SELECT 1
        FROM cafe_core.vouchers v
        JOIN hf_recovery_before b USING (username)
        WHERE v.activated_at = b.activated_at
          AND v.expires_at = b.expires_at
          AND v.quota_bytes = b.quota_bytes
    ) THEN
        RAISE EXCEPTION 'Original voucher changed';
    END IF;

    RAISE NOTICE 'PASS: Original deadline and quota preserved';

    IF (
        SELECT count(*)
        FROM cafe_recovery.verified_logout_resolutions
        WHERE username = 'CF98000001'
          AND recorded_bytes = 120000000
    ) <> 1 THEN
        RAISE EXCEPTION 'Recovery history incorrect';
    END IF;

    RAISE NOTICE 'PASS: Recovery history recorded exactly once';

    IF NOT EXISTS (
        SELECT 1
        FROM cafe_core.voucher_quota_status
        WHERE username = 'CF98000001'
          AND used_bytes = 120000000
          AND remaining_bytes = 380000000
          AND open_sessions = 0
          AND invalid_sessions = 0
    ) THEN
        RAISE EXCEPTION 'Final quota status incorrect';
    END IF;

    RAISE NOTICE 'PASS: Final quota status verified';
END;
$$;

ROLLBACK;
