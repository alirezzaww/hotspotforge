#!/bin/sh
set -eu

SECURITY_REPLY=/tmp/hf-security-reply.log

expect_reject() {
    label="$1"
    username="$2"
    password="$3"
    session="$4"

    radclient -x -r 1 -t 5 \
        127.0.0.1:1812 auth \
        hf-radius-local-test-only \
        > "$SECURITY_REPLY" 2>&1 <<REQUEST || true
User-Name = "$username"
User-Password = "$password"
NAS-IP-Address = 192.0.2.6
NAS-Port = 1
NAS-Port-Type = Wireless-802.11
Acct-Session-Id = "$session"
Calling-Station-Id = "02:00:00:00:00:02"
Message-Authenticator = 0x00
REQUEST

    if ! grep -q "Received Access-Reject" "$SECURITY_REPLY"; then
        echo "FAIL: $label"
        grep -Eiv 'password|secret' "$SECURITY_REPLY" || true
        exit 1
    fi

    echo "PASS: $label"
}

echo "=== Authentication security tests ==="

expect_reject \
    "Wrong password rejected" \
    CF97000002 \
    wrong-password \
    80100002

expect_reject \
    "Unknown voucher rejected" \
    CF99999999 \
    nonexistent-test \
    80100003

expect_reject \
    "Duplicate login rejected" \
    CF97000001 \
    hf-test-only \
    80100004

echo "Testing CHAP authentication..."

radclient -x -r 1 -t 5 \
    127.0.0.1:1812 auth \
    hf-radius-local-test-only \
    > "$SECURITY_REPLY" 2>&1 <<'REQUEST' || true
User-Name = "CF97000002"
CHAP-Password = "hf-chap-test-only"
NAS-IP-Address = 192.0.2.6
NAS-Port = 2
NAS-Port-Type = Wireless-802.11
Acct-Session-Id = "80100005"
Calling-Station-Id = "02:00:00:00:00:03"
Message-Authenticator = 0x00
REQUEST

if ! grep -q "Received Access-Accept" "$SECURITY_REPLY"; then
    echo "FAIL: CHAP authentication"
    grep -Eiv 'password|secret' "$SECURITY_REPLY" || true
    exit 1
fi

echo "PASS: CHAP authentication"

grep -Eq 'Mikrotik-Total-Limit = 500000000[[:space:]]*$' \
    "$SECURITY_REPLY"

echo "PASS: CHAP quota verified"

expect_reject \
    "Duplicate CHAP voucher login rejected" \
    CF97000002 \
    hf-chap-test-only \
    80100006

echo "PASS: Authentication security tests"
