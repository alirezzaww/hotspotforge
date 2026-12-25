#!/bin/sh
set -eu

REPLY=/tmp/hf-recovery-reply.log

db_query() {
    PGPASSWORD=hf-disposable-admin-test-only \
    psql -X -At -v ON_ERROR_STOP=1 \
        -h 127.0.0.1 \
        -U postgres \
        -d hotspotforge_radius_test \
        -c "$1"
}

assert_db() {
    RESULT=$(db_query "$2")

    if [ "$RESULT" != "t" ]; then
        echo "FAIL: $1"
        exit 1
    fi

    echo "PASS: $1"
}

auth_request() {
    SESSION="$1"
    EXPECTED="$2"

    radclient -x -r 1 -t 5 \
        127.0.0.1:1812 auth \
        hf-radius-local-test-only \
        > "$REPLY" 2>&1 <<REQUEST || true
User-Name = "CF97000003"
User-Password = "hf-recovery-test-only"
NAS-IP-Address = 192.0.2.6
NAS-Port = 3
NAS-Port-Type = Wireless-802.11
Acct-Session-Id = "$SESSION"
Calling-Station-Id = "02:00:00:00:00:04"
Message-Authenticator = 0x00
REQUEST

    if ! grep -q "Received Access-$EXPECTED" "$REPLY"; then
        echo "FAIL: Expected Access-$EXPECTED"
        grep -Eiv 'password|secret' "$REPLY" || true
        exit 1
    fi

    echo "PASS: Session $SESSION Access-$EXPECTED"
}

accounting_request() {
    STATUS="$1"
    SECONDS_USED="$2"
    INPUT="$3"
    OUTPUT="$4"

    radclient -x -r 1 -t 5 \
        127.0.0.1:1813 acct \
        hf-radius-local-test-only \
        > /tmp/hf-recovery-acct.log 2>&1 <<REQUEST || true
User-Name = "CF97000003"
NAS-IP-Address = 192.0.2.6
NAS-Port = 3
NAS-Port-Type = Wireless-802.11
Acct-Session-Id = "80100010"
Calling-Station-Id = "02:00:00:00:00:04"
Called-Station-Id = "02:00:00:00:00:FF"
Framed-IP-Address = 192.168.90.13
Acct-Status-Type = $STATUS
Acct-Session-Time = $SECONDS_USED
Acct-Input-Octets = $INPUT
Acct-Output-Octets = $OUTPUT
Acct-Input-Gigawords = 0
Acct-Output-Gigawords = 0
Acct-Delay-Time = 0
Acct-Authentic = RADIUS
Class = $CLASS_VALUE
Message-Authenticator = 0x00
REQUEST

    grep -q "Received Accounting-Response" \
        /tmp/hf-recovery-acct.log

    echo "PASS: Recovery fixture accounting $STATUS"
}

assert_original_open() {
    assert_db "Original session remains protected" "
        SELECT
            (SELECT count(*) = 1
             FROM cafe_radius.quota_grants
             WHERE username = 'CF97000003')
        AND
            EXISTS (
                SELECT 1
                FROM cafe_radius.quota_grants
                WHERE username = 'CF97000003'
                  AND closed_at IS NULL
                  AND granted_bytes = 500000000
                  AND acctuniqueid IS NOT NULL
            )
        AND
            EXISTS (
                SELECT 1
                FROM cafe_accounting.radacct
                WHERE username = 'CF97000003'
                  AND acctsessionid = '80100010'
                  AND acctstoptime IS NULL
                  AND acctinputoctets = 40000000
                  AND acctoutputoctets = 80000000
            );
    "
}

echo "=== Abnormal session recovery ==="

db_query "
    BEGIN;

    INSERT INTO cafe_core.vouchers
        (username, profile, enabled, quota_bytes)
    VALUES
        ('CF97000003', 'HF-RADIUS-1H', true, 500000000);

    INSERT INTO cafe_radius.credentials
        (username, secret)
    VALUES
        ('CF97000003', 'hf-recovery-test-only');

    INSERT INTO cafe_radius.admitted_vouchers
        (username)
    VALUES
        ('CF97000003');

    COMMIT;
" >/dev/null

auth_request 80100010 Accept

CLASS_VALUE=$(awk '/^[[:space:]]*Class = 0x/ {
    print $3
    exit
}' "$REPLY")

case "$CLASS_VALUE" in
    0x*) ;;
    *) echo "FAIL: Missing Class"; exit 1 ;;
esac

DEADLINE=$(db_query "
    SELECT expires_at
    FROM cafe_core.vouchers
    WHERE username = 'CF97000003';
")

ACTIVATION=$(db_query "
    SELECT activated_at
    FROM cafe_core.vouchers
    WHERE username = 'CF97000003';
")

test -n "$DEADLINE"
test -n "$ACTIVATION"

accounting_request Start 0 0 0

sleep 2

accounting_request Interim-Update 2 40000000 80000000

assert_original_open

echo "=== Simulated abnormal disconnection ==="

# Intentionally no Accounting Stop.

auth_request 80200010 Reject

assert_original_open

echo "PASS: Recovery without evidence rejected"

sleep 2

db_query "
    INSERT INTO cafe_recovery.vpn_reconnect_evidence
        (nas_ip, connected_at, journal_cursor)
    VALUES
        ('192.0.2.6',
         clock_timestamp(),
         'HF-RADIUS-SIMULATED-REBOOT');
" >/dev/null

echo "=== Simulated VPN reconnect only ==="

auth_request 80100011 Reject

assert_original_open

echo "PASS: VPN reconnect alone rejected"

echo "=== Simulated reboot generation change ==="

auth_request 80200010 Accept

grep -Eq 'Mikrotik-Total-Limit = 380000000[[:space:]]*$' \
    "$REPLY"

echo "PASS: Recovery returned remaining 380 MB"

assert_db "Old session closed by recovery" "
    SELECT EXISTS (
        SELECT 1
        FROM cafe_accounting.radacct
        WHERE username = 'CF97000003'
          AND acctsessionid = '80100010'
          AND acctstoptime IS NOT NULL
          AND acctterminatecause = 'Admin-Reboot-Recovery'
          AND acctinputoctets = 40000000
          AND acctoutputoctets = 80000000
    );
"

assert_db "Correct recovery grant lifecycle" "
    SELECT
        count(*) = 2
        AND count(*) FILTER (
            WHERE closed_at IS NULL
              AND granted_bytes = 380000000
        ) = 1
        AND count(*) FILTER (
            WHERE closed_at IS NOT NULL
              AND granted_bytes = 500000000
        ) = 1
    FROM cafe_radius.quota_grants
    WHERE username = 'CF97000003';
"

auth_request 80200011 Reject

assert_db "Duplicate recovery created no extra grant" "
    SELECT count(*) = 2
       AND count(*) FILTER (
           WHERE closed_at IS NULL
             AND granted_bytes = 380000000
       ) = 1
    FROM cafe_radius.quota_grants
    WHERE username = 'CF97000003';
"

test "$DEADLINE" = "$(db_query "
    SELECT expires_at
    FROM cafe_core.vouchers
    WHERE username = 'CF97000003';
")"

test "$ACTIVATION" = "$(db_query "
    SELECT activated_at
    FROM cafe_core.vouchers
    WHERE username = 'CF97000003';
")"

echo "PASS: Original expiry preserved"
echo "PASS: Original activation preserved"

assert_db "Historical consumption preserved" "
    SELECT EXISTS (
        SELECT 1
        FROM cafe_core.voucher_quota_status
        WHERE username = 'CF97000003'
          AND used_bytes = 120000000
          AND remaining_bytes = 380000000
          AND open_sessions = 0
          AND invalid_sessions = 0
    );
"

echo "PASS: Abnormal session recovery integration"
