\set ON_ERROR_STOP on
BEGIN;

DO $$
DECLARE
    u text := 'CF' || lpad(
        (floor(random() * 100000000))::bigint::text,
        8, '0'
    );
    v_initial_grant uuid;
    v_new_grant uuid;
    v_reply text;
    v_activated timestamptz;
    v_expires timestamptz;
    v_bytes numeric;
    v_open integer;
    v_closed integer;
    v_seconds integer;
    v_session text := 'HF-INTEGRATION-' || txid_current()::text;
    v_cursor text := 'HF-VPN-' || txid_current()::text;
BEGIN
    INSERT INTO cafe_core.plans (
        profile, duration_seconds, upload_bps,
        download_bps, max_sessions
    )
    VALUES ('HF-INTEGRATION-1H', 3600, 2000000, 5000000, 1)
    ON CONFLICT (profile) DO NOTHING;

    INSERT INTO cafe_core.vouchers (
        username, profile, enabled, quota_bytes
    )
    VALUES (u, 'HF-INTEGRATION-1H', true, 500000000);

    INSERT INTO cafe_radius.credentials (username, secret)
    VALUES (u, 'integration-test-only');

    INSERT INTO cafe_radius.admitted_vouchers (username)
    VALUES (u);

    SELECT reservation_id
    INTO STRICT v_initial_grant
    FROM cafe_radius.reserve_quota(u);

    SELECT activated_at, expires_at
    INTO STRICT v_activated, v_expires
    FROM cafe_core.vouchers
    WHERE username = u;

    IF v_expires - v_activated <> interval '1 hour' THEN
        RAISE EXCEPTION 'FAIL: Initial expiry incorrect';
    END IF;

    INSERT INTO cafe_accounting.radacct (
        acctsessionid, acctuniqueid, username,
        nasipaddress, framedipaddress,
        acctstarttime, acctupdatetime,
        acctinputoctets, acctoutputoctets, class
    )
    VALUES (
        '80100001', v_session, u,
        '192.0.2.6', '192.0.2.10',
        clock_timestamp(), clock_timestamp(),
        40000000, 80000000,
        v_initial_grant::text
    );

    SELECT cafe_recovery.reserve_reply_auto(
        u, '80200001', '192.0.2.6'::inet
    )
    INTO v_reply;

    IF v_reply IS NOT NULL THEN
        RAISE EXCEPTION 'FAIL: Recovery without evidence allowed';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM cafe_radius.quota_grants
        WHERE grant_id = v_initial_grant
          AND closed_at IS NULL
    ) THEN
        RAISE EXCEPTION 'FAIL: Grant closed without evidence';
    END IF;

    PERFORM pg_sleep(0.1);

    INSERT INTO cafe_recovery.vpn_reconnect_evidence (
        nas_ip, connected_at, journal_cursor
    )
    VALUES ('192.0.2.6', clock_timestamp(), v_cursor);

    -- VPN reconnect without router reboot
    v_reply := cafe_recovery.reserve_reply_auto(
        u, '80100002', '192.0.2.6'::inet
    );

    IF v_reply IS NOT NULL THEN
        RAISE EXCEPTION 'FAIL: VPN reconnect alone authorized recovery';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM cafe_accounting.radacct
        WHERE username = u
          AND acctuniqueid = v_session
          AND acctstoptime IS NULL
    ) THEN
        RAISE EXCEPTION 'FAIL: Original session was closed';
    END IF;

    IF (
        SELECT count(*) FROM cafe_radius.quota_grants
        WHERE username = u
    ) <> 1 OR NOT EXISTS (
        SELECT 1 FROM cafe_radius.quota_grants
        WHERE grant_id = v_initial_grant
          AND closed_at IS NULL
    ) THEN
        RAISE EXCEPTION 'FAIL: Grant changed without reboot';
    END IF;

    RAISE NOTICE 'PASS: VPN reconnect alone rejected';

    -- Expired voucher with otherwise valid reboot evidence
    BEGIN
        UPDATE cafe_core.vouchers
        SET activated_at = v_activated - interval '2 hours',
            expires_at = v_expires - interval '2 hours'
        WHERE username = u;

        IF NOT EXISTS (
            SELECT 1 FROM cafe_core.vouchers
            WHERE username = u
              AND expires_at <= clock_timestamp()
        ) THEN
            RAISE EXCEPTION 'FAIL: Expired fixture incorrect';
        END IF;

        v_reply := cafe_recovery.reserve_reply_auto(
            u, '80200001', '192.0.2.6'::inet
        );

        IF v_reply IS NOT NULL THEN
            RAISE EXCEPTION 'FAIL: Expired voucher recovered';
        END IF;

        IF (
            SELECT count(*) FROM cafe_radius.quota_grants
            WHERE username = u
        ) <> 1 OR NOT EXISTS (
            SELECT 1 FROM cafe_radius.quota_grants
            WHERE grant_id = v_initial_grant
              AND closed_at IS NULL
        ) THEN
            RAISE EXCEPTION 'FAIL: Expired voucher grant changed';
        END IF;

        IF NOT EXISTS (
            SELECT 1 FROM cafe_accounting.radacct
            WHERE acctuniqueid = v_session
              AND acctstoptime IS NULL
        ) THEN
            RAISE EXCEPTION 'FAIL: Expired recovery closed session';
        END IF;

        -- Roll back only this temporary expiry simulation
        RAISE SQLSTATE 'HF001';

    EXCEPTION
        WHEN SQLSTATE 'HF001' THEN
            RAISE NOTICE 'PASS: Expired voucher recovery rejected';
    END;


    SELECT cafe_recovery.reserve_reply_auto(
        u, '80200001', '192.0.2.6'::inet
    )
    INTO v_reply;

    IF v_reply IS NULL THEN
        RAISE EXCEPTION 'FAIL: Recovery returned NULL';
    END IF;

    v_new_grant := split_part(v_reply, ':', 1)::uuid;
    v_seconds := split_part(v_reply, ':', 2)::integer;
    v_bytes := split_part(v_reply, ':', 3)::numeric;

    IF v_bytes <> 380000000 THEN
        RAISE EXCEPTION 'FAIL: Remaining quota %', v_bytes;
    END IF;

    IF v_seconds <= 0 OR v_seconds > 3600 THEN
        RAISE EXCEPTION 'FAIL: Invalid remaining seconds %', v_seconds;
    END IF;

    SELECT count(*) FILTER (WHERE closed_at IS NULL),
           count(*) FILTER (WHERE closed_at IS NOT NULL)
    INTO v_open, v_closed
    FROM cafe_radius.quota_grants
    WHERE username = u;

    IF v_open <> 1 OR v_closed <> 1 THEN
        RAISE EXCEPTION 'FAIL: Incorrect grant lifecycle';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM cafe_radius.quota_grants
        WHERE grant_id = v_new_grant
          AND granted_bytes = 380000000
          AND closed_at IS NULL
    ) THEN
        RAISE EXCEPTION 'FAIL: New grant incorrect';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM cafe_core.vouchers
        WHERE username = u
          AND activated_at = v_activated
          AND expires_at = v_expires
    ) THEN
        RAISE EXCEPTION 'FAIL: Original deadline changed';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM cafe_core.voucher_quota_status
        WHERE username = u
          AND used_bytes = 120000000
          AND open_sessions = 0
          AND remaining_bytes = 380000000
    ) THEN
        RAISE EXCEPTION 'FAIL: Accounting or remaining quota incorrect';
    END IF;


    -- Repeat the successful recovery request
    v_reply := cafe_recovery.reserve_reply_auto(
        u, '80200001', '192.0.2.6'::inet
    );

    IF v_reply IS NOT NULL AND (
        split_part(v_reply, ':', 1)::uuid IS DISTINCT FROM v_new_grant
        OR split_part(v_reply, ':', 3)::numeric IS DISTINCT FROM 380000000
    ) THEN
        RAISE EXCEPTION 'FAIL: Duplicate recovery returned another grant';
    END IF;

    SELECT count(*) FILTER (WHERE closed_at IS NULL),
           count(*) FILTER (WHERE closed_at IS NOT NULL)
    INTO v_open, v_closed
    FROM cafe_radius.quota_grants
    WHERE username = u;

    IF v_open <> 1 OR v_closed <> 1 THEN
        RAISE EXCEPTION 'FAIL: Duplicate recovery changed grant count';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM cafe_radius.quota_grants
        WHERE grant_id = v_new_grant
          AND granted_bytes = 380000000
          AND closed_at IS NULL
    ) THEN
        RAISE EXCEPTION 'FAIL: Duplicate recovery changed quota';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM cafe_core.vouchers
        WHERE username = u
          AND activated_at = v_activated
          AND expires_at = v_expires
    ) THEN
        RAISE EXCEPTION 'FAIL: Duplicate recovery changed deadline';
    END IF;

    RAISE NOTICE 'PASS: Duplicate recovery created no extra grant';

    RAISE NOTICE 'PASS: Initial reservation, safety rejection, recovery, quota and expiry';
END;
$$;

ROLLBACK;
