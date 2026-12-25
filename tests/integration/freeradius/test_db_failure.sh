#!/bin/sh
set -eu

REPLY=/tmp/hf-db-failure-reply.log

db_query() {
    PGPASSWORD=hf-disposable-admin-test-only \
    psql -X -At -v ON_ERROR_STOP=1 \
        -h 127.0.0.1 \
        -U postgres \
        -d hotspotforge_radius_test \
        -c "$1"
}

restore_db_access() {
    db_query "ALTER ROLE hf_radius_test LOGIN;" >/dev/null
}

trap restore_db_access EXIT

send_request() {
    radclient -x -r 1 -t 10 \
        127.0.0.1:1812 auth \
        hf-radius-local-test-only \
        > "$REPLY" 2>&1 <<'REQUEST' || true
User-Name = "CF97000008"
User-Password = "hf-failure-test-only"
NAS-IP-Address = 192.0.2.6
NAS-Port = 5
NAS-Port-Type = Wireless-802.11
Acct-Session-Id = "80100030"
Calling-Station-Id = "02:00:00:00:00:08"
Message-Authenticator = 0x00
REQUEST
}

assert_no_grant() {
    RESULT=$(db_query "
        SELECT count(*)
        FROM cafe_radius.quota_grants
        WHERE username = 'CF97000008';
    ")

    test "$RESULT" = "0"
}

echo "=== Database failure and recovery ==="

assert_no_grant

RESULT=$(db_query "
    SELECT count(*)
    FROM cafe_radius.radcheck
    WHERE username = 'CF97000008';
")

test "$RESULT" = "1"

echo "PASS: Valid unused voucher available"

echo "Simulating SQL connection failure..."

db_query "
    ALTER ROLE hf_radius_test NOLOGIN;
" >/dev/null

db_query "
    SELECT pg_terminate_backend(pid)
    FROM pg_stat_activity
    WHERE usename = 'hf_radius_test';
" >/dev/null

RESULT=$(db_query "
    SELECT count(*)
    FROM pg_stat_activity
    WHERE usename = 'hf_radius_test';
")

test "$RESULT" = "0"

echo "PASS: RADIUS database connections terminated"

send_request

if grep -q "Received Access-Accept" "$REPLY"; then
    echo "FAIL: Authentication succeeded without database"
    exit 1
fi

if grep -q "Received Access-Reject" "$REPLY"; then
    echo "PASS: Explicit Access-Reject during SQL failure"
elif grep -qiE 'No reply|No response' "$REPLY"; then
    echo "PASS: No authentication response during SQL failure"
else
    echo "FAIL: Unexpected RADIUS response"
    cat "$REPLY"
    exit 1
fi

assert_no_grant

RESULT=$(db_query "
    SELECT activated_at IS NULL
       AND expires_at IS NULL
    FROM cafe_core.vouchers
    WHERE username = 'CF97000008';
")

test "$RESULT" = "t"

echo "PASS: No unauthorized reservation"
echo "PASS: Voucher not activated during failure"

echo "Restoring SQL access..."

restore_db_access

SUCCESS=0

for attempt in $(seq 1 12); do
    send_request

    if grep -q "Received Access-Accept" "$REPLY"; then
        SUCCESS=1
        break
    fi

    sleep 5
done

if [ "$SUCCESS" -ne 1 ]; then
    echo "FAIL: Authentication did not recover"
    exit 1
fi

echo "PASS: Authentication recovered"

grep -Eq 'Mikrotik-Total-Limit = 500000000[[:space:]]*$' \
    "$REPLY"

echo "PASS: Original quota preserved"

RESULT=$(db_query "
    SELECT count(*) = 1
       AND count(*) FILTER (
           WHERE closed_at IS NULL
             AND granted_bytes = 500000000
       ) = 1
    FROM cafe_radius.quota_grants
    WHERE username = 'CF97000008';
")

test "$RESULT" = "t"

echo "PASS: Exactly one valid reservation"
echo "PASS: Database failure and recovery integration"
