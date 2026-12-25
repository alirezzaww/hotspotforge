#!/bin/sh
set -eu

LOG=/tmp/hf-e2e-radius.log
REPLY=/tmp/hf-e2e-reply.log

umask 077

sh /hf-test/configure_radius.sh

: > "$LOG"

freeradius -X > "$LOG" 2>&1 &
PID=$!

trap 'kill "$PID" 2>/dev/null || true' EXIT

ready=0

for i in $(seq 1 30); do
    if grep -q "Ready to process requests" "$LOG"; then
        ready=1
        break
    fi

    if ! kill -0 "$PID" 2>/dev/null; then
        break
    fi

    sleep 1
done

[ "$ready" -eq 1 ] || {
    echo "FAIL: FreeRADIUS startup"
    exit 1
}

IFS=' ' read -r USERNAME PASSWORD

cat <<EOF | radclient -x -r 1 -t 5 \
    127.0.0.1:1812 auth hf-radius-local-test-only \
    > "$REPLY" 2>&1
User-Name = "$USERNAME"
User-Password = "$PASSWORD"
NAS-IP-Address = 192.0.2.6
NAS-Port = 6
NAS-Port-Type = Wireless-802.11
Acct-Session-Id = "80100040"
Calling-Station-Id = "02:00:00:00:00:09"
Message-Authenticator = 0x00
EOF

grep -q 'Received Access-Accept' "$REPLY"
echo "PASS: Panel-generated voucher authenticated"

grep -Eq 'Mikrotik-Total-Limit = 500000000$' "$REPLY"
echo "PASS: Correct 500 MB quota"

grep -Eq 'Mikrotik-Rate-Limit = ' "$REPLY"
echo "PASS: MikroTik rate limit returned"

grep -Eq 'Port-Limit = 1$' "$REPLY"
echo "PASS: Single-session limit"

grep -Eq 'Class = ' "$REPLY"
echo "PASS: Accounting reservation identifier returned"

TIMEOUT=$(awk '/Session-Timeout = / {print $NF; exit}' "$REPLY")

[ "$TIMEOUT" -gt 0 ]
[ "$TIMEOUT" -le 3600 ]

echo "PASS: Correct session timeout"
echo "PASS: Panel-to-RADIUS authentication"
