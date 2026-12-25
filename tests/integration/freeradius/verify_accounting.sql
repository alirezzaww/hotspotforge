\set ON_ERROR_STOP on

DO $$
BEGIN
    IF (
        SELECT count(*)
        FROM cafe_accounting.radacct
        WHERE username = 'CF97000001'
    ) <> 1 THEN
        RAISE EXCEPTION 'Expected exactly one accounting session';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM cafe_accounting.radacct
        WHERE username = 'CF97000001'
          AND acctsessionid = '80100001'
          AND acctinputoctets = 40000000
          AND acctoutputoctets = 80000000
          AND acctstoptime IS NOT NULL
          AND acctterminatecause = 'User-Request'
    ) THEN
        RAISE EXCEPTION 'Accounting counters or session state incorrect';
    END IF;

    RAISE NOTICE 'PASS: Accounting session and counters verified';

    IF NOT EXISTS (
        SELECT 1
        FROM cafe_radius.quota_grants
        WHERE username = 'CF97000001'
          AND closed_at IS NOT NULL
          AND acctuniqueid IS NOT NULL
    ) THEN
        RAISE EXCEPTION 'Quota grant not closed correctly';
    END IF;

    RAISE NOTICE 'PASS: Quota grant closed';

    IF NOT EXISTS (
        SELECT 1
        FROM cafe_core.voucher_quota_status
        WHERE username = 'CF97000001'
          AND used_bytes = 120000000
          AND remaining_bytes = 380000000
          AND open_sessions = 0
          AND invalid_sessions = 0
    ) THEN
        RAISE EXCEPTION 'Remaining quota incorrect';
    END IF;

    RAISE NOTICE 'PASS: 380 MB remaining';

    IF NOT EXISTS (
        SELECT 1
        FROM cafe_core.vouchers
        WHERE username = 'CF97000001'
          AND expires_at - activated_at = interval '1 hour'
    ) THEN
        RAISE EXCEPTION 'Original voucher duration incorrect';
    END IF;

    RAISE NOTICE 'PASS: Original voucher duration verified';
END
$$;

SELECT
    username,
    used_bytes,
    remaining_bytes,
    open_sessions,
    invalid_sessions
FROM cafe_core.voucher_quota_status
WHERE username = 'CF97000001';
