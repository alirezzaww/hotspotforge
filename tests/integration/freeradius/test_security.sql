\set ON_ERROR_STOP on

BEGIN;

INSERT INTO cafe_core.vouchers (
    username,
    profile,
    enabled,
    quota_bytes
)
VALUES (
    'CF97000002',
    'HF-RADIUS-1H',
    true,
    500000000
);

INSERT INTO cafe_radius.credentials (
    username,
    secret
)
VALUES (
    'CF97000002',
    'hf-chap-test-only'
);

INSERT INTO cafe_radius.admitted_vouchers (
    username
)
VALUES ('CF97000002');

COMMIT;
