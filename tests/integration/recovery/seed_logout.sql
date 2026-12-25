\set ON_ERROR_STOP on

BEGIN;

INSERT INTO cafe_core.plans (
    profile, duration_seconds,
    upload_bps, download_bps, max_sessions
)
VALUES (
    'HF-RECOVERY-1H', 3600,
    2000000, 5000000, 1
);

INSERT INTO cafe_core.vouchers (
    username, profile, enabled, quota_bytes
)
VALUES (
    'CF98000001', 'HF-RECOVERY-1H',
    true, 500000000
);

INSERT INTO cafe_radius.credentials (
    username, secret
)
VALUES (
    'CF98000001', 'disposable-test-only'
);

INSERT INTO cafe_radius.admitted_vouchers (
    username
)
VALUES ('CF98000001');

DO $$
DECLARE
    grant_uuid uuid;
    started timestamptz;
BEGIN
    SELECT reservation_id
    INTO STRICT grant_uuid
    FROM cafe_radius.reserve_quota('CF98000001');

    started := clock_timestamp();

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
        'HF-VERIFIED-LOGOUT-TEST',
        'CF98000001',
        '192.0.2.6',
        '192.168.90.10',
        started,
        started,
        40000000,
        80000000,
        grant_uuid::text
    );

    PERFORM pg_sleep(0.1);

    INSERT INTO cafe_recovery.vpn_reconnect_evidence (
        nas_ip, connected_at, journal_cursor
    )
    VALUES (
        '192.0.2.6',
        clock_timestamp(),
        'HF-TEST-VPN-RECONNECT'
    );

    RAISE NOTICE 'PASS: Recovery fixture created';
END;
$$;

COMMIT;
