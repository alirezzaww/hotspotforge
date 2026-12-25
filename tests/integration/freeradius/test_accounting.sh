#!/bin/sh
set -eu

AUTH_REPLY=/tmp/hf-radius-reply.log
ACCT_REPLY=/tmp/hf-accounting-reply.log

CLASS_VALUE=$(awk '/^[[:space:]]*Class = 0x/ {
    print $3
    exit
}' "$AUTH_REPLY")

case "$CLASS_VALUE" in
    0x*) ;;
    *)
        echo "FAIL: Missing authentication Class"
        exit 1
        ;;
esac

send_accounting() {
    STATUS="$1"
    SESSION_TIME="$2"
    INPUT_BYTES="$3"
    OUTPUT_BYTES="$4"
    EXTRA=""

    if [ "$STATUS" = "Stop" ]; then
        EXTRA="Acct-Terminate-Cause = User-Request"
    fi

    radclient -x -r 1 -t 5 \
        127.0.0.1:1813 acct \
        hf-radius-local-test-only \
        > "$ACCT_REPLY" 2>&1 <<REQUEST || true
User-Name = "CF97000001"
NAS-IP-Address = 192.0.2.6
NAS-Port = 1
NAS-Port-Type = Wireless-802.11
Acct-Session-Id = "80100001"
Calling-Station-Id = "02:00:00:00:00:01"
Called-Station-Id = "02:00:00:00:00:FF"
Framed-IP-Address = 192.168.90.10
Acct-Status-Type = $STATUS
Acct-Session-Time = $SESSION_TIME
Acct-Input-Octets = $INPUT_BYTES
Acct-Output-Octets = $OUTPUT_BYTES
Acct-Input-Gigawords = 0
Acct-Output-Gigawords = 0
Acct-Delay-Time = 0
Acct-Authentic = RADIUS
Class = $CLASS_VALUE
Message-Authenticator = 0x00
$EXTRA
REQUEST

    if ! grep -q "Received Accounting-Response" "$ACCT_REPLY"; then
        echo "FAIL: Accounting $STATUS"
        cat "$ACCT_REPLY"
        exit 1
    fi

    echo "PASS: Accounting $STATUS response"
}

echo "=== Real RADIUS accounting tests ==="

send_accounting Start 0 0 0

sleep 2

send_accounting Interim-Update 2 40000000 80000000

sleep 2

send_accounting Stop 4 40000000 80000000

echo "PASS: Accounting packet exchange completed"
