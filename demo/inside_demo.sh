#!/usr/bin/env bash
set -euo pipefail
umask 077

test -f /.dockerenv
test "$(id -u)" = "0"
test "${HF_DEMO:-}" = "1"

cd /project

export HF_E2E_TEST=1
export HF_TEST_ADMIN_PASSWORD

HF_TEST_ADMIN_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"

bash tests/integration/ubuntu/deploy_core.sh

printf '%s\n' "$HF_TEST_ADMIN_PASSWORD" > /tmp/hf-demo-password
chmod 600 /tmp/hf-demo-password

unset HF_TEST_ADMIN_PASSWORD

echo "HOTSPOTFORGE DEMO READY"

cleanup() {
    nginx -s quit || true
    pkill -TERM php-fpm8.1 || true
    pkill -TERM freeradius || true
    pg_ctlcluster 14 main stop || true
}

trap 'cleanup; exit 0' TERM INT

while true; do
    sleep 5 &
    wait $!

    pg_isready -q
    test -S /run/php/hotspotforge.sock
    pgrep -x nginx >/dev/null
    pgrep -x freeradius >/dev/null
    pgrep -x php-fpm8.1 >/dev/null
done
