#!/bin/sh
set -eu

RECONNECT_REPLY=/tmp/hf-reconnect-reply.log

db_query() {
    PGPASSWORD=hf-disposable-admin-test-only \
    psql -X -At -v ON_ERROR_STOP=1 \
        -h 127.0.0.1 \
        -U postgres \
        -d hotspotforge_radius_test \
        -c "$1"
}

echo "=== Voucher reconnection test ==="

DEADLINE_BEFORE=$(db_query "
    SELECT expires_at
    FROM cafe_core.vouchers
    WHERE username = 'CF97000001';
")

ACTIVATION_BEFORE=$(db_query "
    SELECT activated_at
    FROM cafe_core.vouchers
    WHERE username = 'CF97000001';
")

test -n "$DEADLINE_BEFORE"
test -n "$ACTIVATION_BEFORE"

sleep 2

radclient -x -r 1 -t 5 \
    127.0.0.1:1812 auth \
    hf-radius-local-test-only \
    > "$RECONNECT_REPLY" 2>&1 <<'REQUEST' || true
User-Name = "CF97000001"
User-Password = "hf-test-only"
NAS-IP-Address = 192.0.2.6
NAS-Port = 1
NAS-Port-Type = Wireless-802.11
Acct-Session-Id = "80100007"
Calling-Station-Id = "02:00:00:00:00:01"
Message-Authenticator = 0x00
REQUEST

grep -Ei 'Received Access-|Session-Timeout|Mikrotik-|Port-Limit|Class =' \
    "$RECONNECT_REPLY" || true

grep -q "Received Access-Accept" "$RECONNECT_REPLY"

echo "PASS: Existing voucher reconnected"

grep -Eq 'Mikrotik-Total-Limit = 380000000[[:space:]]*$' \
    "$RECONNECT_REPLY"

echo "PASS: Remaining quota preserved"

TIMEOUT=$(awk '/Session-Timeout =/ {
    print $NF
    exit
}' "$RECONNECT_REPLY")

test "$TIMEOUT" -gt 0
test "$TIMEOUT" -lt 3600

echo "PASS: Session timeout not reset"

DEADLINE_AFTER=$(db_query "
    SELECT expires_at
    FROM cafe_core.vouchers
    WHERE username = 'CF97000001';
")

ACTIVATION_AFTER=$(db_query "
    SELECT activated_at
    FROM cafe_core.vouchers
    WHERE username = 'CF97000001';
")

test "$DEADLINE_BEFORE" = "$DEADLINE_AFTER"
test "$ACTIVATION_BEFORE" = "$ACTIVATION_AFTER"

echo "PASS: Original expiry timestamp preserved"
echo "PASS: Original activation timestamp preserved"

RESULT=$(db_query "
    SELECT CASE WHEN
        count(*) = 2
        AND count(*) FILTER (
            WHERE closed_at IS NULL
            AND granted_bytes = 380000000
        ) = 1
        AND count(*) FILTER (
            WHERE closed_at IS NOT NULL
            AND granted_bytes = 500000000
        ) = 1
    THEN 'PASS' ELSE 'FAIL' END
    FROM cafe_radius.quota_grants
    WHERE username = 'CF97000001';
")

test "$RESULT" = "PASS"

echo "PASS: Historical grant preserved"
echo "PASS: New grant contains remaining quota only"
echo "PASS: Voucher reconnection test"
