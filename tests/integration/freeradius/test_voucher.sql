\set ON_ERROR_STOP on

BEGIN;

INSERT INTO cafe_core.plans (
    profile,
    duration_seconds,
    upload_bps,
    download_bps,
    max_sessions
)
VALUES (
    'HF-RADIUS-1H',
    3600,
    2000000,
    5000000,
    1
);

INSERT INTO cafe_core.vouchers (
    username,
    profile,
    enabled,
    quota_bytes
)
VALUES (
    'CF97000001',
    'HF-RADIUS-1H',
    true,
    500000000
);

INSERT INTO cafe_radius.credentials (
    username,
    secret
)
VALUES (
    'CF97000001',
    'hf-test-only'
);

INSERT INTO cafe_radius.admitted_vouchers (
    username
)
VALUES ('CF97000001');

COMMIT;

SELECT username, attribute, op
FROM cafe_radius.radcheck
WHERE username = 'CF97000001';

SELECT username, attribute, value, op
FROM cafe_radius.radreply
WHERE username = 'CF97000001';
