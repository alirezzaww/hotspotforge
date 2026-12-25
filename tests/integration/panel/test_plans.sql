\set ON_ERROR_STOP on

INSERT INTO cafe_core.plans (
    profile,
    duration_seconds,
    upload_bps,
    download_bps,
    max_sessions
)
VALUES
    ('CAFE-1H', 3600, 2000000, 5000000, 1),
    ('CAFE-2H', 7200, 2000000, 5000000, 1),
    ('CAFE-3H', 10800, 2000000, 5000000, 1)
ON CONFLICT (profile) DO NOTHING;
