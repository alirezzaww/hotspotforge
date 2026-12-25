#!/bin/sh
set -eu

LOG=/tmp/hf-radius-runtime.log
REPLY=/tmp/hf-radius-reply.log

show_errors() {
    grep -Ei 'error|failed|reject|invalid|denied|warning|notfound' \
        "$LOG" |
        grep -Eiv 'password|secret|credential' |
        tail -n 35 || true
}

echo "Starting FreeRADIUS..."

: > "$LOG"
freeradius -X > "$LOG" 2>&1 &
RADIUS_PID=$!

cleanup() {
    kill "$RADIUS_PID" 2>/dev/null || true
    wait "$RADIUS_PID" 2>/dev/null || true
}

trap cleanup EXIT

ready=0
i=0

while [ "$i" -lt 30 ]; do
    if grep -q "Ready to process requests" "$LOG"; then
        ready=1
        break
    fi

    if ! kill -0 "$RADIUS_PID" 2>/dev/null; then
        echo "ERROR: FreeRADIUS exited"
        show_errors
        exit 1
    fi

    i=$((i + 1))
    sleep 1
done

if [ "$ready" -ne 1 ]; then
    echo "ERROR: FreeRADIUS startup timeout"
    show_errors
    exit 1
fi

echo "PASS: FreeRADIUS is running"

echo "Sending PAP Access-Request..."

if ! radclient -x -r 1 -t 5 \
    127.0.0.1:1812 auth \
    hf-radius-local-test-only \
    > "$REPLY" 2>&1 <<'REQUEST'
User-Name = "CF97000001"
User-Password = "hf-test-only"
NAS-IP-Address = 192.0.2.6
NAS-Port = 1
NAS-Port-Type = Wireless-802.11
Acct-Session-Id = "80100001"
Calling-Station-Id = "02:00:00:00:00:01"
Message-Authenticator = 0x00
REQUEST
then
    echo "ERROR: RADIUS request failed"
    grep -Eiv 'password|secret' "$REPLY" || true
    show_errors
    exit 1
fi

echo "=== RADIUS response ==="

grep -Ei 'Received Access-|Session-Timeout|Mikrotik-|Port-Limit|Class =' \
    "$REPLY" || true

if ! grep -q "Received Access-Accept" "$REPLY"; then
    echo "FAIL: Access-Accept was not received"
    show_errors
    exit 1
fi

echo "PASS: Access-Accept received"

if ! grep -Eq 'Mikrotik-Total-Limit = 500000000[[:space:]]*$' "$REPLY"; then
    echo "FAIL: Incorrect quota"
    exit 1
fi

echo "PASS: 500 MB quota returned"

if ! grep -Eq 'Session-Timeout = [1-9][0-9]*' "$REPLY"; then
    echo "FAIL: Missing Session-Timeout"
    exit 1
fi

SECONDS_VALUE=$(awk '/Session-Timeout =/ {print $NF; exit}' "$REPLY")

if [ "$SECONDS_VALUE" -gt 3600 ]; then
    echo "FAIL: Session duration exceeds plan"
    exit 1
fi

echo "PASS: Session timeout returned"

if ! grep -q 'Class =' "$REPLY"; then
    echo "FAIL: Missing Class attribute"
    exit 1
fi

echo "PASS: Class attribute returned"

if ! grep -qi 'Mikrotik-Rate-Limit =' "$REPLY"; then
    echo "FAIL: Missing rate limit"
    exit 1
fi

echo "PASS: MikroTik rate limit returned"

if ! grep -Eq 'Port-Limit = 1[[:space:]]*$' "$REPLY"; then
    echo "FAIL: Incorrect Port-Limit"
    exit 1
fi

echo "PASS: Single-session limit returned"

sh /hf-test/test_security.sh
sh /hf-test/test_accounting.sh
