#!/bin/sh
set -eu

REPLY=/tmp/hf-failure-reply.log

db_query() {
    PGPASSWORD=hf-disposable-admin-test-only \
    psql -X -At -v ON_ERROR_STOP=1 \
        -h 127.0.0.1 \
        -U postgres \
        -d hotspotforge_radius_test \
        -c "$1"
}

auth_request() {
    USERNAME="$1"
    SESSION="$2"
    EXPECTED="$3"
    LABEL="$4"

    radclient -x -r 1 -t 5 \
        127.0.0.1:1812 auth \
        hf-radius-local-test-only \
        > "$REPLY" 2>&1 <<REQUEST || true
User-Name = "$USERNAME"
User-Password = "hf-failure-test-only"
NAS-IP-Address = 192.0.2.6
NAS-Port = 4
NAS-Port-Type = Wireless-802.11
Acct-Session-Id = "$SESSION"
Calling-Station-Id = "02:00:00:00:00:05"
Message-Authenticator = 0x00
REQUEST

    if ! grep -q "Received Access-$EXPECTED" "$REPLY"; then
        echo "FAIL: $LABEL"
        grep -Eiv 'password|secret' "$REPLY" || true
        exit 1
    fi

    echo "PASS: $LABEL"
}

echo "=== Expiration and failure scenarios ==="

db_query "
    BEGIN;

    INSERT INTO cafe_core.vouchers
        (username, profile, enabled, quota_bytes)
    VALUES
        ('CF97000004', 'HF-RADIUS-1H', true, 500000000),
        ('CF97000005', 'HF-RADIUS-1H', false, 500000000),
        ('CF97000006', 'HF-RADIUS-1H', true, 500000000),
        ('CF97000007', 'HF-RADIUS-1H', true, 500000000),
        ('CF97000008', 'HF-RADIUS-1H', true, 500000000);

    INSERT INTO cafe_radius.credentials
        (username, secret)
    SELECT username, 'hf-failure-test-only'
    FROM cafe_core.vouchers
    WHERE username IN (
        'CF97000004', 'CF97000005',
        'CF97000006', 'CF97000007',
        'CF97000008'
    );

    INSERT INTO cafe_radius.admitted_vouchers (username)
    VALUES
        ('CF97000004'),
        ('CF97000005'),
        ('CF97000007'),
        ('CF97000008');

    UPDATE cafe_core.vouchers
    SET activated_at = clock_timestamp() - interval '2 hours',
        expires_at = clock_timestamp() - interval '1 hour'
    WHERE username = 'CF97000004';

    COMMIT;
" >/dev/null

auth_request CF97000004 80100020 Reject \
    "Expired voucher rejected"

auth_request CF97000005 80100021 Reject \
    "Disabled voucher rejected"

auth_request CF97000006 80100022 Reject \
    "Unadmitted voucher rejected"

echo "=== Quota exhaustion fixture ==="

auth_request CF97000007 80100023 Accept \
    "Quota fixture authenticated"

CLASS_VALUE=$(awk '/^[[:space:]]*Class = 0x/ {
    print $3
    exit
}' "$REPLY")

case "$CLASS_VALUE" in
    0x*) ;;
    *) echo "FAIL: Missing Class"; exit 1 ;;
esac

send_accounting() {
    STATUS="$1"
    SESSION_TIME="$2"
    INPUT="$3"
    OUTPUT="$4"
    EXTRA=""

    if [ "$STATUS" = "Stop" ]; then
        EXTRA="Acct-Terminate-Cause = User-Request"
    fi

    radclient -x -r 1 -t 5 \
        127.0.0.1:1813 acct \
        hf-radius-local-test-only \
        > /tmp/hf-failure-acct.log 2>&1 <<REQUEST || true
User-Name = "CF97000007"
NAS-IP-Address = 192.0.2.6
NAS-Port = 4
NAS-Port-Type = Wireless-802.11
Acct-Session-Id = "80100023"
Calling-Station-Id = "02:00:00:00:00:05"
Called-Station-Id = "02:00:00:00:00:FF"
Framed-IP-Address = 192.168.90.17
Acct-Status-Type = $STATUS
Acct-Session-Time = $SESSION_TIME
Acct-Input-Octets = $INPUT
Acct-Output-Octets = $OUTPUT
Acct-Input-Gigawords = 0
Acct-Output-Gigawords = 0
Acct-Delay-Time = 0
Acct-Authentic = RADIUS
Class = $CLASS_VALUE
Message-Authenticator = 0x00
$EXTRA
REQUEST

    grep -q "Received Accounting-Response" \
        /tmp/hf-failure-acct.log

    echo "PASS: Exhaustion fixture accounting $STATUS"
}

send_accounting Start 0 0 0

sleep 2

send_accounting Stop 2 200000000 300000000

RESULT=$(db_query "
    SELECT EXISTS (
        SELECT 1
        FROM cafe_core.voucher_quota_status
        WHERE username = 'CF97000007'
          AND used_bytes = 500000000
          AND remaining_bytes = 0
          AND open_sessions = 0
          AND invalid_sessions = 0
    );
")

test "$RESULT" = "t"

echo "PASS: Quota fully exhausted"

auth_request CF97000007 80100024 Reject \
    "Exhausted voucher rejected"

auth_request CF97000004 80200020 Reject \
    "Expired voucher rejected on recovery path"

RESULT=$(db_query "
    SELECT count(*) = 0
    FROM cafe_radius.quota_grants
    WHERE username IN (
        'CF97000004',
        'CF97000005',
        'CF97000006',
        'CF97000008'
    );
")

test "$RESULT" = "t"

RESULT=$(db_query "
    SELECT count(*) = 1
       AND count(*) FILTER (
           WHERE closed_at IS NOT NULL
       ) = 1
    FROM cafe_radius.quota_grants
    WHERE username = 'CF97000007';
")

test "$RESULT" = "t"

echo "PASS: No unauthorized quota reservations"
echo "PASS: Expiration and quota exhaustion tests"
